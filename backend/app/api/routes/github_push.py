import base64
import os
import secrets
import smtplib
import sqlite3
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, Optional
from urllib.parse import urlencode
import requests
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from app.api.routes.auth_projects import get_current_user
from dotenv import load_dotenv
load_dotenv()

router = APIRouter(tags=["GitHub Integration"])

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../devpilot_users.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_github_tables():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_github_links (
            user_id INTEGER PRIMARY KEY,
            gh_username TEXT NOT NULL,
            gh_name TEXT,
            gh_email TEXT,
            gh_avatar TEXT,
            gh_access_token TEXT,
            linked_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cols = [r[1] for r in cur.execute("PRAGMA table_info(user_github_links)").fetchall()]
    if "gh_email" not in cols:
        cur.execute("ALTER TABLE user_github_links ADD COLUMN gh_email TEXT")
    if "gh_access_token" not in cols:
        cur.execute("ALTER TABLE user_github_links ADD COLUMN gh_access_token TEXT")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS github_login_otps (
            user_id INTEGER PRIMARY KEY,
            gh_username TEXT NOT NULL,
            gh_name TEXT,
            gh_email TEXT NOT NULL,
            gh_avatar TEXT,
            otp_code TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


init_github_tables()


def get_devpilot_user_id(authorization: Optional[str]) -> int:
    user = get_current_user(authorization)
    return user["id"]


def send_github_verify_email(recipient_email: str, gh_username: str, otp_code: str):
    smtp_email = os.getenv("SMTP_EMAIL", "").strip()
    smtp_password = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "").strip()

    if not smtp_email or not smtp_password:
        raise HTTPException(
            status_code=500,
            detail="SMTP_EMAIL / SMTP_APP_PASSWORD not configured in backend/.env"
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"{otp_code} — Verify GitHub Account (@{gh_username}) for DevPilot AI"
    msg["From"] = f"DevPilot AI <{smtp_email}>"
    msg["To"] = recipient_email

    html_body = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 480px; margin: 0 auto; padding: 24px; background: #0f172a; color: #f8fafc; border-radius: 12px;">
      <h2 style="color: #34d399; margin-bottom: 8px;">GitHub Account Link Verification</h2>
      <p style="font-size: 14px; color: #cbd5e1;">
        Enter this 6-digit code in <strong>DevPilot AI</strong> to link GitHub account <strong>@{gh_username}</strong>:
      </p>
      <div style="background: #1e293b; border: 1px solid #10b981; border-radius: 10px; padding: 16px; text-align: center; margin: 20px 0;">
        <span style="font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #ffffff;">{otp_code}</span>
      </div>
      <p style="font-size: 12px; color: #94a3b8;">Expires in <strong>10 minutes</strong>. Sent to <strong>{recipient_email}</strong>.</p>
    </div>
    """
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
            server.login(smtp_email, smtp_password)
            server.sendmail(smtp_email, recipient_email, msg.as_string())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send verification email: {str(e)}")


def resolve_github_profile(account_input: str) -> dict:
    raw = account_input.strip()
    if "@" in raw:
        # User entered email directly
        email = raw.lower()
        username = email.split("@")[0].replace(".", "-").replace("+", "-")
        avatar = f"https://github.com/identicons/{username}.png"
        return {"login": username, "name": username, "email": email, "avatar_url": avatar}

    gh_login = raw.lstrip("@")
    resp = requests.get(f"https://api.github.com/users/{gh_login}", timeout=12)
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"GitHub account '@{gh_login}' was not found.")
    if resp.status_code != 200:
        raise HTTPException(status_code=400, detail="Could not fetch GitHub profile right now.")

    data = resp.json()
    email = data.get("email")
    if not email:
        # GitHub public email is often private; use user's registered DevPilot email as fallback
        email = None
    return {
        "login": data.get("login", gh_login),
        "name": data.get("name") or data.get("login", gh_login),
        "email": email,
        "avatar_url": data.get("avatar_url") or "",
    }


class GitHubStartLoginRequest(BaseModel):
    account: str  # GitHub username or email
    verify_email: Optional[str] = None


class GitHubVerifyLoginRequest(BaseModel):
    otp: str


class GitHubPushRequest(BaseModel):
    repo_name: str
    branch: str = "main"  # "main" | "master"
    description: str = "Generated with DevPilot AI Workspace"
    private: bool = False
    commit_message: str = "Initial commit from DevPilot AI"
    files: Dict[str, str]


@router.get("/github/status")
def get_github_status(authorization: Optional[str] = Header(None)):
    user_id = get_devpilot_user_id(authorization)
    conn = get_conn()
    row = conn.execute(
        "SELECT gh_username, gh_name, gh_email, gh_avatar, gh_access_token, linked_at FROM user_github_links WHERE user_id = ?",
        (user_id,)
    ).fetchone()
    conn.close()

    if not row:
        return {"connected": False, "oauth_configured": bool(os.getenv("GITHUB_CLIENT_ID", "").strip())}

    return {
        "connected": True,
        "gh_username": row["gh_username"],
        "gh_name": row["gh_name"] or row["gh_username"],
        "gh_email": row["gh_email"] or "",
        "gh_avatar": row["gh_avatar"] or "",
        "has_write_access": bool(row["gh_access_token"]),
        "oauth_configured": bool(os.getenv("GITHUB_CLIENT_ID", "").strip()),
        "linked_at": row["linked_at"],
    }


@router.post("/github/start-login")
def start_github_login(payload: GitHubStartLoginRequest, authorization: Optional[str] = Header(None)):
    user_id = get_devpilot_user_id(authorization)
    if not payload.account.strip():
        raise HTTPException(status_code=400, detail="Please enter your GitHub username or email.")

    profile = resolve_github_profile(payload.account)

    conn = get_conn()
    try:
        dev_user = conn.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
        target_email = (payload.verify_email or "").strip().lower() or profile["email"] or (dev_user["email"] if dev_user else "")
        if not target_email:
            raise HTTPException(status_code=400, detail="Please provide the email address associated with your GitHub account.")

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat()

        send_github_verify_email(target_email, profile["login"], otp_code)

        conn.execute(
            """
            INSERT OR REPLACE INTO github_login_otps (user_id, gh_username, gh_name, gh_email, gh_avatar, otp_code, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, profile["login"], profile["name"], target_email, profile["avatar_url"], otp_code, expires_at)
        )
        conn.commit()

        return {
            "requires_otp": True,
            "gh_username": profile["login"],
            "gh_name": profile["name"],
            "gh_avatar": profile["avatar_url"],
            "email": target_email,
            "message": f"6-digit verification code sent to {target_email}."
        }
    finally:
        conn.close()


@router.post("/github/verify-login")
def verify_github_login(payload: GitHubVerifyLoginRequest, authorization: Optional[str] = Header(None)):
    user_id = get_devpilot_user_id(authorization)
    otp = payload.otp.strip()

    conn = get_conn()
    try:
        pending = conn.execute("SELECT * FROM github_login_otps WHERE user_id = ?", (user_id,)).fetchone()
        if not pending:
            raise HTTPException(status_code=400, detail="No pending GitHub verification found.")
        if datetime.utcnow() > datetime.fromisoformat(pending["expires_at"]):
            raise HTTPException(status_code=400, detail="Verification code expired. Please request a new code.")
        if not pending["otp_code"] == otp:
            raise HTTPException(status_code=400, detail="Invalid 6-digit code. Please check your email.")

        existing_link = conn.execute(
            "SELECT gh_access_token FROM user_github_links WHERE user_id = ? AND gh_username = ?",
            (user_id, pending["gh_username"])
        ).fetchone()
        preserved_token = existing_link["gh_access_token"] if existing_link else None

        conn.execute(
            """
            INSERT INTO user_github_links (user_id, gh_username, gh_name, gh_email, gh_avatar, gh_access_token)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                gh_username = excluded.gh_username,
                gh_name = excluded.gh_name,
                gh_email = excluded.gh_email,
                gh_avatar = excluded.gh_avatar,
                gh_access_token = COALESCE(excluded.gh_access_token, user_github_links.gh_access_token),
                linked_at = CURRENT_TIMESTAMP
            """,
            (user_id, pending["gh_username"], pending["gh_name"], pending["gh_email"], pending["gh_avatar"], preserved_token)
        )
        conn.execute("DELETE FROM github_login_otps WHERE user_id = ?", (user_id,))
        conn.commit()

        return {
            "connected": True,
            "gh_username": pending["gh_username"],
            "gh_name": pending["gh_name"],
            "gh_email": pending["gh_email"],
            "gh_avatar": pending["gh_avatar"],
            "has_write_access": bool(preserved_token),
        }
    finally:
        conn.close()


@router.get("/github/oauth/url")
def get_github_oauth_url(authorization: Optional[str] = Header(None)):
    user_id = get_devpilot_user_id(authorization)
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    if not client_id:
        raise HTTPException(
            status_code=400,
            detail="GITHUB_CLIENT_ID is not set in backend/.env."
        )

    conn = get_conn()
    row = conn.execute("SELECT gh_username FROM user_github_links WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()

    state = f"{user_id}:{secrets.token_urlsafe(12)}"
    query_dict = {
        "client_id": client_id,
        "redirect_uri": "http://127.0.0.1:8000/api/v1/github/oauth/callback",
        "scope": "repo user:email",
        "state": state,
    }
    if row and row["gh_username"]:
        query_dict["login"] = row["gh_username"]

    params = urlencode(query_dict)
    return {"authorize_url": f"https://github.com/login/oauth/authorize?{params}"}


@router.get("/github/oauth/callback")
def github_oauth_callback(code: str, state: str):
    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return HTMLResponse("<h3>GitHub OAuth credentials missing on server.</h3>", status_code=400)

    try:
        user_id = int(state.split(":", 1)[0])
    except Exception:
        return HTMLResponse("<h3>Invalid OAuth state.</h3>", status_code=400)

    token_resp = requests.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
        },
        timeout=15,
    )
    token_data = token_resp.json()
    gh_access_token = token_data.get("access_token")
    if not gh_access_token:
        return HTMLResponse("<h3>GitHub authorization failed. Please try again.</h3>", status_code=400)

    gh_headers = {
        "Authorization": f"Bearer {gh_access_token}",
        "Accept": "application/vnd.github+json",
    }
    gh_user = requests.get("https://api.github.com/user", headers=gh_headers, timeout=15).json()
    gh_username = gh_user.get("login", "github-user")
    gh_name = gh_user.get("name") or gh_username
    gh_avatar = gh_user.get("avatar_url") or ""
    gh_email = gh_user.get("email") or ""

    if not gh_email:
        emails_resp = requests.get("https://api.github.com/user/emails", headers=gh_headers, timeout=15)
        if emails_resp.status_code == 200 and isinstance(emails_resp.json(), list):
            primary = next((e["email"] for e in emails_resp.json() if e.get("primary")), None)
            gh_email = primary or (emails_resp.json()[0]["email"] if emails_resp.json() else "")

    conn = get_conn()
    conn.execute(
        """
        INSERT INTO user_github_links (user_id, gh_username, gh_name, gh_email, gh_avatar, gh_access_token)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            gh_username = excluded.gh_username,
            gh_name = excluded.gh_name,
            gh_email = excluded.gh_email,
            gh_avatar = excluded.gh_avatar,
            gh_access_token = excluded.gh_access_token,
            linked_at = CURRENT_TIMESTAMP
        """,
        (user_id, gh_username, gh_name, gh_email, gh_avatar, gh_access_token)
    )
    conn.commit()
    conn.close()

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
def logout_github_account(authorization: Optional[str] = Header(None)):
    user_id = get_devpilot_user_id(authorization)
    conn = get_conn()
    conn.execute("DELETE FROM user_github_links WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM github_login_otps WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    return {"connected": False, "message": "Logged out of GitHub."}


@router.post("/github/push")
def push_project_to_github(payload: GitHubPushRequest, authorization: Optional[str] = Header(None)):
    user_id = get_devpilot_user_id(authorization)

    conn = get_conn()
    link = conn.execute("SELECT * FROM user_github_links WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()

    if not link:
        raise HTTPException(status_code=400, detail="Please log in to your GitHub account first.")

    gh_token = link["gh_access_token"]
    if not gh_token:
        raise HTTPException(
            status_code=400,
            detail="Please click 'Authorize GitHub Write Access' (OAuth) once so DevPilot AI can create repos and push code on your behalf."
        )

    owner = link["gh_username"]
    repo_name = payload.repo_name.strip().replace(" ", "-")
    branch = payload.branch.strip() if payload.branch.strip() in ("main", "master") else (payload.branch.strip() or "main")

    if not repo_name:
        raise HTTPException(status_code=400, detail="Repository name is required.")
    if not payload.files:
        raise HTTPException(status_code=400, detail="Workspace has no files to push.")

    headers = {
        "Authorization": f"Bearer {gh_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    repo_is_new = False
    repo_check = requests.get(f"https://api.github.com/repos/{owner}/{repo_name}", headers=headers, timeout=15)
    if repo_check.status_code == 404:
        create_resp = requests.post(
            "https://api.github.com/user/repos",
            headers=headers,
            json={
                "name": repo_name,
                "description": payload.description,
                "private": payload.private,
                "auto_init": False,
            },
            timeout=15,
        )
        if create_resp.status_code not in (200, 201):
            err_msg = create_resp.json().get("message", "Failed to create repository on GitHub.")
            raise HTTPException(status_code=400, detail=f"GitHub Repo Error: {err_msg}")
        repo_url = create_resp.json()["html_url"]
        repo_is_new = True
    elif repo_check.status_code == 200:
        repo_data = repo_check.json()
        repo_url = repo_data["html_url"]
        default_branch = repo_data.get("default_branch", "main")

        branch_check = requests.get(
            f"https://api.github.com/repos/{owner}/{repo_name}/git/ref/heads/{branch}",
            headers=headers,
            timeout=15,
        )
        if branch_check.status_code == 404:
            base_ref = requests.get(
                f"https://api.github.com/repos/{owner}/{repo_name}/git/ref/heads/{default_branch}",
                headers=headers,
                timeout=15,
            )
            if base_ref.status_code == 200:
                base_sha = base_ref.json()["object"]["sha"]
                requests.post(
                    f"https://api.github.com/repos/{owner}/{repo_name}/git/refs",
                    headers=headers,
                    json={"ref": f"refs/heads/{branch}", "sha": base_sha},
                    timeout=15,
                )
    else:
        raise HTTPException(status_code=400, detail="Unable to access GitHub repositories.")

    files_to_push = dict(payload.files)
    if "README.md" not in files_to_push:
        files_to_push["README.md"] = (
            f"# {repo_name}\n\n"
            f"{payload.description}\n\n"
            f"Generated and pushed to `{branch}` branch via **DevPilot AI Workspace**.\n"
        )

    pushed_count = 0
    for file_path, content in files_to_push.items():
        clean_path = file_path.lstrip("/")
        content_url = f"https://api.github.com/repos/{owner}/{repo_name}/contents/{clean_path}"

        existing_sha: Optional[str] = None
        if not repo_is_new:
            existing_resp = requests.get(
                content_url,
                headers=headers,
                params={"ref": branch},
                timeout=15,
            )
            if existing_resp.status_code == 200:
                existing_sha = existing_resp.json().get("sha")

        encoded_content = base64.b64encode((content or "").encode("utf-8")).decode("utf-8")
        put_body = {
            "message": payload.commit_message,
            "content": encoded_content,
            "branch": branch,
        }
        if existing_sha:
            put_body["sha"] = existing_sha

        put_resp = requests.put(content_url, headers=headers, json=put_body, timeout=20)
        if put_resp.status_code not in (200, 201):
            err_detail = put_resp.json().get("message", f"Failed to push {clean_path}")
            raise HTTPException(status_code=400, detail=f"Error pushing '{clean_path}': {err_detail}")
        pushed_count += 1

    return {
        "success": True,
        "repo_url": f"{repo_url}/tree/{branch}",
        "owner": owner,
        "repo_name": repo_name,
        "branch": branch,
        "visibility": "Private" if payload.private else "Public",
        "files_pushed": pushed_count,
    }