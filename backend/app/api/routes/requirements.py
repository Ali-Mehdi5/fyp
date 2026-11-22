from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.project import Project
from app.models.requirement import Requirement
from app.schemas.requirement import RequirementCreate, RequirementResponse

router = APIRouter(prefix="/requirements", tags=["PRD Requirements"])


@router.post("/", response_model=RequirementResponse, status_code=status.HTTP_201_CREATED)
def create_requirement(req_in: RequirementCreate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == req_in.project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project with id {req_in.project_id} does not exist. Please create a project first."
        )

    db_req = Requirement(
        title=req_in.title,
        raw_content=req_in.raw_content,
        file_type=req_in.file_type,
        project_id=req_in.project_id
    )
    db.add(db_req)
    db.commit()
    db.refresh(db_req)
    return db_req


@router.get("/project/{project_id}", response_model=List[RequirementResponse])
def get_project_requirements(project_id: int, db: Session = Depends(get_db)):
    return db.query(Requirement).filter(Requirement.project_id == project_id).all()
