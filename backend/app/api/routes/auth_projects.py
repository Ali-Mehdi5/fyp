import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.auth import EmailOtp, SavedProject, UserSession
from app.models.user import User

load_dotenv()

router = APIRouter(tags=["Auth & Saved Projects"])


# ---------- Helpers ----------
def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def to_text(value: datetime) -> str:
    # Same date format the frontend received before
    if value.tzinfo:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.isoformat()


def send_email(to_email: str, subject: str, html: str):
    """Send one email through the Brevo API (works on Render, no SMTP port needed)."""
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    sender = os.getenv("BREVO_SENDER_EMAIL", "").strip()
    if not api_key or not sender:
        raise HTTPException(
            status_code=500,
            detail="Email API not configured. Please set BREVO_API_KEY and BREVO_SENDER_EMAIL in the environment.",
        )
    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": api_key,
                    "accept": "application/json",
                    "content-type": "application/json",
                },
                json={
                    "sender": {"name": "DevPilot AI", "email": sender},
                    "to": [{"email": to_email}],
                    "subject": subject,
                    "htmlContent": html,
                },
            )
        if response.status_code >= 400:
            raise RuntimeError(f"Brevo error ({response.status_code}): {response.text}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send verification email: {e}")


def send_otp_email(recipient_email: str, full_name: str, otp_code: str):
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 480px; margin: 0 auto; padding: 24px;">
      <h2>DevPilot AI Verification</h2>
      <p>Hi <strong>{full_name}</strong>,</p>
      <p>Your 6-digit verification code is:</p>
      <p style="font-size: 32px; font-weight: bold; letter-spacing: 8px;">{otp_code}</p>
      <p>This code expires in 10 minutes.</p>
    </div>
    """
    send_email(recipient_email, f"{otp_code} is your DevPilot AI verification code", html_body)


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, _ = stored.split("$", 1)
        return hmac.compare_digest(hash_password(password, salt), stored)
    except Exception:
        return False


def validate_strong_password(password: str):
    rules = [
        (r".{8,}", "Password must be at least 8 characters long."),
        (r"[A-Z]", "Password must contain at least one uppercase letter (A-Z)."),
        (r"[a-z]", "Password must contain at least one lowercase letter (a-z)."),
        (r"[0-9]", "Password must contain at least one number (0-9)."),
        (r"[!@#$%^&*(),.?\":{}|<>_\-+=\[\]\\;/`~]", "Password must contain at least one special character (!@#$...)."),
    ]
    for pattern, message in rules:
        if not re.search(pattern, password):
            raise HTTPException(status_code=400, detail=message)


def get_current_user(authorization: Optional[str], db: Session) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated. Please log in.")
    token = authorization.replace("Bearer ", "").strip()
    session = db.get(UserSession, token)
    user = db.get(User, session.user_id) if session else None
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please log in again.")
    return user


def send_new_otp(db: Session, email: str, full_name: str):
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    send_otp_email(email, full_name, otp_code)
    # merge = insert, or update if this email already has a code
    db.merge(EmailOtp(email=email, otp_code=otp_code, expires_at=now_utc() + timedelta(minutes=10)))


def login_response(db: Session, user: User) -> dict:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(token=token, user_id=user.id))
    db.commit()
    return {
        "token": token,
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "username": user.username,
            "email": user.email,
            "avatar_color": user.avatar_color,
        },
    }


# ---------- Schemas ----------
class SignupRequest(BaseModel):
    full_name: str
    username: str
    email: str
    password: str


class VerifyOtpRequest(BaseModel):
    email: str
    otp: str


class ResendOtpRequest(BaseModel):
    email: str


class LoginRequest(BaseModel):
    identifier: str
    password: str


class SaveProjectRequest(BaseModel):
    name: str
    files: Dict[str, Any]
    folders: List[str] = []
    chat_messages: List[Dict[str, Any]] = []


# ---------- Auth ----------
@router.post("/auth/signup")
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    full_name = payload.full_name.strip()
    username = payload.username.strip().lower()
    email = payload.email.strip().lower()

    if len(full_name) < 2:
        raise HTTPException(status_code=400, detail="Please enter your full name.")
    if not re.match(r"^[a-zA-Z0-9_]{3,20}$", username):
        raise HTTPException(status_code=400, detail="Username must be 3-20 characters (letters, numbers, or underscore).")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    validate_strong_password(payload.password)

    matches = db.query(User).filter(or_(User.username == username, User.email == email)).all()
    for existing in matches:
        if existing.is_verified:
            if existing.username == username:
                raise HTTPException(status_code=400, detail="This username is already taken.")
            raise HTTPException(status_code=400, detail="An account with this email already exists.")
    for existing in matches:
        db.delete(existing)  # old unverified attempt
    db.flush()

    send_new_otp(db, email, full_name)

    colors = ["#2563eb", "#7c3aed", "#059669", "#d97706", "#db2777", "#0891b2"]
    db.add(User(
        full_name=full_name,
        username=username,
        email=email,
        hashed_password=hash_password(payload.password),
        avatar_color=colors[sum(map(ord, username)) % len(colors)],
        is_verified=False,
    ))
    db.commit()
    return {
        "requires_verification": True,
        "email": email,
        "message": f"A 6-digit verification code has been sent to {email}.",
    }


@router.post("/auth/verify-otp")
def verify_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    row = db.get(EmailOtp, email)
    if not row:
        raise HTTPException(status_code=400, detail="No verification request found for this email.")

    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if now_utc() > expires:
        raise HTTPException(status_code=400, detail="OTP has expired. Please click 'Resend Code'.")
    if not hmac.compare_digest(row.otp_code.encode(), payload.otp.strip().encode()):
        raise HTTPException(status_code=400, detail="Invalid OTP code. Please check your email and try again.")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User record not found.")
    user.is_verified = True
    db.delete(row)
    return login_response(db, user)


@router.post("/auth/resend-otp")
def resend_otp(payload: ResendOtpRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with this email.")
    if user.is_verified:
        raise HTTPException(status_code=400, detail="This email is already verified. Please log in.")
    send_new_otp(db, email, user.full_name)
    db.commit()
    return {"message": f"A new 6-digit OTP has been sent to {email}."}


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = payload.identifier.strip().lower()
    if not identifier or not payload.password:
        raise HTTPException(status_code=400, detail="Please enter username/email and password.")

    user = db.query(User).filter(or_(User.username == identifier, User.email == identifier)).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username/email or password.")

    if not user.is_verified:
        send_new_otp(db, user.email, user.full_name)
        db.commit()
        return {
            "requires_verification": True,
            "email": user.email,
            "message": f"Your email is not verified yet. We sent a new 6-digit OTP to {user.email}.",
        }
    return login_response(db, user)


@router.post("/auth/logout")
def logout(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        db.query(UserSession).filter(UserSession.token == token).delete()
        db.commit()
    return {"message": "Logged out successfully"}


# ---------- Saved projects ----------
def find_project(db: Session, project_id: int, user: User) -> SavedProject:
    project = db.query(SavedProject).filter(
        SavedProject.id == project_id, SavedProject.user_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


def fill_project(project: SavedProject, payload: SaveProjectRequest):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")
    project.name = name
    project.files_json = payload.files
    project.folders_json = payload.folders
    project.chat_json = payload.chat_messages
    project.updated_at = now_utc()


def saved_summary(project: SavedProject) -> dict:
    return {"id": project.id, "name": project.name, "updated_at": to_text(project.updated_at)}


@router.get("/user-projects")
def list_user_projects(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    user = get_current_user(authorization, db)
    rows = db.query(SavedProject).filter(SavedProject.user_id == user.id).order_by(SavedProject.updated_at.desc()).all()
    return {"projects": [{**saved_summary(r), "file_count": len(r.files_json)} for r in rows]}


@router.get("/user-projects/{project_id}")
def get_user_project(project_id: int, authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    project = find_project(db, project_id, get_current_user(authorization, db))
    return {
        **saved_summary(project),
        "files": project.files_json,
        "folders": project.folders_json,
        "chat_messages": project.chat_json,
    }


@router.post("/user-projects")
def create_user_project(payload: SaveProjectRequest, authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    user = get_current_user(authorization, db)
    project = SavedProject(user_id=user.id)
    fill_project(project, payload)
    db.add(project)
    db.commit()
    return saved_summary(project)


@router.put("/user-projects/{project_id}")
def update_user_project(project_id: int, payload: SaveProjectRequest, authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    project = find_project(db, project_id, get_current_user(authorization, db))
    fill_project(project, payload)
    db.commit()
    return saved_summary(project)


@router.delete("/user-projects/{project_id}")
def delete_user_project(project_id: int, authorization: Optional[str] = Header(None), db: Session = Depends(get_db)):
    db.delete(find_project(db, project_id, get_current_user(authorization, db)))
    db.commit()
    return {"message": "Project deleted"}