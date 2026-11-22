import json
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

router = APIRouter()

class WorkspaceGenerateRequest(BaseModel):
    prompt: str
    existing_files: list[str] = []

class GeneratedFile(BaseModel):
    path: str
    content: str
    language: str

class WorkspaceGenerateResponse(BaseModel):
    files: list[GeneratedFile]
    summary: str

@router.post("/generate-workspace", response_model=WorkspaceGenerateResponse)
async def generate_workspace(req: WorkspaceGenerateRequest):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY missing in .env")

    client = Groq(api_key=api_key)

    system_prompt = """You are DevPilot AI, an expert full-stack software architect.
Given a user request, generate clean, complete, runnable project files.
You MUST respond ONLY with a valid JSON object matching this exact schema:
{
  "summary": "Short 1-2 sentence summary of what was created",
  "files": [
    {
      "path": "index.html",
      "language": "html",
      "content": "<!DOCTYPE html>..."
    }
  ]
}
Rules:
- For web apps, use clean HTML, modern CSS, and vanilla JS so they work immediately in Live Preview (link style.css and script.js properly).
- For Python tasks, create clean modular .py files with sample runnable output.
- Allowed language values: "html", "css", "javascript", "python", "json", "markdown".
- Do NOT wrap the response in markdown code fences. Return raw JSON only."""

    user_message = f"Existing files in workspace: {req.existing_files}\n\nUser Request: {req.prompt}"

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.3,
            response_format={"type": "json_object"},
        )

        raw_content = completion.choices[0].message.content
        parsed = json.loads(raw_content)
        return WorkspaceGenerateResponse(**parsed)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Generation failed: {str(e)}")