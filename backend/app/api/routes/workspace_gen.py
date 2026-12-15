from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.ai_service import ai_service

router = APIRouter()

class ChatMessage(BaseModel):
    role: str
    content: str

class WorkspaceFileSnapshot(BaseModel):
    path: str
    content: str
    language: str = "plaintext"

class WorkspaceGenerateRequest(BaseModel):
    prompt: str
    existing_files: list[str] = []
    workspace_files: list[WorkspaceFileSnapshot] = []
    history: list[ChatMessage] = []

class GeneratedFile(BaseModel):
    path: str
    content: str
    language: str

class WorkspaceGenerateResponse(BaseModel):
    files: list[GeneratedFile]
    summary: str

@router.post("/generate-workspace", response_model=WorkspaceGenerateResponse)
async def generate_workspace(req: WorkspaceGenerateRequest):
    system_prompt = """You are DevPilot AI, an expert full-stack software architect with full memory of the user's conversation and current workspace files.
Given the conversation history, current workspace files, and the latest user request, generate or update clean, complete, runnable project files.
You MUST respond ONLY with a valid JSON object matching this exact schema:
{
  "summary": "Short 1-2 sentence summary of what was created or updated",
  "files": [
    {
      "path": "index.html",
      "language": "html",
      "content": "<div>...</div>"
    }
  ]
}
Rules:
- ITERATIVE MEMORY RULE: When the user asks to modify, fix, or extend existing work, inspect the provided CURRENT WORKSPACE FILES and preserve existing features, IDs, classes, and structure unless the user asks to replace them. Return complete file contents for every file you create or modify (never partial diffs or `// ... existing code ...` placeholders).
- For web apps, generate clean HTML, modern CSS, and vanilla JS so they work immediately in Live Preview. Do NOT use external image URLs (`http://` or `https://` in `<img src>` or `background-image`); use CSS gradients, inline SVG, or emojis instead.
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

    if req.workspace_files:
        files_block = "\n\n".join(
            f"--- FILE: {f.path} ({f.language}) ---\n{f.content}"
            for f in req.workspace_files
        )
    else:
        files_block = f"File names: {req.existing_files}" if req.existing_files else "None (empty workspace)"

    user_message = (
        f"CURRENT WORKSPACE FILES (MEMORY):\n{files_block}\n\n"
        f"LATEST USER REQUEST:\n{req.prompt}"
    )

    history_dicts = [{"role": m.role, "content": m.content} for m in req.history]

    try:
        parsed = ai_service.generate_json(
            prompt=user_message,
            system_instruction=system_prompt,
            history=history_dicts,
        )
        if isinstance(parsed.get("files"), list):
            parsed["files"] = [
                f for f in parsed["files"]
                if isinstance(f, dict) and {"path", "content", "language"}.issubset(f.keys())
            ]
        return WorkspaceGenerateResponse(**parsed)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Generation failed: {str(e)}")