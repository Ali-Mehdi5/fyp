import ast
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
    lang = (payload.language or "plaintext").lower()
    static_diagnostic = ""

    # Real AST syntax check for Python files before AI deep inspection
    if lang == "python":
        try:
            ast.parse(payload.code)
            static_diagnostic = "Static AST Syntax Check: Passed (0 syntax errors)."
        except SyntaxError as syn_err:
            static_diagnostic = (
                f"Static AST Syntax Error detected at Line {syn_err.lineno}, "
                f"Column {syn_err.offset}: {syn_err.msg} -> `{syn_err.text.strip() if syn_err.text else ''}`"
            )

    prompt = f"""
    You are an expert multi-language compiler engineer and security code auditor supporting React.js (JSX), JavaScript/TypeScript, Python, PHP, Java, Go, HTML, and CSS.
    {static_diagnostic}

    Analyze this {payload.language} code thoroughly for:
    1. Syntax & Compilation Errors (missing brackets, semicolons, wrong imports, invalid JSX tags, type mismatches)
    2. Runtime & Logic Bugs (off-by-one loops, null/undefined dereferences, division by zero, unhandled promises/exceptions, infinite loops)
    3. Security & Best-Practice Issues (SQL injection, XSS, hardcoded secrets, missing input validation)

    ```{payload.language}
    {payload.code}
    ```

    Provide the complete, clean, bug-free corrected code and a concise, line-by-line bullet summary of every bug found and fixed.
    Return STRICT JSON ONLY matching this exact schema:
    {{
        "fixed_code": "full corrected code here (never partial snippets)",
        "explanation": "1. [Line X] Bug description -> Fix applied\\n2. ..."
    }}
    """
    try:
        system_instruction = (
            "You are a senior multi-language code auditor. Always return valid raw JSON with "
            "'fixed_code' and 'explanation' keys only."
        )
        res = ai_service.generate_json(prompt, system_instruction)

        if isinstance(res, dict) and "fixed_code" in res:
            if static_diagnostic and "Syntax Error" in static_diagnostic:
                res["explanation"] = f"{static_diagnostic}\n\n{res.get('explanation', '')}"
            return res

        if isinstance(res, str):
            match = re.search(r'\{.*\}', res, re.DOTALL)
            if match:
                return json.loads(match.group(0))
    except Exception as e:
        print(f"Real AI Audit Error: {e}")
        return {
            "fixed_code": payload.code,
            "explanation": f"{static_diagnostic}\nAI Audit failed to process: {str(e)}".strip()
        }

    return {
        "fixed_code": payload.code,
        "explanation": static_diagnostic or "No response generated from AI."
    }