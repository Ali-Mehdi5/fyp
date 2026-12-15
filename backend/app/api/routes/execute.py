import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from app.services.ai_service import ai_service

router = APIRouter()

# --- 1. Real-Time Interactive WebSocket Terminal (Windows & --reload Safe) ---
@router.websocket("/ws/terminal")
async def terminal_websocket(websocket: WebSocket):
    await websocket.accept()
    loop = asyncio.get_running_loop()
    process = None
    tmpdir_obj = None

    def start_reader_thread(pipe, is_error=False):
        def reader():
            try:
                while True:
                    ch = pipe.read(1)
                    if not ch:
                        break
                    text = ch.decode("utf-8", errors="replace")
                    asyncio.run_coroutine_threadsafe(
                        websocket.send_json({
                            "type": "error" if is_error else "output",
                            "data": text
                        }),
                        loop,
                    )
            except Exception:
                pass

        t = threading.Thread(target=reader, daemon=True)
        t.start()

    def start_exit_watcher(proc):
        def watcher():
            try:
                code_ret = proc.wait()
                asyncio.run_coroutine_threadsafe(
                    websocket.send_json({
                        "type": "exit",
                        "data": f"\n[Process exited with code {code_ret}]\n"
                    }),
                    loop,
                )
            except Exception:
                pass

        t = threading.Thread(target=watcher, daemon=True)
        t.start()

    try:
        while True:
            raw_msg = await websocket.receive_text()
            msg = json.loads(raw_msg)
            msg_type = msg.get("type")

            if msg_type == "run":
                if process and process.poll() is None:
                    process.kill()
                if tmpdir_obj:
                    tmpdir_obj.cleanup()

                tmpdir_obj = tempfile.TemporaryDirectory()
                tmpdir = tmpdir_obj.name

                files = msg.get("files", {})
                active_file = msg.get("activeFile", "main.py")
                code = msg.get("code", "")

                for rel_path, content in files.items():
                    if rel_path.endswith(".py"):
                        safe_path = os.path.normpath(os.path.join(tmpdir, rel_path))
                        if safe_path.startswith(tmpdir):
                            os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                            with open(safe_path, "w", encoding="utf-8") as f:
                                f.write(content)

                target_script = os.path.normpath(os.path.join(tmpdir, active_file))
                if not target_script.startswith(tmpdir):
                    target_script = os.path.join(tmpdir, "main.py")
                os.makedirs(os.path.dirname(target_script), exist_ok=True)
                with open(target_script, "w", encoding="utf-8") as f:
                    f.write(code)

                process = subprocess.Popen(
                    [sys.executable, "-u", target_script],
                    cwd=tmpdir,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                )

                start_reader_thread(process.stdout, is_error=False)
                start_reader_thread(process.stderr, is_error=True)
                start_exit_watcher(process)

            elif msg_type == "stdin":
                user_input = msg.get("data", "")
                if process and process.poll() is None and process.stdin:
                    process.stdin.write((user_input + "\n").encode("utf-8"))
                    process.stdin.flush()

            elif msg_type == "kill":
                if process and process.poll() is None:
                    process.kill()
                    await websocket.send_json({
                        "type": "exit",
                        "data": "\n[Process stopped by user]\n"
                    })

    except WebSocketDisconnect:
        pass
    finally:
        if process and process.poll() is None:
            process.kill()
        if tmpdir_obj:
            tmpdir_obj.cleanup()


# --- 2. HTTP Python Code Execution Endpoint (Fallback) ---
class CodeExecuteRequest(BaseModel):
    code: str
    language: str = "python"
    files: dict[str, str] = {}

class CodeExecuteResponse(BaseModel):
    output: str
    error: str

@router.post("/execute", response_model=CodeExecuteResponse)
async def execute_code(req: CodeExecuteRequest):
    if req.language.lower() != "python":
        return CodeExecuteResponse(output="", error=f"Unsupported language: {req.language}")

    with tempfile.TemporaryDirectory() as tmpdir:
        for rel_path, content in req.files.items():
            if rel_path.endswith(".py"):
                safe_path = os.path.normpath(os.path.join(tmpdir, rel_path))
                if safe_path.startswith(tmpdir):
                    os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                    with open(safe_path, "w", encoding="utf-8") as f:
                        f.write(content)

        script_path = os.path.join(tmpdir, "__run_main__.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(req.code)

        try:
            proc = subprocess.run(
                [sys.executable, script_path],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=10,
            )
            return CodeExecuteResponse(output=proc.stdout, error=proc.stderr)
        except subprocess.TimeoutExpired:
            return CodeExecuteResponse(
                output="",
                error="Execution timed out (10s limit).",
            )
        except Exception as e:
            return CodeExecuteResponse(output="", error=str(e))


# --- 3. Multi-Turn AI Workspace Generator Endpoint (React.js + 5 Backend Languages) ---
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
You build responsive Frontend apps (HTML/CSS/JS and React.js) as well as clean, modular Backend architectures across 5 core backend programming languages:
1. Python (FastAPI / Flask)
2. JavaScript / TypeScript (Node.js + Express)
3. PHP (Laravel / Core PHP)
4. Java (Spring Boot)
5. Go (Gin / net/http)

You MUST respond ONLY with a valid JSON object matching this exact schema:
{
  "summary": "Short 1-2 sentence summary of what was created or updated",
  "files": [
    {
      "path": "App.jsx",
      "language": "jsx",
      "content": "..."
    }
  ]
}

Rules:
- ITERATIVE MEMORY RULE: Inspect CURRENT WORKSPACE FILES and preserve existing features, IDs, classes, and structure unless asked to replace them. Return complete file contents for every file you create or modify (never partial diffs or placeholders).
- REACT.JS LIVE PREVIEW RULE:
  * When building a React app, always include `App.jsx` as the main root component (and modular subcomponents like `components/Navbar.jsx`, plus `styles.css` for responsive styling).
  * In `.jsx` files, use standard `React.useState`, `React.useEffect` (or `import React, { useState, useEffect } from 'react';`) and `export default function App()` so our browser Babel preview compiles and renders it cleanly!
  * Never rely on external npm UI packages (like lucide-react or framer-motion) inside generated `.jsx` files unless using inline SVGs or emojis, so Live Preview works with zero missing-module errors.
- HTML/CSS/JS SINGLE-PAGE PREVIEW RULE: For plain web apps with multiple views (e.g., Login + Signup), build them inside a single `index.html` using section/form toggling in `script.js` (NOT separate `.html` pages).
- Do NOT use external image URLs (`http://` or `https://`); use CSS gradients, inline SVG, or emojis instead.
- STRICT RESPONSIVE DESIGN RULES (MANDATORY FOR ALL FRONTEND UI):
  1. Start CSS with `* { box-sizing: border-box; margin: 0; padding: 0; }`.
  2. Never use fixed pixel widths on containers, cards, or grids (use fluid `width: 100%`, `max-width`, Flexbox, or CSS Grid). Use `min-height: 100vh`.
  3. Include explicit `@media` queries for Mobile (`max-width: 600px`), Tablet (`min-width: 601px` and `max-width: 1024px`), and Desktop (`min-width: 1025px`).
- BACKEND 5-LANGUAGE ARCHITECTURE RULE:
  * When asked for a backend in Python, Node.js, PHP, Java, or Go, generate a clean multi-file project (entry point, routes/controllers, models/schemas, validation, error handling, and `README.md` with run instructions).
  * For Python CLI/scripts, always call the entry function inside `if __name__ == "__main__": ...` (interactive `input()` is fully supported).
- Allowed language values: "html", "css", "javascript", "jsx", "typescript", "python", "php", "java", "go", "sql", "json", "markdown".
- Do NOT wrap the response in markdown code fences. Return raw JSON object only, never a JSON array."""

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
        if isinstance(parsed, list):
            parsed = {"summary": "Updated workspace files successfully.", "files": parsed}
        if not isinstance(parsed, dict):
            raise ValueError("AI did not return a valid JSON object.")

        raw_files = parsed.get("files", [])
        valid_files = [
            f for f in raw_files
            if isinstance(f, dict) and {"path", "content", "language"}.issubset(f.keys())
        ]
        return WorkspaceGenerateResponse(
            summary=parsed.get("summary", "Updated workspace files successfully."),
            files=valid_files,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Generation failed: {str(e)}")
    