from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.session import Base


class UserStory(Base):
    __tablename__ = "user_stories"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False, index=True)
    user_role = Column(String, nullable=False)
    action = Column(String, nullable=False)
    benefit = Column(String, nullable=False)
    acceptance_criteria = Column(Text, nullable=True)
    priority = Column(String, default="Medium")
    
    requirement_id = Column(Integer, ForeignKey("requirements.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    requirement = relationship("Requirement", backref="user_stories")
    project = relationship("Project", backref="user_stories")
