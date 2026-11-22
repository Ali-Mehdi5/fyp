import json
import re
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.requirement import Requirement
from app.models.user_story import UserStory
from app.models.task import Task
from app.schemas.user_story import UserStoryResponse
from app.schemas.task import TaskResponse
from app.services.ai_service import ai_service
from app.services.prompts import USER_STORY_SYSTEM_PROMPT, TASK_BREAKDOWN_SYSTEM_PROMPT

router = APIRouter(prefix="/generate", tags=["AI Engine Operations"])


class AuditRequest(BaseModel):
    code: str
    language: str = "javascript"


@router.post("/user-stories/{requirement_id}", response_model=List[UserStoryResponse])
def generate_user_stories_from_prd(requirement_id: int, db: Session = Depends(get_db)):
    requirement = db.query(Requirement).filter(Requirement.id == requirement_id).first()
    if not requirement:
        raise HTTPException(status_code=404, detail="Requirement document not found")

    prompt = f"Project Requirement Document Title: {requirement.title}\n\nContent:\n{requirement.raw_content}"
    
    try:
        ai_data = ai_service.generate_json(prompt, USER_STORY_SYSTEM_PROMPT)
        generated_stories = ai_data.get("user_stories", [])
        
        saved_stories = []
        for story in generated_stories:
            db_story = UserStory(
                title=story.get("title", "Untitled Story"),
                user_role=story.get("user_role", "User"),
                action=story.get("action", ""),
                benefit=story.get("benefit", ""),
                acceptance_criteria=story.get("acceptance_criteria", ""),
                priority=story.get("priority", "Medium"),
                requirement_id=requirement.id,
                project_id=requirement.project_id
            )
            db.add(db_story)
            saved_stories.append(db_story)
            
        db.commit()
        for s in saved_stories:
            db.refresh(s)
            
        return saved_stories
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Generation Failed: {str(e)}")


@router.post("/tasks/{user_story_id}", response_model=List[TaskResponse])
def generate_tasks_from_story(user_story_id: int, db: Session = Depends(get_db)):
    story = db.query(UserStory).filter(UserStory.id == user_story_id).first()
    if not story:
        raise HTTPException(status_code=404, detail="User story not found")

    prompt = f"User Story: {story.title}\nAs a {story.user_role}, I want to {story.action} so that {story.benefit}.\nAcceptance Criteria:\n{story.acceptance_criteria}"

    try:
        ai_data = ai_service.generate_json(prompt, TASK_BREAKDOWN_SYSTEM_PROMPT)
        generated_tasks = ai_data.get("tasks", [])
        
        saved_tasks = []
        for t in generated_tasks:
            db_task = Task(
                title=t.get("title", "Untitled Task"),
                description=t.get("description", ""),
                status="todo",
                priority=t.get("priority", "Medium"),
                estimated_hours=t.get("estimated_hours", 4),
                user_story_id=story.id,
                project_id=story.project_id
            )
            db.add(db_task)
            saved_tasks.append(db_task)
            
        db.commit()
        for tk in saved_tasks:
            db.refresh(tk)
            
        return saved_tasks
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Task Breakdown Failed: {str(e)}")


@router.post("/audit")
def audit_code(payload: AuditRequest):
    prompt = f"""
    You are an expert code auditor.
    Analyze this {payload.language} code for ALL bugs, missing semicolons, syntax issues, or logic errors:

    ```javascript
    {payload.code}
    ```

    Provide the fully fixed code and a clear explanation.
    Return STRICT JSON ONLY format:
    {{
        "fixed_code": "full corrected code here",
        "explanation": "detailed summary of all fixes applied"
    }}
    """
    try:
        system_instruction = "You are a senior AI code reviewer. Always output valid JSON with 'fixed_code' and 'explanation' keys."
        res = ai_service.generate_json(prompt, system_instruction)
        
        if isinstance(res, dict) and "fixed_code" in res:
            return res
            
        if isinstance(res, str):
            match = re.search(r'\{.*\}', res, re.DOTALL)
            if match:
                return json.loads(match.group(0))
    except Exception as e:
        print(f"Real AI Audit Error: {e}")
        return {
            "fixed_code": payload.code,
            "explanation": f"AI Audit failed to process: {str(e)}"
        }

    return {
        "fixed_code": payload.code,
        "explanation": "No response generated from AI."
    }