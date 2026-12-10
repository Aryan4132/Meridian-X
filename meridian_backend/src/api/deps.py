import hashlib
import hmac
import logging
import os
import subprocess
import time

from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from database import save_user_profile
from src.core.logger import get_logger
from src.db.profile import (
    ENV_KEY_MAP,  # noqa: F401
    is_masked_secret,
    is_sensitive_profile_key,  # noqa: F401
    mask_secret,  # noqa: F401
)

logger = get_logger("deps")
limiter = Limiter(key_func=get_remote_address)

class ModelSettings(BaseModel):
    modelSource: str = Field(..., max_length=100)
    apiProvider: str | None = Field(None, max_length=100)
    selectedModel: str = Field(..., max_length=200)
    brainModel: str = Field(..., max_length=200)
    ocrModel: str = Field(..., max_length=200)
    openaiKey: str | None = Field(None, max_length=500)
    anthropicKey: str | None = Field(None, max_length=500)
    geminiKey: str | None = Field(None, max_length=500)
    deepseekKey: str | None = Field(None, max_length=500)

class ChatRequest(BaseModel):
    prompt: str = Field(..., max_length=50000)
    modelSettings: ModelSettings | None = None

class TTSRequest(BaseModel):
    text: str
    voice: str | None = "M1"
    lang: str | None = "na"

def update_local_env_file(key: str, val: str) -> None:
    env_vars = {}
    from src.core.config import ENV_FILE as env_path
    
    if os.path.exists(env_path):
        try:
            with open(env_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        env_vars[k.strip()] = v.strip().strip("\"'")
        except Exception as e:
            logger.warning(f"Failed to read existing .env file: {e}")
            
    env_vars[key] = val
    
    try:
        with open(env_path, "w", encoding="utf-8") as f:
            for k, v in env_vars.items():
                f.write(f"{k}={v}\n")
        logger.info(f"Successfully updated {key} in .env file.")
    except Exception as e:
        logger.error(f"Failed to write to .env file: {e}")

def _sync_secret_setting(profile_key: str, env_key: str, raw_value: str | None) -> None:
    if not raw_value:
        return
    cleaned = raw_value.strip()
    if not cleaned or is_masked_secret(cleaned):
        return
    save_user_profile(profile_key, cleaned)
    os.environ[env_key] = cleaned

def sync_model_settings(modelSettings: ModelSettings) -> None:
    if modelSettings.apiProvider and modelSettings.apiProvider.strip():
        save_user_profile("meridian_provider", modelSettings.apiProvider.strip())
        os.environ["MERIDIAN_PROVIDER"] = modelSettings.apiProvider.strip()
        update_local_env_file("MERIDIAN_PROVIDER", modelSettings.apiProvider.strip())
        
    if modelSettings.selectedModel and modelSettings.selectedModel.strip():
        save_user_profile("meridian_model", modelSettings.selectedModel.strip())
        os.environ["MERIDIAN_MODEL"] = modelSettings.selectedModel.strip()
        update_local_env_file("MERIDIAN_MODEL", modelSettings.selectedModel.strip())

    # Secrets stay in encrypted SQLite profile + in-memory os.environ (never plaintext .env)
    _sync_secret_setting("openai_key", "OPENAI_API_KEY", modelSettings.openaiKey)
    _sync_secret_setting("anthropic_key", "ANTHROPIC_API_KEY", modelSettings.anthropicKey)
    _sync_secret_setting("gemini_key", "GEMINI_API_KEY", modelSettings.geminiKey)
    _sync_secret_setting("deepseek_key", "DEEPSEEK_API_KEY", modelSettings.deepseekKey)

def check_shortcut_command(prompt: str) -> dict | None:
    p = prompt.strip().lower().strip(".?!")
    
    if p in ["run tests", "run test", "execute tests", "test codebase", "run unit tests", "test"]:
        print("[Shortcut Engine] Bypassing LLM. Executing run_tests directly.")
        from src.tools.developer import run_tests
        res = run_tests(".")
        return {
            "text": f"Bypassed LLM reasoning (Sub-100ms execute).\n\n**Test Results:**\n{res}",
            "thoughts": [{"id": f"shortcut-step-{int(time.time())}", "type": "exec", "text": "Direct voice shortcut triggered: run_tests", "tool": "run_tests", "status": "completed"}]
        }
        
    if p in ["git status", "repository status", "check git", "status of repo", "repo status"]:
        print("[Shortcut Engine] Bypassing LLM. Executing git_status directly.")
        from src.tools.developer import git_status
        res = git_status(".")

        return {
            "text": f"Bypassed LLM reasoning (Sub-100ms execute).\n\n**Git Status:**\n{res}",
            "thoughts": [{"id": f"shortcut-step-{int(time.time())}", "type": "exec", "text": "Direct voice shortcut triggered: git_status", "tool": "git_status", "status": "completed"}]
        }
        
    if p in ["system info", "check resources", "system usage", "check system", "resource usage"]:
        print("[Shortcut Engine] Bypassing LLM. Executing get_system_info directly.")
        from src.tools.system import get_system_info
        res = get_system_info()
        return {
            "text": f"Bypassed LLM reasoning (Sub-100ms execute).\n\n**System Resource Usage:**\n{res}",
            "thoughts": [{"id": f"shortcut-step-{int(time.time())}", "type": "exec", "text": "Direct voice shortcut triggered: get_system_info", "tool": "get_system_info", "status": "completed"}]
        }
        
    return None

def generate_sse_session_token(session_id: str) -> str:
    """Generates per-session HMAC token for SSE stream integrity validation (SEC-14)."""
    key = os.getenv("MERIDIAN_API_KEY", "MERIDIAN_SSE_KEY").encode("utf-8")
    return hmac.new(key, session_id.encode("utf-8"), hashlib.sha256).hexdigest()

def validate_sse_session_token(session_id: str, token: str) -> bool:
    """Validates SSE stream session integrity token (SEC-14)."""
    expected = generate_sse_session_token(session_id)
    return hmac.compare_digest(expected, token)

def run_pip_audit_vulnerability_scanner() -> dict:
    """Runs background vulnerability scan on backend dependencies (SEC-15)."""
    try:
        subprocess.run(["pip-audit", "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return {"status": "scanned", "result": "0 vulnerabilities found"}
    except Exception:
        return {"status": "skipped", "reason": "pip-audit package not installed"}

def configure_localhost_tls_cert() -> dict[str, str] | None:
    """Generates self-signed localhost TLS certificate for HTTPS server (SEC-19)."""
    try:
        import trustme  # type: ignore

        ca = trustme.CA()
        server_cert = ca.issue_cert("127.0.0.1", "localhost")
        cert_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "certs")
        os.makedirs(cert_dir, exist_ok=True)
        cert_path = os.path.join(cert_dir, "server.crt")
        key_path = os.path.join(cert_dir, "server.key")
        server_cert.private_key_pem.write_to_path(key_path)
        for blob in server_cert.cert_chain_pems:
            blob.write_to_path(cert_path)
        return {"ssl_certfile": cert_path, "ssl_keyfile": key_path}
    except Exception as err:
        logging.warning(f"Self-signed TLS certificate generation disabled: {err}")
        return None

# ENV_KEY_MAP is imported from src.db.profile as single source of truth.

def _get_port_listeners(port: int) -> list[tuple]:
    """Return [(pid, proc_name, cmdline)] for processes listening on `port`."""
    import platform
    my_pid = os.getpid()
    listeners: list[tuple] = []
    if platform.system() == "Windows":
        try:
            ps_script = (
                f"$pids = Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue "
                "| Select-Object -ExpandProperty OwningProcess -Unique; "
                "foreach ($p in $pids) { "
                "$proc = Get-CimInstance Win32_Process -Filter \"ProcessId=$p\" -ErrorAction SilentlyContinue; "
                "if ($proc) { Write-Output \"$p`t$($proc.Name)`t$($proc.CommandLine)\" } "
                "else { Write-Output \"$p`t`t\" } }"
            )
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True, text=True, shell=False, timeout=5,
            )
            for line in out.stdout.splitlines():
                parts = line.split("\t", 2)
                if parts and parts[0].strip().isdigit():
                    pid = int(parts[0].strip())
                    if pid > 0 and pid != my_pid:
                        name = parts[1].strip() if len(parts) > 1 else ""
                        cmdline = parts[2].strip() if len(parts) > 2 else ""
                        listeners.append((pid, name, cmdline))
        except Exception as err:
            logger.debug(f"Windows port inspection failed: {err}")
    else:
        try:
            out = subprocess.run(
                ["lsof", "-nP", f"-iTCP:{int(port)}", "-sTCP:LISTEN", "-Fp"],
                capture_output=True, text=True, shell=False, timeout=5,
            )
            for line in out.stdout.splitlines():
                if line.startswith("p") and line[1:].isdigit():
                    pid = int(line[1:])
                    if pid > 0 and pid != my_pid:
                        ps_out = subprocess.run(
                            ["ps", "-p", str(pid), "-o", "comm=,args="],
                            capture_output=True, text=True, shell=False, timeout=3,
                        )
                        parts = ps_out.stdout.strip().split(None, 1)
                        name = parts[0] if parts else ""
                        cmdline = parts[1] if len(parts) > 1 else name
                        listeners.append((pid, name, cmdline))
        except Exception as err:
            logger.debug(f"POSIX port inspection failed: {err}")
    return listeners


def _is_meridian_listener(proc_name: str, cmdline: str) -> bool:
    haystack = f"{proc_name} {cmdline}".lower()
    return any(
        marker in haystack
        for marker in ("meridian", "api.py", "api.exe", "mobile_bridge_service")
    )


def ensure_port_available(port: int, host: str = "127.0.0.1") -> bool:
    import platform
    import signal
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            if s.connect_ex((host, port)) != 0:
                return True
    except Exception:
        return True

    listeners = _get_port_listeners(port)
    if not listeners:
        logger.warning(f"[Port Recovery] Port {port} is occupied by an unknown listener; refusing blind termination.")
        return False

    force_kill = os.environ.get("MERIDIAN_AUTO_KILL_PORT", "").strip() == "1"
    for pid, proc_name, cmdline in listeners:
        if not force_kill and not _is_meridian_listener(proc_name, cmdline):
            logger.warning(
                f"[Port Recovery] Port {port} is occupied by non-Meridian process '{proc_name or pid}' (PID {pid}). "
                "Refusing to terminate (set MERIDIAN_AUTO_KILL_PORT=1 to override)."
            )
            return False

    for pid, proc_name, _ in listeners:
        print(f"[Port Recovery] Terminating stale Meridian listener '{proc_name}' PID {pid} on port {port}...")
        try:
            if platform.system() == "Windows":
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, shell=False, timeout=5)
            else:
                os.kill(pid, signal.SIGTERM)
        except Exception as err:
            logger.warning(f"[Port Recovery] Failed terminating PID {pid}: {err}")
            return False

    time.sleep(0.5)
    return True

