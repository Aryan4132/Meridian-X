import logging
import os
import tempfile
import subprocess

def _get_venv_executable(name: str) -> str:
    import platform
    sys_os = platform.system()
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bin_dir = "Scripts" if sys_os == "Windows" else "bin"
    ext = ".exe" if sys_os == "Windows" else ""
    target_path = os.path.join(backend_dir, "venv", bin_dir, f"{name}{ext}")
    if os.path.exists(target_path):
        return target_path
    import shutil
    which_path = shutil.which(name)
    if which_path:
        return which_path
    return name


def check_docker_available() -> bool:
    try:
        # Run docker info to check if Docker is running
        res = subprocess.run(
            ["docker", "info"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3.0
        )
        return res.returncode == 0
    except Exception:
        return False

def run_python(code: str, timeout: float = 10.0) -> str:
    # Save the code to a temp file
    temp_dir = tempfile.gettempdir()
    file_name = f"sandbox_{os.getpid()}_{time_stamp()}.py"
    temp_path = os.path.join(temp_dir, file_name)
    
    with open(temp_path, "w", encoding="utf-8") as f:
        f.write(code)
        
    try:
        if check_docker_available():
            # Run inside Docker sandbox
            cmd = [
                "docker", "run", "--rm",
                "-v", f"{temp_dir}:/sandbox",
                "-w", "/sandbox",
                "-m", "128m",
                "--cpus", "1.0",
                "python:3.11-slim",
                "python", file_name
            ]
            res = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout
            )
            output = res.stdout
            error = res.stderr
            
            result_lines = ["[Docker Isolation Sandbox]"]
            if output:
                result_lines.append("--- STDOUT ---")
                result_lines.append(output)
            if error:
                result_lines.append("--- STDERR ---")
                result_lines.append(error)
                
            return "\n".join(result_lines) if len(result_lines) > 1 else "Code executed successfully with no output inside Docker."
        else:
            # Check MERIDIAN_ALLOW_HOST_CODE_EXEC gate (SEC-10)
            # SEC-FIX: default flipped to false — host-side execution of
            # LLM-generated code is opt-in, not silently enabled.
            allow_host_exec = os.environ.get("MERIDIAN_ALLOW_HOST_CODE_EXEC", "false").lower() == "true"
            if not allow_host_exec:
                try:
                    from src.core.audit_logger import log_sensitive_action
                    log_sensitive_action(
                        category="CODE_EXECUTION",
                        action="run_python",
                        details={"reason": "Docker unavailable and MERIDIAN_ALLOW_HOST_CODE_EXEC is set to false"},
                        status="BLOCKED"
                    )
                except Exception:
                    logging.getLogger(__name__).debug("Suppressed error", exc_info=True)
                return (
                    "Error: Code execution blocked. Docker container sandbox is unavailable and "
                    "host code execution is disabled (MERIDIAN_ALLOW_HOST_CODE_EXEC=false)."
                )

            # Fallback to host execution
            python_exe = _get_venv_executable("python")
                
            res = subprocess.run(
                [python_exe, temp_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=timeout
            )
            output = res.stdout
            error = res.stderr
            
            result_lines = ["[WARNING: Docker unavailable. Running with restricted host subprocess isolation]"]
            if output:
                result_lines.append("--- STDOUT ---")
                result_lines.append(output)
            if error:
                result_lines.append("--- STDERR ---")
                result_lines.append(error)
                
            return "\n".join(result_lines) if len(result_lines) > 1 else "Code executed successfully with no output."
    except subprocess.TimeoutExpired:
        return f"Execution timed out after {timeout} seconds."
    except Exception as e:
        return f"Python runner failed: {str(e)}"
    finally:
        try:
            os.remove(temp_path)
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

def open_editor(file: str) -> str:
    # Attempt to open the file in VS Code (assumes `code` is in system PATH)
    # N-2 fix: use shell=False with a list to prevent shell injection via file path.
    try:
        subprocess.Popen(["code", file], shell=False)
        return f"Successfully spawned editor window (VS Code) for file: {file}"
    except Exception as e:
        return f"Failed to open VS Code: {str(e)}"

def git_status(repo_path: str) -> str:
    # N-2 fix: shell=False with list avoids shell injection and is preferred on all platforms.
    try:
        out = subprocess.check_output(["git", "status", "--short"], cwd=repo_path, shell=False, stderr=subprocess.STDOUT).decode('utf-8')
        return out if out.strip() else "Git directory clean, no changes."
    except Exception as e:
        return f"Git status failed: {str(e)}"

def git_commit(message: str, repo_path: str) -> str:
    # N-2 fix: shell=False list form prevents injection via commit message content.
    try:
        # stage and commit
        subprocess.check_call(["git", "add", "."], cwd=repo_path, shell=False)
        out = subprocess.check_output(["git", "commit", "-m", message], cwd=repo_path, shell=False).decode('utf-8')
        return f"Git commit successful:\n{out}"
    except Exception as e:
        return f"Git commit failed: {str(e)}"

def git_diff(repo_path: str) -> str:
    # N-2 fix: shell=False with list.
    try:
        out = subprocess.check_output(["git", "diff", "HEAD"], cwd=repo_path, shell=False).decode('utf-8')
        return out if out.strip() else "No diff changes detected against HEAD."
    except Exception as e:
        return f"Git diff failed: {str(e)}"

def git_create_snapshot(repo_path: str = ".") -> str:
    """Creates a temporary pre-task stash/snapshot so broken modifications can be reverted."""
    try:
        import time
        status = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo_path, shell=False).decode('utf-8').strip()
        if not status:
            return "Workspace clean. No unstaged snapshot needed."
        snap_tag = f"meridian_auto_snap_{int(time.time())}"
        subprocess.check_call(["git", "stash", "create", snap_tag], cwd=repo_path, shell=False)
        return f"Snapshot created: {snap_tag}"
    except Exception as e:
        return f"Failed to create snapshot: {e}"

def git_rollback(repo_path: str = ".") -> str:
    """Discards uncommitted changes and restores the workspace to the last clean git state."""
    try:
        subprocess.check_call(["git", "checkout", "--", "."], cwd=repo_path, shell=False)
        subprocess.check_call(["git", "clean", "-fd"], cwd=repo_path, shell=False)
        return "Workspace rolled back cleanly. All modified files restored to HEAD."
    except Exception as e:
        return f"Rollback failed: {e}"

def search_codebase(query: str, path: str) -> str:
    # Use ripgrep or fallback to manual python file search inside the path
    # N-2 fix: shell=False with list; query passed as a separate arg to prevent injection.
    try:
        # Check if git grep is available
        out = subprocess.check_output(["git", "grep", "-n", query], cwd=path, shell=False).decode('utf-8', errors='ignore')
        return out if out.strip() else "No matching code lines found in repository."
    except Exception:
        # Fallback manual text search
        matches = []
        for root, dirs, files in os.walk(path):
            # Ignore virtualenv, node_modules, git directories
            if any(p in root for p in ["venv", ".git", "node_modules", "__pycache__"]):
                continue
            for file in files:
                if file.endswith((".py", ".ts", ".tsx", ".js", ".json", ".html", ".css", ".md")):
                    filepath = os.path.join(root, file)
                    try:
                        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                            for idx, line in enumerate(f, 1):
                                if query in line:
                                    matches.append(f"{os.path.basename(filepath)}:{idx} -> {line.strip()}")
                                    if len(matches) >= 30:
                                        break
                    except Exception:
                        logging.getLogger(__name__).debug("Suppressed error", exc_info=True)
            if len(matches) >= 30:
                break
        return "\n".join(matches) if matches else "No matching codebase instances found."

def time_stamp() -> str:
    import time
    return str(int(time.time() * 1000))

def scaffold_project(name: str, template: str) -> str:
    """Generate a project skeleton from a template ('python', 'fastapi', or 'react')."""
    try:
        os.makedirs(name, exist_ok=True)
        t = template.lower()
        if t == "python":
            os.makedirs(os.path.join(name, "src"), exist_ok=True)
            with open(os.path.join(name, "src", "main.py"), "w") as f:
                f.write('def main():\n    print("Hello from python template!")\n\nif __name__ == "__main__":\n    main()\n')
            with open(os.path.join(name, "README.md"), "w") as f:
                f.write(f"# {name}\nMinimal Python codebase.\n")
            with open(os.path.join(name, "requirements.txt"), "w") as f:
                f.write("# dependencies\n")
            return f"Scaffolded Python project under '{name}/'."
            
        elif t == "fastapi":
            os.makedirs(os.path.join(name, "app"), exist_ok=True)
            with open(os.path.join(name, "app", "main.py"), "w") as f:
                f.write('from fastapi import FastAPI\n\napp = FastAPI()\n\n@app.get("/")\ndef read_root():\n    return {"message": "Hello World"}\n')
            with open(os.path.join(name, "requirements.txt"), "w") as f:
                f.write("fastapi\nuvicorn\n")
            return f"Scaffolded FastAPI project under '{name}/'."
            
        elif t == "react":
            os.makedirs(os.path.join(name, "src"), exist_ok=True)
            os.makedirs(os.path.join(name, "public"), exist_ok=True)
            with open(os.path.join(name, "package.json"), "w") as f:
                f.write('{\n  "name": "scaffolded-react",\n  "version": "1.0.0",\n  "scripts": {\n    "start": "react-scripts start"\n  },\n  "dependencies": {\n    "react": "^18.0.0",\n    "react-dom": "^18.0.0"\n  }\n}\n')
            with open(os.path.join(name, "src", "index.js"), "w") as f:
                f.write('import React from "react";\nimport ReactDOM from "react-dom/client";\nimport App from "./App";\nconst root = ReactDOM.createRoot(document.getElementById("root"));\nroot.render(<App />);\n')
            with open(os.path.join(name, "src", "App.js"), "w") as f:
                f.write('import React from "react";\nfunction App() {\n  return <h1>Hello from React</h1>;\n}\nexport default App;\n')
            return f"Scaffolded React project skeleton under '{name}/'."
            
        else:
            return f"Error: Unknown template '{template}'. Supported: python, fastapi, react."
    except Exception as e:
        return f"Scaffold failed: {e}"

def run_tests(path: str, framework: str = "pytest") -> str:
    """Run pytest or unittest tests in the specified directory path."""
    try:
        if framework.lower() == "pytest":
            cmd = [_get_venv_executable("pytest")]
        else:
            python_exe = _get_venv_executable("python")
            cmd = [python_exe, "-m", "unittest"]
            
        # N-2 fix: shell=False — cmd is already a list of safe executable paths.
        res = subprocess.run(cmd, cwd=path, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False)
        return f"--- TEST RESULTS ---\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    except Exception as e:
        return f"Failed to execute tests: {e}"

def install_package(package: str) -> str:
    """Install a Python package into the virtual environment using pip install."""
    try:
        pip_exe = _get_venv_executable("pip")
            
        # N-2 fix: shell=False — executable + args already in list form.
        res = subprocess.run([pip_exe, "install", package], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False)
        if res.returncode == 0:
            return f"Successfully installed package: {package}\n{res.stdout}"
        return f"Failed to install package {package}:\n{res.stderr}"
    except Exception as e:
        return f"Pip execution failed: {e}"

def lint_file(path: str) -> str:
    """Lint a Python file using ruff (or fall back to pep8 check)."""
    try:
        executable = _get_venv_executable("ruff")
        # N-2 fix: shell=False — list form, no user input in args.
        res = subprocess.run([executable, "check", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False)
        if res.returncode == 0:
            return "Linting check passed. No issues found."
        return f"Linting issues found:\n{res.stdout}\n{res.stderr}"
    except Exception as e:
        return f"Ruff linter execution failed: {e}"

def format_file(path: str) -> str:
    """Format a Python file in place using black (or ruff format)."""
    try:
        executable = _get_venv_executable("black")
        # N-2 fix: shell=False — list form.
        res = subprocess.run([executable, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, shell=False)
        if res.returncode == 0:
            return f"Successfully formatted file in-place: {path}"
        return f"Formatting failed:\n{res.stderr}"
    except Exception as e:
        return f"Black formatter execution failed: {e}"

# --- LSP Client integration ---
import asyncio
from typing import Optional
from src.core.lsp_client import LspClient

_lsp_client_instance = None
_lsp_client_lock: Optional[asyncio.Lock] = None

async def _get_lsp_client() -> LspClient:
    global _lsp_client_instance, _lsp_client_lock
    if _lsp_client_instance is not None:
        return _lsp_client_instance
    if _lsp_client_lock is None:
        _lsp_client_lock = asyncio.Lock()
    async with _lsp_client_lock:
        if _lsp_client_instance is not None:
            return _lsp_client_instance
            
        tools_dir = os.path.dirname(os.path.abspath(__file__))
        src_dir = os.path.dirname(tools_dir)
        backend_dir = os.path.dirname(src_dir)
        root_dir = os.path.dirname(backend_dir)
        
        executable = _get_venv_executable("pyright-langserver")
            
        client = LspClient(executable, root_dir)
        started = await client.start()
        if started:
            _lsp_client_instance = client
            return client
        else:
            raise RuntimeError("Failed to start LSP Server.")


async def _sync_file_to_lsp(client: LspClient, filepath: str):
    if not os.path.exists(filepath):
        return
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    await client.update_document(filepath, content)

async def lsp_get_definition(filepath: str, line: int, char: int) -> str:
    """Find definition locations for a symbol at a specific line and character (0-indexed)."""
    try:
        client = await _get_lsp_client()
        await _sync_file_to_lsp(client, filepath)
        defs = await client.get_definition(filepath, line, char)
        if not defs:
            return f"No definition found for symbol at {os.path.basename(filepath)}:{line}:{char}"
        
        result_lines = ["Definitions found:"]
        for d in defs:
            uri = d.get("uri", "")
            r = d.get("range", {})
            start = r.get("start", {})
            path = uri.replace("file:///", "").replace("/", "\\")
            if ":" in path and path.startswith("\\"):
                path = path[1:]
            result_lines.append(f"- File: {path} | Line: {start.get('line') + 1} | Char: {start.get('character') + 1}")
        return "\n".join(result_lines)
    except Exception as e:
        return f"LSP definition query failed: {str(e)}"

async def lsp_get_references(filepath: str, line: int, char: int) -> str:
    """Find all references/usages of a symbol at a specific line and character (0-indexed)."""
    try:
        client = await _get_lsp_client()
        await _sync_file_to_lsp(client, filepath)
        refs = await client.get_references(filepath, line, char)
        if not refs:
            return f"No references found for symbol at {os.path.basename(filepath)}:{line}:{char}"
        
        result_lines = ["References found:"]
        for ref in refs:
            uri = ref.get("uri", "")
            r = ref.get("range", {})
            start = r.get("start", {})
            path = uri.replace("file:///", "").replace("/", "\\")
            if ":" in path and path.startswith("\\"):
                path = path[1:]
            result_lines.append(f"- File: {path} | Line: {start.get('line') + 1} | Char: {start.get('character') + 1}")
        return "\n".join(result_lines)
    except Exception as e:
        return f"LSP references query failed: {str(e)}"

async def lsp_get_hover_info(filepath: str, line: int, char: int) -> str:
    """Get documentation/type hover information for a symbol at a specific line and character (0-indexed)."""
    try:
        client = await _get_lsp_client()
        await _sync_file_to_lsp(client, filepath)
        hover = await client.get_hover(filepath, line, char)
        if not hover:
            return f"No hover information available for symbol at {os.path.basename(filepath)}:{line}:{char}"
        return f"--- Hover details ---\n{hover}"
    except Exception as e:
        return f"LSP hover query failed: {str(e)}"

async def lsp_diagnose_file(filepath: str) -> str:
    """Retrieve syntax and type checking warnings/errors for a file."""
    try:
        client = await _get_lsp_client()
        await _sync_file_to_lsp(client, filepath)
        await asyncio.sleep(0.5)
        
        uri = client._file_uri(filepath)
        diagnostics = client.diagnostics.get(uri, [])
        if not diagnostics:
            return f"No syntax or type errors detected in: {filepath}"
            
        result_lines = [f"Diagnostics for {os.path.basename(filepath)}:"]
        for d in diagnostics:
            severity = "ERROR" if d.get("severity") == 1 else "WARNING"
            r = d.get("range", {})
            start = r.get("start", {})
            msg = d.get("message", "")
            result_lines.append(f"- [{severity}] Line {start.get('line') + 1}, Char {start.get('character') + 1}: {msg}")
        return "\n".join(result_lines)
    except Exception as e:
        return f"LSP diagnostics query failed: {str(e)}"



def workspace_quick_audit(repo_path: str = "") -> str:
    """Consolidated workspace health check: git status, uncommitted changes, recent commits, and proposed atomic commits."""
    import subprocess
    import shutil

    target_dir = os.path.abspath(repo_path) if repo_path else os.getcwd()

    if not shutil.which("git"):
        return "Git is not installed or not found in system PATH."

    try:
        # 1. Check if inside git repo
        is_git = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=target_dir, capture_output=True, text=True, timeout=5
        )
        if is_git.returncode != 0:
            return f"Directory '{target_dir}' is not a git repository."

        # 2. Branch name
        branch_res = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=target_dir, capture_output=True, text=True, timeout=5
        )
        current_branch = branch_res.stdout.strip() or "HEAD (detached)"

        # 3. Status porcelain
        status_res = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=target_dir, capture_output=True, text=True, timeout=5
        )
        status_lines = [l for l in status_res.stdout.splitlines() if l.strip()]

        # 4. Diff stat
        diff_stat_res = subprocess.run(
            ["git", "diff", "--stat"],
            cwd=target_dir, capture_output=True, text=True, timeout=5
        )
        diff_stat = diff_stat_res.stdout.strip()

        # 5. Recent commits
        log_res = subprocess.run(
            ["git", "log", "-n", "3", "--oneline"],
            cwd=target_dir, capture_output=True, text=True, timeout=5
        )
        recent_commits = log_res.stdout.strip()

        # Build clean briefing
        lines = [
            f"### 🛡️ Workspace Health Audit (`{os.path.basename(target_dir)}`)",
            f"**Branch**: `{current_branch}` | **Modified/Untracked Files**: {len(status_lines)}",
            ""
        ]

        if not status_lines:
            lines.append("✅ **Working Tree Clean**: No uncommitted changes detected.")
        else:
            lines.append("**Changed Files:**")
            staged = []
            unstaged = []
            untracked = []
            for item in status_lines:
                code = item[:2]
                fname = item[3:]
                if code[0] in ("M", "A", "D", "R"):
                    staged.append(f"  • [Staged] `{fname}`")
                elif code[1] in ("M", "D"):
                    unstaged.append(f"  • [Unstaged] `{fname}`")
                elif code == "??":
                    untracked.append(f"  • [Untracked] `{fname}`")
                else:
                    unstaged.append(f"  • [`{code}`] `{fname}`")

            if staged:
                lines.extend(staged[:10])
            if unstaged:
                lines.extend(unstaged[:10])
            if untracked:
                lines.extend(untracked[:10])

            if len(status_lines) > 30:
                lines.append(f"  *...and {len(status_lines) - 30} more files*")

        if diff_stat:
            lines.append("\n**Diff Summary:**")
            lines.append(f"```text\n{diff_stat[:400]}\n```")

        if recent_commits:
            lines.append("\n**Recent History:**")
            lines.append(f"```text\n{recent_commits}\n```")

        if status_lines:
            sample_files = [item[3:] for item in status_lines[:3]]
            joined = ", ".join(sample_files)
            lines.append(f"\n💡 **Suggested Atomic Action**: Review diffs and commit with message: `feat/fix: update {joined}`")

        return "\n".join(lines)
    except Exception as e:
        return f"Workspace audit failed: {str(e)}"
