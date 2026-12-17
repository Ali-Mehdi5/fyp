import hmac
import secrets
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .auth_projects import get_conn, hash_password, send_otp_email, validate_strong_password

router = APIRouter(tags=["Forgot Password"])


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    otp: str
    new_password: str


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    email = payload.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="Please enter your registered email address.")

    conn = get_conn()
    try:
        user = conn.execute("SELECT id, full_name, email FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="No account found with this email address.")

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat()

        send_otp_email(email, user["full_name"], otp_code)

        conn.execute(
            "INSERT OR REPLACE INTO email_otps (email, otp_code, expires_at) VALUES (?, ?, ?)",
            (email, otp_code, expires_at),
        )
        conn.commit()
        return {"message": f"Password reset OTP has been sent to {email}."}
    finally:
        conn.close()


@router.post("/auth/reset-password")
def reset_password(payload: ResetPasswordRequest):
    email = payload.email.strip().lower()
    otp = payload.otp.strip()
    new_password = payload.new_password

    if not email or not otp:
        raise HTTPException(status_code=400, detail="Email and OTP are required.")

    validate_strong_password(new_password)

    conn = get_conn()
    try:
        otp_row = conn.execute("SELECT * FROM email_otps WHERE email = ?", (email,)).fetchone()
        if not otp_row:
            raise HTTPException(status_code=400, detail="No password reset request found for this email.")

        if datetime.utcnow() > datetime.fromisoformat(otp_row["expires_at"]):
            raise HTTPException(status_code=400, detail="OTP has expired. Please request a new code.")

        if not hmac.compare_digest(otp_row["otp_code"], otp):
            raise HTTPException(status_code=400, detail="Invalid OTP code. Please check your email and try again.")

        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")

        new_hash = hash_password(new_password)
        conn.execute("UPDATE users SET password_hash = ?, is_verified = 1 WHERE id = ?", (new_hash, user["id"]))
        conn.execute("DELETE FROM email_otps WHERE email = ?", (email,))
        # Security: Purane active sessions invalidate kar dein
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        conn.commit()

        return {"message": "Password reset successfully! You can now log in with your new password."}
    finally:
        conn.close()