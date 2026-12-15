import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import sqlite3
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

load_dotenv()

router = APIRouter(tags=["Auth & Saved Projects"])

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../devpilot_users.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            avatar_color TEXT NOT NULL,
            is_verified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)
    # Safe migration if old users table exists without is_verified column
    cols = [row[1] for row in cur.execute("PRAGMA table_info(users)").fetchall()]
    if "is_verified" not in cols:
        cur.execute("ALTER TABLE users ADD COLUMN is_verified INTEGER NOT NULL DEFAULT 1")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS email_otps (
            email TEXT PRIMARY KEY,
            otp_code TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS saved_projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            files_json TEXT NOT NULL,
            folders_json TEXT NOT NULL,
            chat_json TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()


init_db()


def send_otp_email(recipient_email: str, full_name: str, otp_code: str):
    smtp_email = os.getenv("SMTP_EMAIL", "").strip()
    smtp_password = os.getenv("SMTP_APP_PASSWORD", "").replace(" ", "").strip()

    if not smtp_email or not smtp_password:
        print(f"\n[DEV FALLBACK - SMTP_EMAIL not set in .env] OTP for {recipient_email}: {otp_code}\n")
        raise HTTPException(
            status_code=500,
            detail="Email server not configured. Please add SMTP_EMAIL and SMTP_APP_PASSWORD in backend/.env"
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"{otp_code} is your DevPilot AI verification code"
    msg["From"] = f"DevPilot AI <{smtp_email}>"
    msg["To"] = recipient_email

    html_body = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 480px; margin: 0 auto; padding: 24px; background: #0f172a; color: #f8fafc; border-radius: 12px;">
      <h2 style="color: #60a5fa; margin-bottom: 8px;">DevPilot AI Verification</h2>
      <p style="font-size: 14px; color: #cbd5e1;">Hi <strong>{full_name}</strong>,</p>
      <p style="font-size: 14px; color: #cbd5e1;">Use the 6-digit verification code below to activate your DevPilot AI account:</p>
      <div style="background: #1e293b; border: 1px solid #3b82f6; border-radius: 10px; padding: 16px; text-align: center; margin: 20px 0;">
        <span style="font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #ffffff;">{otp_code}</span>
      </div>
      <p style="font-size: 12px; color: #94a3b8;">This code expires in <strong>10 minutes</strong>. If you did not request this, please ignore this email.</p>
    </div>
    """
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
            server.login(smtp_email, smtp_password)
            server.sendmail(smtp_email, recipient_email, msg.as_string())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send verification email: {str(e)}")


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
        check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(check, digest)
    except Exception:
        return False


def validate_strong_password(password: str):
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one uppercase letter (A-Z).")
    if not re.search(r"[a-z]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one lowercase letter (a-z).")
    if not re.search(r"[0-9]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one number (0-9).")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+=\[\]\\;/`~]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one special character (!@#$...).")


def get_current_user(authorization: Optional[str]) -> sqlite3.Row:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated. Please log in.")
    token = authorization.replace("Bearer ", "").strip()
    conn = get_conn()
    user = conn.execute("""
        SELECT u.* FROM users u
        JOIN sessions s ON s.user_id = u.id
        WHERE s.token = ?
    """, (token,)).fetchone()
    conn.close()
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please log in again.")
    return user


# --- Schemas ---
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


# --- Auth Endpoints ---
@router.post("/auth/signup")
def signup(payload: SignupRequest):
    full_name = payload.full_name.strip()
    username = payload.username.strip().lower()
    email = payload.email.strip().lower()
    password = payload.password

    if len(full_name) < 2:
        raise HTTPException(status_code=400, detail="Please enter your full name.")
    if not re.match(r"^[a-zA-Z0-9_]{3,20}$", username):
        raise HTTPException(status_code=400, detail="Username must be 3-20 characters (letters, numbers, or underscore).")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    validate_strong_password(password)

    colors = ["#2563eb", "#7c3aed", "#059669", "#d97706", "#db2777", "#0891b2"]
    avatar_color = colors[sum(ord(c) for c in username) % len(colors)]

    conn = get_conn()
    try:
        existing = conn.execute(
            "SELECT id, username, email, is_verified FROM users WHERE username = ? OR email = ?",
            (username, email)
        ).fetchone()

        if existing:
            if existing["is_verified"] == 1:
                if existing["username"] == username:
                    raise HTTPException(status_code=400, detail="This username is already taken.")
                raise HTTPException(status_code=400, detail="An account with this email already exists.")
            else:
                # Remove old unverified attempt so user can re-register cleanly
                conn.execute("DELETE FROM users WHERE id = ?", (existing["id"],))
                conn.commit()

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat()

        # Send real email OTP first before finalizing user record
        send_otp_email(email, full_name, otp_code)

        now = datetime.utcnow().isoformat()
        pw_hash = hash_password(password)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (full_name, username, email, password_hash, avatar_color, is_verified, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (full_name, username, email, pw_hash, avatar_color, now)
        )
        cur.execute(
            "INSERT OR REPLACE INTO email_otps (email, otp_code, expires_at) VALUES (?, ?, ?)",
            (email, otp_code, expires_at)
        )
        conn.commit()

        return {
            "requires_verification": True,
            "email": email,
            "message": f"A 6-digit verification code has been sent to {email}."
        }
    finally:
        conn.close()


@router.post("/auth/verify-otp")
def verify_otp(payload: VerifyOtpRequest):
    email = payload.email.strip().lower()
    otp = payload.otp.strip()

    conn = get_conn()
    try:
        otp_row = conn.execute("SELECT * FROM email_otps WHERE email = ?", (email,)).fetchone()
        if not otp_row:
            raise HTTPException(status_code=400, detail="No verification request found for this email.")

        if datetime.utcnow() > datetime.fromisoformat(otp_row["expires_at"]):
            raise HTTPException(status_code=400, detail="OTP has expired. Please click 'Resend Code'.")

        if not hmac.compare_digest(otp_row["otp_code"], otp):
            raise HTTPException(status_code=400, detail="Invalid OTP code. Please check your email and try again.")

        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User record not found.")

        conn.execute("UPDATE users SET is_verified = 1 WHERE id = ?", (user["id"],))
        conn.execute("DELETE FROM email_otps WHERE email = ?", (email,))

        token = secrets.token_urlsafe(32)
        now = datetime.utcnow().isoformat()
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user["id"], now))
        conn.commit()

        return {
            "token": token,
            "user": {
                "id": user["id"],
                "full_name": user["full_name"],
                "username": user["username"],
                "email": user["email"],
                "avatar_color": user["avatar_color"],
            }
        }
    finally:
        conn.close()


@router.post("/auth/resend-otp")
def resend_otp(payload: ResendOtpRequest):
    email = payload.email.strip().lower()
    conn = get_conn()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="No account found with this email.")
        if user["is_verified"] == 1:
            raise HTTPException(status_code=400, detail="This email is already verified. Please log in.")

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat()

        send_otp_email(email, user["full_name"], otp_code)

        conn.execute(
            "INSERT OR REPLACE INTO email_otps (email, otp_code, expires_at) VALUES (?, ?, ?)",
            (email, otp_code, expires_at)
        )
        conn.commit()
        return {"message": f"A new 6-digit OTP has been sent to {email}."}
    finally:
        conn.close()


@router.post("/auth/login")
def login(payload: LoginRequest):
    identifier = payload.identifier.strip().lower()
    password = payload.password

    if not identifier or not password:
        raise HTTPException(status_code=400, detail="Please enter username/email and password.")

    conn = get_conn()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?",
            (identifier, identifier)
        ).fetchone()

        if not user or not verify_password(password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid username/email or password.")

        if user["is_verified"] == 0:
            otp_code = f"{secrets.randbelow(900000) + 100000}"
            expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat()
            send_otp_email(user["email"], user["full_name"], otp_code)
            conn.execute(
                "INSERT OR REPLACE INTO email_otps (email, otp_code, expires_at) VALUES (?, ?, ?)",
                (user["email"], otp_code, expires_at)
            )
            conn.commit()
            return {
                "requires_verification": True,
                "email": user["email"],
                "message": f"Your email is not verified yet. We sent a new 6-digit OTP to {user['email']}."
            }

        token = secrets.token_urlsafe(32)
        now = datetime.utcnow().isoformat()
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user["id"], now))
        conn.commit()

        return {
            "token": token,
            "user": {
                "id": user["id"],
                "full_name": user["full_name"],
                "username": user["username"],
                "email": user["email"],
                "avatar_color": user["avatar_color"],
            }
        }
    finally:
        conn.close()


@router.post("/auth/logout")
def logout(authorization: Optional[str] = Header(None)):
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        conn = get_conn()
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()
        conn.close()
    return {"message": "Logged out successfully"}


# --- Saved Projects Endpoints ---
@router.get("/user-projects")
def list_user_projects(authorization: Optional[str] = Header(None)):
    user = get_current_user(authorization)
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, files_json, updated_at FROM saved_projects WHERE user_id = ? ORDER BY updated_at DESC",
        (user["id"],)
    ).fetchall()
    conn.close()

    projects = []
    for r in rows:
        try:
            file_count = len(json.loads(r["files_json"]))
        except Exception:
            file_count = 0
        projects.append({
            "id": r["id"],
            "name": r["name"],
            "file_count": file_count,
            "updated_at": r["updated_at"],
        })
    return {"projects": projects}


@router.get("/user-projects/{project_id}")
def get_user_project(project_id: int, authorization: Optional[str] = Header(None)):
    user = get_current_user(authorization)
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM saved_projects WHERE id = ? AND user_id = ?",
        (project_id, user["id"])
    ).fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Project not found.")

    return {
        "id": row["id"],
        "name": row["name"],
        "files": json.loads(row["files_json"]),
        "folders": json.loads(row["folders_json"]),
        "chat_messages": json.loads(row["chat_json"]),
        "updated_at": row["updated_at"],
    }


@router.post("/user-projects")
def create_user_project(payload: SaveProjectRequest, authorization: Optional[str] = Header(None)):
    user = get_current_user(authorization)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")

    now = datetime.utcnow().isoformat()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO saved_projects (user_id, name, files_json, folders_json, chat_json, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            user["id"],
            name,
            json.dumps(payload.files),
            json.dumps(payload.folders),
            json.dumps(payload.chat_messages),
            now,
        )
    )
    project_id = cur.lastrowid
    conn.commit()
    conn.close()

    return {"id": project_id, "name": name, "updated_at": now}


@router.put("/user-projects/{project_id}")
def update_user_project(project_id: int, payload: SaveProjectRequest, authorization: Optional[str] = Header(None)):
    user = get_current_user(authorization)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")

    now = datetime.utcnow().isoformat()
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE saved_projects
        SET name = ?, files_json = ?, folders_json = ?, chat_json = ?, updated_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (
            name,
            json.dumps(payload.files),
            json.dumps(payload.folders),
            json.dumps(payload.chat_messages),
            now,
            project_id,
            user["id"],
        )
    )
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found.")
    conn.commit()
    conn.close()

    return {"id": project_id, "name": name, "updated_at": now}


@router.delete("/user-projects/{project_id}")
def delete_user_project(project_id: int, authorization: Optional[str] = Header(None)):
    user = get_current_user(authorization)
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM saved_projects WHERE id = ? AND user_id = ?", (project_id, user["id"]))
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found.")
    conn.commit()
    conn.close()
    return {"message": "Project deleted"}