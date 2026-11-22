from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class UserStoryBase(BaseModel):
    title: str
    user_role: str
    action: str
    benefit: str
    acceptance_criteria: Optional[str] = None
    priority: Optional[str] = "Medium"


class UserStoryCreate(UserStoryBase):
    requirement_id: int
    project_id: int


class UserStoryResponse(UserStoryBase):
    id: int
    requirement_id: int
    project_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
