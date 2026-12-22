import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from app.services.ai_service import ai_service

router = APIRouter()

SUPPORTED_EXTS = (".py", ".js", ".mjs", ".ts", ".tsx", ".cjs", ".php", ".java", ".go", ".json", ".txt", ".env")


def build_run_command(tmpdir: str, active_file: str, code: str):
    """Detect language from active_file and return (command_list, error_message)."""
    ext = os.path.splitext(active_file)[1].lower()
    target_script = os.path.normpath(os.path.join(tmpdir, active_file))
    if not target_script.startswith(tmpdir):
        target_script = os.path.join(tmpdir, os.path.basename(active_file))

    if ext == ".py":
        return [sys.executable, "-u", target_script], None

    if ext in (".js", ".mjs", ".cjs"):
        node_bin = shutil.which("node")
        if not node_bin:
            return None, "Node.js is not installed or not in system PATH."
        return [node_bin, target_script], None

    if ext in (".ts", ".tsx"):
        tsx_bin = shutil.which("tsx")
        if tsx_bin:
            return [tsx_bin, target_script], None
        npx_bin = shutil.which("npx")
        if npx_bin:
            return [npx_bin, "--yes", "tsx", target_script], None
        return None, "TypeScript runner (tsx) is not installed or not in system PATH."

    if ext == ".php":
        php_bin = shutil.which("php")
        if not php_bin:
            return None, "PHP CLI is not installed or not in system PATH."
        return [php_bin, "-d", "output_buffering=0", "-d", "implicit_flush=1", target_script], None

    if ext == ".go":
        go_bin = shutil.which("go")
        if not go_bin:
            return None, "Go compiler is not installed or not in system PATH."
        return [go_bin, "run", target_script], None

    if ext == ".java":
        javac_bin = shutil.which("javac")
        java_bin = shutil.which("java")
        if not javac_bin or not java_bin:
            return None, "Java JDK (javac/java) is not installed or not in system PATH."

        match = re.search(r"\bpublic\s+class\s+([A-Za-z_][A-Za-z0-9_]*)", code)
        class_name = match.group(1) if match else os.path.splitext(os.path.basename(target_script))[0]
        java_file = os.path.join(os.path.dirname(target_script), f"{class_name}.java")
        with open(java_file, "w", encoding="utf-8") as f:
            f.write(code)

        comp = subprocess.run([javac_bin, java_file], cwd=os.path.dirname(java_file), capture_output=True, text=True)
        if comp.returncode != 0:
            return None, f"Java Compilation Error:\n{comp.stderr}"
        return [java_bin, "-cp", os.path.dirname(java_file), class_name], None

    return None, f"Unsupported executable file type '{ext}'. Supported: .py, .js, .ts, .tsx, .php, .java, .go"


@router.websocket("/ws/terminal")
async def terminal_websocket(websocket: WebSocket):
    await websocket.accept()
    loop = asyncio.get_running_loop()
    send_queue: asyncio.Queue = asyncio.Queue()
    process = None
    tmpdir_obj = None
    proc_lock = threading.Lock()
    closed = False

    async def sender_loop():
        while not closed:
            try:
                payload = await send_queue.get()
                if payload is None:
                    break
                await websocket.send_json(payload)
            except Exception as e:
                print(f"[ws sender error] {e!r}")
                break

    def enqueue_from_thread(payload: dict):
        if closed:
            return
        try:
            loop.call_soon_threadsafe(send_queue.put_nowait, payload)
        except Exception as e:
            print(f"[ws enqueue error] {e!r}")

    def start_reader_thread(pipe, is_error=False):
        def reader():
            try:
                while True:
                    ch = pipe.read(1)
                    if not ch:
                        break
                    text = ch.decode("utf-8", errors="replace")
                    enqueue_from_thread({
                        "type": "error" if is_error else "output",
                        "data": text,
                    })
            except Exception as e:
                print(f"[ws reader error] {e!r}")

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        return t

    def start_exit_watcher(proc, out_thread, err_thread):
        def watcher():
            try:
                code_ret = proc.wait()
                out_thread.join(timeout=2.0)
                err_thread.join(timeout=2.0)
                enqueue_from_thread({
                    "type": "exit",
                    "data": f"\n[Process exited with code {code_ret}]\n",
                })
            except Exception as e:
                print(f"[ws watcher error] {e!r}")

        t = threading.Thread(target=watcher, daemon=True)
        t.start()
        return t

    sender_task = asyncio.create_task(sender_loop())

    try:
        while True:
            raw_msg = await websocket.receive_text()
            msg = json.loads(raw_msg)
            msg_type = msg.get("type")

            if msg_type == "run":
                with proc_lock:
                    if process and process.poll() is None:
                        process.kill()
                    if tmpdir_obj:
                        try:
                            tmpdir_obj.cleanup()
                        except Exception:
                            pass

                    tmpdir_obj = tempfile.TemporaryDirectory()
                    tmpdir = tmpdir_obj.name

                    files = msg.get("files", {})
                    active_file = (msg.get("activeFile") or "main.py").lstrip("/")
                    code = msg.get("code", "")

                    for rel_path, content in files.items():
                        clean_rel = rel_path.lstrip("/")
                        if clean_rel.endswith(SUPPORTED_EXTS):
                            safe_path = os.path.normpath(os.path.join(tmpdir, clean_rel))
                            if safe_path.startswith(tmpdir):
                                os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                                with open(safe_path, "w", encoding="utf-8") as f:
                                    f.write(content)

                    target_script = os.path.normpath(os.path.join(tmpdir, active_file))
                    if not target_script.startswith(tmpdir):
                        target_script = os.path.join(tmpdir, os.path.basename(active_file))
                    os.makedirs(os.path.dirname(target_script), exist_ok=True)
                    with open(target_script, "w", encoding="utf-8") as f:
                        f.write(code)

                    cmd, err_msg = build_run_command(tmpdir, active_file, code)
                    if err_msg:
                        await send_queue.put({"type": "error", "data": err_msg + "\n"})
                        await send_queue.put({"type": "exit", "data": "[Process exited with code 1]\n"})
                        continue

                    env = os.environ.copy()
                    env["PYTHONUNBUFFERED"] = "1"
                    env["PYTHONIOENCODING"] = "utf-8"

                    process = subprocess.Popen(
                        cmd,
                        cwd=os.path.dirname(target_script),
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        bufsize=0,
                        env=env,
                    )

                    out_t = start_reader_thread(process.stdout, is_error=False)
                    err_t = start_reader_thread(process.stderr, is_error=True)
                    start_exit_watcher(process, out_t, err_t)

            elif msg_type == "stdin":
                user_input = msg.get("data", "")
                with proc_lock:
                    if process and process.poll() is None and process.stdin:
                        try:
                            process.stdin.write((user_input + "\n").encode("utf-8"))
                            process.stdin.flush()
                        except Exception as e:
                            await send_queue.put({"type": "error", "data": f"\n[Stdin Error: {e}]\n"})

            elif msg_type == "kill":
                with proc_lock:
                    if process and process.poll() is None:
                        process.kill()
                        await send_queue.put({
                            "type": "exit",
                            "data": "\n[Process stopped by user]\n",
                        })

    except WebSocketDisconnect as e:
        print(f"[ws] client disconnected code={getattr(e, 'code', None)}")
    except Exception as e:
        print(f"[ws] handler error: {type(e).__name__}: {e}")
    finally:
        closed = True
        try:
            send_queue.put_nowait(None)
        except Exception:
            pass
        sender_task.cancel()
        if process and process.poll() is None:
            process.kill()
        for pipe in (
            getattr(process, "stdin", None),
            getattr(process, "stdout", None),
            getattr(process, "stderr", None),
        ):
            if pipe:
                try:
                    pipe.close()
                except Exception:
                    pass
        if tmpdir_obj:
            try:
                tmpdir_obj.cleanup()
            except Exception:
                pass


class CodeExecuteRequest(BaseModel):
    code: str
    language: str = "python"
    active_file: str = "main.py"
    files: dict[str, str] = {}


class CodeExecuteResponse(BaseModel):
    output: str
    error: str


@router.post("/execute", response_model=CodeExecuteResponse)
async def execute_code(req: CodeExecuteRequest):
    lang_ext_map = {
        "python": "main.py",
        "javascript": "index.js",
        "node": "index.js",
        "typescript": "index.ts",
        "ts": "index.ts",
        "php": "index.php",
        "java": "Main.java",
        "go": "main.go",
    }
    target_name = req.active_file or lang_ext_map.get(req.language.lower(), "main.py")

    with tempfile.TemporaryDirectory() as tmpdir:
        for rel_path, content in req.files.items():
            clean_rel = rel_path.lstrip("/")
            if clean_rel.endswith(SUPPORTED_EXTS):
                safe_path = os.path.normpath(os.path.join(tmpdir, clean_rel))
                if safe_path.startswith(tmpdir):
                    os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                    with open(safe_path, "w", encoding="utf-8") as f:
                        f.write(content)

        script_path = os.path.join(tmpdir, os.path.basename(target_name))
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(req.code)

        cmd, err_msg = build_run_command(tmpdir, os.path.basename(target_name), req.code)
        if err_msg:
            return CodeExecuteResponse(output="", error=err_msg)

        try:
            proc = subprocess.run(
                cmd,
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=15,
            )
            return CodeExecuteResponse(output=proc.stdout, error=proc.stderr)
        except subprocess.TimeoutExpired:
            return CodeExecuteResponse(output="", error="Execution timed out (15s limit).")
        except Exception as e:
            return CodeExecuteResponse(output="", error=str(e))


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
1. Python (FastAPI / Flask / CLI)
2. JavaScript / TypeScript (Node.js + Express / CLI)
3. PHP (Laravel / Core PHP CLI)
4. Java (Spring Boot / Core Java CLI)
5. Go (Gin / net/http / Core Go CLI)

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
  - When building a React app, always include `App.jsx` as the main root component (and modular subcomponents like `components/Navbar.jsx`, plus `styles.css` for responsive styling).
  - In `.jsx` files, use standard `React.useState`, `React.useEffect` (or `import React, { useState, useEffect } from 'react';`) and `export default function App()` so our browser Babel preview compiles and renders it cleanly!
  - Never rely on external npm UI packages (like lucide-react or framer-motion) inside generated `.jsx` files unless using inline SVGs or emojis, so Live Preview works with zero missing-module errors.
- HTML/CSS/JS SINGLE-PAGE PREVIEW RULE: For plain web apps with multiple views (e.g., Login + Signup), build them inside a single `index.html` using section/form toggling in `script.js` (NOT separate `.html` pages).
- Do NOT use external image URLs (`http://` or `https://`); use CSS gradients, inline SVG, or emojis instead.
- STRICT RESPONSIVE DESIGN RULES (MANDATORY FOR ALL FRONTEND UI):
  1. Start CSS with `* { box-sizing: border-box; margin: 0; padding: 0; }`.
  2. Never use fixed pixel widths on containers, cards, or grids (use fluid `width: 100%`, `max-width`, Flexbox, or CSS Grid). Use `min-height: 100vh`.
  3. Include explicit `@media` queries for Mobile (`max-width: 600px`), Tablet (`min-width: 601px` and `max-width: 1024px`), and Desktop (`min-width: 1025px`).
- BACKEND 5-LANGUAGE ARCHITECTURE & INTERACTIVE TERMINAL RULE:
  - When asked for a backend CLI/interactive program in Python (`input()`), Node.js (`readline`), PHP (`fgets(STDIN)`), Java (`Scanner(System.in)`), or Go (`bufio.NewReader(os.Stdin)` / `fmt.Scanln`), always flush prompts immediately (`flush=True` in Python, `process.stdout.write` in Node, `echo` in PHP, `System.out.print` in Java, `fmt.Print` in Go) so prompts appear immediately in the interactive terminal before waiting for user input.
  - When asked for a web/API backend in Python, Node.js, PHP, Java, or Go, generate a clean multi-file project (entry point, routes/controllers, models/schemas, validation, error handling, and `README.md` with run instructions).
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