import base64
import hashlib
import hmac
import os
import secrets
from datetime import timedelta, timezone
from typing import Dict, Optional
from urllib.parse import urlencode

import httpx
import requests
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.routes.auth_projects import get_current_user, now_utc, to_text
from app.core.config import settings
from app.db.session import get_db
from app.models.auth import GithubLink, GithubOtp

load_dotenv()

router = APIRouter(tags=["GitHub Integration"])
API = "https://api.github.com"


def current_user(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    return get_current_user(authorization, db)


def sign_state(value: str) -> str:
    key = os.getenv("GITHUB_CLIENT_SECRET", "").strip().encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def send_github_verify_email(recipient_email: str, gh_username: str, otp_code: str):
    api_key = (getattr(settings, "RESEND_API_KEY", "") or os.getenv("RESEND_API_KEY", "")).strip()
    email_from = (getattr(settings, "EMAIL_FROM", "") or os.getenv("EMAIL_FROM", "")).strip()
    if not api_key or not email_from:
        raise HTTPException(
            status_code=500,
            detail="RESEND_API_KEY / EMAIL_FROM not configured in Render environment",
        )

    html_body = (
        f"<p>Enter this code in DevPilot AI to link GitHub account <b>@{gh_username}</b>:</p>"
        f"<h1 style='letter-spacing:8px'>{otp_code}</h1><p>Expires in 10 minutes.</p>"
    )
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": email_from,
                    "to": [recipient_email],
                    "subject": f"{otp_code} - Verify GitHub Account (@{gh_username}) for DevPilot AI",
                    "html": html_body,
                },
            )
        if resp.status_code >= 400:
            raise RuntimeError(f"Resend error ({resp.status_code}): {resp.text}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send verification email: {e}")


def resolve_github_profile(account_input: str) -> dict:
    raw = account_input.strip()
    if "@" in raw:
        email = raw.lower()
        username = email.split("@")[0].replace(".", "-").replace("+", "-")
        return {
            "login": username,
            "name": username,
            "email": email,
            "avatar_url": f"https://github.com/identicons/{username}.png",
        }

    resp = requests.get(f"{API}/users/{raw}", timeout=12)
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"GitHub account '@{raw}' was not found.")
    if resp.status_code != 200:
        raise HTTPException(status_code=400, detail="Could not fetch GitHub profile right now.")
    data = resp.json()
    return {
        "login": data.get("login", raw),
        "name": data.get("name") or data.get("login", raw),
        "email": data.get("email"),
        "avatar_url": data.get("avatar_url") or "",
    }


def save_link(db: Session, user_id: int, username: str, name, email, avatar, token):
    link = db.get(GithubLink, user_id)
    if not link:
        link = GithubLink(user_id=user_id)
        db.add(link)
    elif not token and link.gh_username == username:
        token = link.gh_access_token  # keep existing write access
    link.gh_username, link.gh_name, link.gh_email, link.gh_avatar = username, name, email, avatar
    link.gh_access_token = token
    link.linked_at = now_utc()
    return link


class GitHubStartLoginRequest(BaseModel):
    account: str
    verify_email: Optional[str] = None


class GitHubVerifyLoginRequest(BaseModel):
    otp: str


class GitHubPushRequest(BaseModel):
    repo_name: str
    branch: str = "main"
    description: str = "Generated with DevPilot AI Workspace"
    private: bool = False
    commit_message: str = "Initial commit from DevPilot AI"
    files: Dict[str, str]


@router.get("/github/status")
def get_github_status(user=Depends(current_user), db: Session = Depends(get_db)):
    configured = bool(os.getenv("GITHUB_CLIENT_ID", "").strip())
    link = db.get(GithubLink, user.id)
    if not link:
        return {"connected": False, "oauth_configured": configured}
    return {
        "connected": True,
        "gh_username": link.gh_username,
        "gh_name": link.gh_name or link.gh_username,
        "gh_email": link.gh_email or "",
        "gh_avatar": link.gh_avatar or "",
        "has_write_access": bool(link.gh_access_token),
        "oauth_configured": configured,
        "linked_at": to_text(link.linked_at),
    }


@router.post("/github/start-login")
def start_github_login(payload: GitHubStartLoginRequest, user=Depends(current_user), db: Session = Depends(get_db)):
    if not payload.account.strip():
        raise HTTPException(status_code=400, detail="Please enter your GitHub username or email.")
    profile = resolve_github_profile(payload.account)
    target = (payload.verify_email or "").strip().lower() or profile["email"] or user.email

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    send_github_verify_email(target, profile["login"], otp_code)
    db.merge(GithubOtp(
        user_id=user.id,
        gh_username=profile["login"],
        gh_name=profile["name"],
        gh_email=target,
        gh_avatar=profile["avatar_url"],
        otp_code=otp_code,
        expires_at=now_utc() + timedelta(minutes=10),
    ))
    db.commit()
    return {
        "requires_otp": True,
        "gh_username": profile["login"],
        "gh_name": profile["name"],
        "gh_avatar": profile["avatar_url"],
        "email": target,
        "message": f"6-digit verification code sent to {target}.",
    }


@router.post("/github/verify-login")
def verify_github_login(payload: GitHubVerifyLoginRequest, user=Depends(current_user), db: Session = Depends(get_db)):
    pending = db.get(GithubOtp, user.id)
    if not pending:
        raise HTTPException(status_code=400, detail="No pending GitHub verification found.")
    expires = pending.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if now_utc() > expires:
        raise HTTPException(status_code=400, detail="Verification code expired. Please request a new code.")
    if pending.otp_code != payload.otp.strip():
        raise HTTPException(status_code=400, detail="Invalid 6-digit code. Please check your email.")

    link = save_link(db, user.id, pending.gh_username, pending.gh_name, pending.gh_email, pending.gh_avatar, None)
    db.delete(pending)
    db.commit()
    return {
        "connected": True,
        "gh_username": link.gh_username,
        "gh_name": link.gh_name,
        "gh_email": link.gh_email,
        "gh_avatar": link.gh_avatar,
        "has_write_access": bool(link.gh_access_token),
    }


@router.get("/github/oauth/url")
def get_github_oauth_url(user=Depends(current_user), db: Session = Depends(get_db)):
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    if not client_id:
        raise HTTPException(status_code=400, detail="GITHUB_CLIENT_ID is not set in backend/.env.")
    value = f"{user.id}:{secrets.token_urlsafe(12)}"
    query = {
        "client_id": client_id,
        "redirect_uri": os.getenv(
            "GITHUB_REDIRECT_URI",
            "https://devpilot-backend-fdzb.onrender.com/api/v1/github/oauth/callback",
        ),
        "scope": "repo user:email",
        "state": f"{value}:{sign_state(value)}",
    }
    link = db.get(GithubLink, user.id)
    if link:
        query["login"] = link.gh_username
    return {"authorize_url": f"https://github.com/login/oauth/authorize?{urlencode(query)}"}


@router.get("/github/oauth/callback")
def github_oauth_callback(code: str, state: str, db: Session = Depends(get_db)):
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return HTMLResponse("<h3>GitHub OAuth credentials missing on server.</h3>", status_code=400)

    value, _, signature = state.rpartition(":")
    if not value or not hmac.compare_digest(signature.encode(), sign_state(value).encode()):
        return HTMLResponse("<h3>Invalid OAuth state.</h3>", status_code=400)
    user_id = int(value.split(":", 1)[0])

    token = requests.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        data={"client_id": client_id, "client_secret": client_secret, "code": code},
        timeout=15,
    ).json().get("access_token")
    if not token:
        return HTMLResponse("<h3>GitHub authorization failed. Please try again.</h3>", status_code=400)

    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    gh = requests.get(f"{API}/user", headers=headers, timeout=15).json()
    username = gh.get("login", "github-user")
    email = gh.get("email") or ""
    if not email:
        resp = requests.get(f"{API}/user/emails", headers=headers, timeout=15)
        if resp.status_code == 200 and resp.json():
            emails = resp.json()
            email = next((e["email"] for e in emails if e.get("primary")), emails[0]["email"])

    save_link(db, user_id, username, gh.get("name") or username, email, gh.get("avatar_url") or "", token)
    db.commit()
    return HTMLResponse("""
    <html><body style="background:#0f172a;color:#f8fafc;font-family:sans-serif;text-align:center;padding-top:60px;">
      <h2 style="color:#34d399;">GitHub Account Connected!</h2>
      <p>You can close this window and return to DevPilot AI.</p>
      <script>
        if (window.opener) { window.opener.postMessage({ type: 'GITHUB_OAUTH_DONE' }, '*'); }
        setTimeout(() => window.close(), 1200);
      </script>
    </body></html>
    """)


@router.post("/github/logout")
def logout_github_account(user=Depends(current_user), db: Session = Depends(get_db)):
    db.query(GithubLink).filter(GithubLink.user_id == user.id).delete()
    db.query(GithubOtp).filter(GithubOtp.user_id == user.id).delete()
    db.commit()
    return {"connected": False, "message": "Logged out of GitHub."}


@router.post("/github/push")
def push_project_to_github(payload: GitHubPushRequest, user=Depends(current_user), db: Session = Depends(get_db)):
    link = db.get(GithubLink, user.id)
    if not link:
        raise HTTPException(status_code=400, detail="Please log in to your GitHub account first.")
    if not link.gh_access_token:
        raise HTTPException(
            status_code=400,
            detail="Please click 'Authorize GitHub Write Access' (OAuth) once so DevPilot AI can create repos and push code on your behalf.",
        )

    owner = link.gh_username
    repo_name = payload.repo_name.strip().replace(" ", "-")
    branch = payload.branch.strip() or "main"
    if not repo_name:
        raise HTTPException(status_code=400, detail="Repository name is required.")
    if not payload.files:
        raise HTTPException(status_code=400, detail="Workspace has no files to push.")

    headers = {
        "Authorization": f"Bearer {link.gh_access_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    repo_api = f"{API}/repos/{owner}/{repo_name}"

    repo_is_new = False
    check = requests.get(repo_api, headers=headers, timeout=15)
    if check.status_code == 404:
        created = requests.post(
            f"{API}/user/repos",
            headers=headers,
            timeout=15,
            json={
                "name": repo_name,
                "description": payload.description,
                "private": payload.private,
                "auto_init": False,
            },
        )
        if created.status_code not in (200, 201):
            raise HTTPException(
                status_code=400,
                detail=f"GitHub Repo Error: {created.json().get('message', 'Failed to create repository.')}",
            )
        repo_url = created.json()["html_url"]
        repo_is_new = True
    elif check.status_code == 200:
        repo_url = check.json()["html_url"]
        default_branch = check.json().get("default_branch", "main")
        if requests.get(f"{repo_api}/git/ref/heads/{branch}", headers=headers, timeout=15).status_code == 404:
            base = requests.get(f"{repo_api}/git/ref/heads/{default_branch}", headers=headers, timeout=15)
            if base.status_code == 200:
                requests.post(
                    f"{repo_api}/git/refs",
                    headers=headers,
                    timeout=15,
                    json={"ref": f"refs/heads/{branch}", "sha": base.json()["object"]["sha"]},
                )
    else:
        raise HTTPException(status_code=400, detail="Unable to access GitHub repositories.")

    files = dict(payload.files)
    files.setdefault(
        "README.md",
        f"# {repo_name}\n\n{payload.description}\n\nPushed to `{branch}` branch via **DevPilot AI Workspace**.\n",
    )

    for path, content in files.items():
        path = path.lstrip("/")
        url = f"{repo_api}/contents/{path}"
        body = {
            "message": payload.commit_message,
            "branch": branch,
            "content": base64.b64encode((content or "").encode()).decode(),
        }
        if not repo_is_new:
            old = requests.get(url, headers=headers, params={"ref": branch}, timeout=15)
            if old.status_code == 200:
                body["sha"] = old.json().get("sha")
        put = requests.put(url, headers=headers, json=body, timeout=20)
        if put.status_code not in (200, 201):
            raise HTTPException(status_code=400, detail=f"Error pushing '{path}': {put.json().get('message', 'Push failed')}")

    return {
        "success": True,
        "repo_url": f"{repo_url}/tree/{branch}",
        "owner": owner,
        "repo_name": repo_name,
        "branch": branch,
        "visibility": "Private" if payload.private else "Public",
        "files_pushed": len(files),
    }