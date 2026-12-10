import os

# Base directory for writable user data
MERIDIAN_DATA_DIR = os.environ.get("MERIDIAN_DATA_DIR")

if not MERIDIAN_DATA_DIR:
    # Development mode: fallback to local project root
    # config.py is in meridian_backend/src/core/config.py
    # backend_dir will be meridian_backend
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    MERIDIAN_DATA_DIR = os.path.dirname(backend_dir)

# Ensure the base directory exists
os.makedirs(MERIDIAN_DATA_DIR, exist_ok=True)

# Centralized writable paths
DB_DIR = os.path.join(MERIDIAN_DATA_DIR, "meridian_memory")
VAULT_FILE = os.path.join(MERIDIAN_DATA_DIR, "vault.enc")
FINETUNE_FILE = os.path.join(MERIDIAN_DATA_DIR, "finetune_data.jsonl")
ENV_FILE = os.path.join(MERIDIAN_DATA_DIR, ".env")

os.makedirs(DB_DIR, exist_ok=True)


LOCAL_LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")


def normalize_ollama_host(host: str | None) -> str:
    """Normalize an Ollama host URL so 0.0.0.0 maps to 127.0.0.1 and scheme is present."""
    cleaned = (host or "").strip()
    if not cleaned:
        return "http://127.0.0.1:11434"
    if cleaned == "0.0.0.0":
        return "http://127.0.0.1:11434"
    if cleaned.startswith("0.0.0.0:"):
        return f"http://127.0.0.1:{cleaned.split(':', 1)[1]}"
    if "0.0.0.0" in cleaned:
        cleaned = cleaned.replace("0.0.0.0", "127.0.0.1")
    if not cleaned.startswith("http://") and not cleaned.startswith("https://"):
        return f"http://{cleaned}"
    return cleaned


def is_local_loopback_host(host: str | None) -> bool:
    """Return True if a host URL points to a local loopback interface."""
    host_lower = (host or "").lower()
    return any(lh in host_lower for lh in LOCAL_LOOPBACK_HOSTS)
