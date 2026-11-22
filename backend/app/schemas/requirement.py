from typing import Optional
from datetime import datetime
from pydantic import BaseModel


class RequirementBase(BaseModel):
    title: str
    raw_content: str
    file_type: Optional[str] = "text/markdown"


class RequirementCreate(RequirementBase):
    project_id: int


class RequirementResponse(RequirementBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True
