import hmac
from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.auth import EmailOtp, UserSession
from app.models.user import User

from .auth_projects import hash_password, now_utc, send_new_otp, validate_strong_password

router = APIRouter(tags=["Forgot Password"])


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    email: str
    otp: str
    new_password: str


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="Please enter your registered email address.")
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with this email address.")
    send_new_otp(db, email, user.full_name)
    db.commit()
    return {"message": f"Password reset OTP has been sent to {email}."}


@router.post("/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    otp = payload.otp.strip()
    if not email or not otp:
        raise HTTPException(status_code=400, detail="Email and OTP are required.")
    validate_strong_password(payload.new_password)

    row = db.get(EmailOtp, email)
    if not row:
        raise HTTPException(status_code=400, detail="No password reset request found for this email.")
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if now_utc() > expires:
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new code.")
    if not hmac.compare_digest(row.otp_code.encode(), otp.encode()):
        raise HTTPException(status_code=400, detail="Invalid OTP code. Please check your email and try again.")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.hashed_password = hash_password(payload.new_password)
    user.is_verified = True
    db.delete(row)
    db.query(UserSession).filter(UserSession.user_id == user.id).delete()  # log out old sessions
    db.commit()
    return {"message": "Password reset successfully! You can now log in with your new password."}