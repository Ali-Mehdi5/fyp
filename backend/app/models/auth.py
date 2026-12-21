from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, JSON
from sqlalchemy.sql import func
from app.db.session import Base

USER_FK = "users.id"


class UserSession(Base):
    __tablename__ = "sessions"
    token = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey(USER_FK, ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class EmailOtp(Base):
    __tablename__ = "email_otps"
    email = Column(String, primary_key=True)
    otp_code = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)


class SavedProject(Base):
    __tablename__ = "saved_projects"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey(USER_FK, ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    files_json = Column(JSON, nullable=False)
    folders_json = Column(JSON, nullable=False)
    chat_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class GithubLink(Base):
    __tablename__ = "user_github_links"
    user_id = Column(Integer, ForeignKey(USER_FK, ondelete="CASCADE"), primary_key=True)
    gh_username = Column(String, nullable=False)
    gh_name = Column(String)
    gh_email = Column(String)
    gh_avatar = Column(String)
    gh_access_token = Column(String)
    linked_at = Column(DateTime(timezone=True), server_default=func.now())


class GithubOtp(Base):
    __tablename__ = "github_login_otps"
    user_id = Column(Integer, ForeignKey(USER_FK, ondelete="CASCADE"), primary_key=True)
    gh_username = Column(String, nullable=False)
    gh_name = Column(String)
    gh_email = Column(String, nullable=False)
    gh_avatar = Column(String)
    otp_code = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)