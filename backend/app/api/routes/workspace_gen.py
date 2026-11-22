from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.ai_service import ai_service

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
    system_prompt = """You are DevPilot AI, an expert full-stack software architect.
Given a user request, generate clean, complete, runnable project files.
You MUST respond ONLY with a valid JSON object matching this exact schema:
{
  "summary": "Short 1-2 sentence summary of what was created",
  "files": [
    {
      "path": "index.html",
      "language": "html",
      "content": "<div>...</div>"
    }
  ]
}
Rules:
- For web apps, generate clean HTML, modern CSS, and vanilla JS so they work immediately in Live Preview.
- STRICT RESPONSIVE DESIGN RULES (MANDATORY FOR ALL 3 VIEWPORTS):
  1. Start CSS with `* { box-sizing: border-box; margin: 0; padding: 0; }` (valid CSS universal selector, never `-`).
  2. Never use fixed pixel widths on containers, cards, or grids (always use fluid `width: 100%`, `max-width`, Flexbox, or CSS Grid with `auto-fit`/`minmax`). Use `min-height: 100vh` instead of fixed `height: 100vh`.
  3. Always include explicit `@media` queries covering all three device breakpoints:
     - Mobile (`@media (max-width: 600px)`): single-column stacked layout, full-width buttons/inputs, compact padding (`1rem`), readable font sizes.
     - Tablet (`@media (min-width: 601px) and (max-width: 1024px)`): 2-column grid/flex adjustments and balanced spacing.
     - Desktop (`@media (min-width: 1025px)`): multi-column layout with centered `max-width: 1200px` container.
- For Python tasks, generate clean modular .py files with sample runnable output.
- Keep HTML, CSS, and JS concise and clean without verbose comments so the full JSON response completes cleanly.
- Allowed language values: "html", "css", "javascript", "python", "json", "markdown".
- Do NOT wrap the response in markdown code fences. Return raw JSON only."""

    user_message = f"Existing files in workspace: {req.existing_files}\n\nUser Request: {req.prompt}"

    try:
        parsed = ai_service.generate_json(prompt=user_message, system_instruction=system_prompt)
        return WorkspaceGenerateResponse(**parsed)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Generation failed: {str(e)}")