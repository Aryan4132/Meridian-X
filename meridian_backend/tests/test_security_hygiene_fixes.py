"""Regression tests for security, network defaults, config dedup, and repo hygiene fixes."""

import json
import os
import sys
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(BACKEND_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def test_profile_all_and_get_redact_secrets_and_preserve_on_masked_save():
    from api import app
    from database import get_user_profile, save_user_profile

    save_user_profile("openai_key", "sk-secret-12345678")
    save_user_profile("smtp_password", "super-secret-pass")
    save_user_profile("mongodb_uri", "mongodb+srv://admin:secretpw@cluster.example.net")
    save_user_profile("meridian_model", "llama3.2")

    client = TestClient(app)
    res = client.get("/api/profile/all")
    assert res.status_code == 200
    data = res.json()

    assert data["meridian_model"] == "llama3.2"
    assert "sk-secret-12345678" not in json.dumps(data)
    assert "super-secret-pass" not in json.dumps(data)
    assert "secretpw" not in json.dumps(data)
    assert data.get("openai_key")
    assert data.get("smtp_password")

    get_res = client.get("/api/profile/get", params={"key": "openai_key"})
    assert get_res.status_code == 200
    assert "sk-secret-12345678" not in get_res.text

    save_res = client.post(
        "/api/profile/save",
        json={
            "openai_key": data["openai_key"],
            "smtp_password": data["smtp_password"],
            "mongodb_uri": data["mongodb_uri"],
            "meridian_model": "qwen2.5",
        },
    )
    assert save_res.status_code == 200
    assert get_user_profile("openai_key") == "sk-secret-12345678"
    assert get_user_profile("smtp_password") == "super-secret-pass"
    assert get_user_profile("meridian_model") == "qwen2.5"


def test_profile_save_and_sync_model_settings_never_write_secrets_to_env_file():
    from src.api.deps import ModelSettings, sync_model_settings
    from src.api.profile import ProfileSaveRequest, profile_save
    from src.core.config import ENV_FILE

    if os.path.exists(ENV_FILE):
        os.remove(ENV_FILE)

    profile_save(
        ProfileSaveRequest(
            openai_key="sk-no-env-leak-1",
            smtp_password="pw-no-env-leak",
            meridian_model="llama3.2",
        )
    )
    sync_model_settings(
        ModelSettings(
            modelSource="cloud",
            apiProvider="openai",
            selectedModel="gpt-4o-mini",
            brainModel="gpt-4o-mini",
            ocrModel="gpt-4o-mini",
            openaiKey="sk-no-env-leak-2",
        )
    )

    env_text = open(ENV_FILE, encoding="utf-8").read() if os.path.exists(ENV_FILE) else ""
    assert "sk-no-env-leak-1" not in env_text
    assert "sk-no-env-leak-2" not in env_text
    assert "pw-no-env-leak" not in env_text
    assert "OPENAI_API_KEY" not in env_text
    assert "SMTP_PASSWORD" not in env_text
    assert "MERIDIAN_MODEL=gpt-4o-mini" in env_text


def test_sensitive_profile_keys_encrypted_at_rest():
    from database import get_sqlite_conn, save_user_profile

    save_user_profile("openai_key", "sk-encrypted-check-999")
    save_user_profile("mongodb_uri", "mongodb+srv://user:pw@host/db")

    conn = get_sqlite_conn()
    try:
        rows = {
            k: conn.execute("SELECT value FROM user_profile WHERE key = ?", (k,)).fetchone()[0]
            for k in ("openai_key", "mongodb_uri")
        }
    finally:
        conn.close()

    assert "sk-encrypted-check-999" not in rows["openai_key"]
    assert "__enc__" in rows["openai_key"]
    assert "pw@host" not in rows["mongodb_uri"]
    assert "__enc__" in rows["mongodb_uri"]


def test_env_key_map_deduplicated():
    from src.api import deps, profile

    assert profile.ENV_KEY_MAP is deps.ENV_KEY_MAP


def test_loopback_defaults_and_bridge_cors():
    main_text = open(os.path.join(REPO_ROOT, "main.py"), encoding="utf-8").read()
    assert "0.0.0.0" not in main_text

    from fastapi.middleware.cors import CORSMiddleware

    import mobile_bridge_service

    bridge_text = open(os.path.join(BACKEND_DIR, "mobile_bridge_service.py"), encoding="utf-8").read()
    assert 'host="0.0.0.0"' not in bridge_text

    cors_mw = [m for m in mobile_bridge_service.app.user_middleware if m.cls is CORSMiddleware]
    assert cors_mw
    assert "*" not in cors_mw[0].kwargs.get("allow_origins", [])


def test_build_mobile_no_hardcoded_keystore_password():
    text = open(os.path.join(REPO_ROOT, "build_mobile.py"), encoding="utf-8").read()
    assert "meridian123" not in text


def test_ensure_port_available_does_not_kill_unrelated_process(monkeypatch):
    from src.api.deps import ensure_port_available

    monkeypatch.delenv("MERIDIAN_AUTO_KILL_PORT", raising=False)
    mock_sock = MagicMock()
    mock_sock.__enter__.return_value = mock_sock
    mock_sock.connect_ex.return_value = 0

    with (
        patch("socket.socket", return_value=mock_sock),
        patch("src.api.deps._get_port_listeners", return_value=[(99999, "postgres.exe", "postgres -D data")]),
        patch("subprocess.run") as mock_run,
    ):
        ok = ensure_port_available(4132)
        assert ok is False
        mock_run.assert_not_called()


def test_repo_hygiene_paths_and_changelog():
    for rel in (
        "meridian_email_identity.md",
        "setup_db.py",
        os.path.join("generated_repos", "attention_is_all_you_need__transformer_"),
        os.path.join("docs", "notes", "context.md"),
        os.path.join("docs", "MARKETING_PLAYBOOK.md"),
    ):
        assert not os.path.exists(os.path.join(REPO_ROOT, rel)), f"Scratch artifact still exists: {rel}"

    for rel in (
        os.path.join("meridian_backend", "api.spec"),
        "PROJECT_CONTEXT.md",
        os.path.join("meridian_extension", "README.md"),
    ):
        txt = open(os.path.join(REPO_ROOT, rel), encoding="utf-8").read()
        assert "Users\\aryan" not in txt and "Users/aryan" not in txt, f"Hardcoded user path in {rel}"

    changelog = open(os.path.join(REPO_ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    assert "## [1.0.0]" not in changelog.split("## [0.1.8]")[1]


def test_host_normalization_and_loopback_helpers():
    from src.core.config import is_local_loopback_host, normalize_ollama_host

    assert normalize_ollama_host(None) == "http://127.0.0.1:11434"
    assert normalize_ollama_host("0.0.0.0") == "http://127.0.0.1:11434"
    assert normalize_ollama_host("0.0.0.0:11435") == "http://127.0.0.1:11435"
    assert normalize_ollama_host("localhost:11434") == "http://localhost:11434"

    assert is_local_loopback_host("http://127.0.0.1:11434") is True
    assert is_local_loopback_host("https://api.openai.com") is False


def test_p2p_loopback_default_and_workspace_orchestrator_no_shell():
    from src.core.p2p import P2PSyncNode

    node = P2PSyncNode()
    assert node.host == "127.0.0.1"

    orch_text = open(
        os.path.join(BACKEND_DIR, "src", "core", "workspace_orchestrator.py"),
        encoding="utf-8",
    ).read()
    assert "shell=True" not in orch_text


def test_pruned_lifestyle_tools_removed():
    from src.tools.registry import TOOL_REGISTRY

    for mod in (
        "car_logbook.py",
        "family_board.py",
        "expense_pool.py",
        "parental_controls.py",
        "habit_tracker.py",
        "photo_organizer.py",
        "day_planner.py",
    ):
        assert not os.path.exists(os.path.join(BACKEND_DIR, "src", "tools", mod))
    for tool_name in (
        "log_vehicle_service",
        "family_post_announcement",
        "add_pool_expense",
        "set_kids_screen_budget",
        "habit_log",
        "organize_index_photo",
        "plan_executive_day",
    ):
        assert tool_name not in TOOL_REGISTRY


def test_runtime_bug_fixes():
    import inspect
    import logging

    from src.core.audit_logger import log_sensitive_action
    from src.core.logging_config import JSONFormatter
    from src.core.ollama_manager import stream_pull_model
    from src.tools.recording import get_mongo_db

    rec = logging.LogRecord("test", logging.INFO, __file__, 1, "hello", (), None)
    parsed = json.loads(JSONFormatter().format(rec))
    assert parsed["message"] == "hello"

    src_pull = inspect.getsource(stream_pull_model)
    assert "pull_url =" in src_pull and "payload =" in src_pull

    assert callable(get_mongo_db)

    sig = inspect.signature(log_sensitive_action)
    assert sig.parameters["_hmac_state"].default is None


def test_ci_gate_and_restart_batch_safety():
    verify_yml = open(os.path.join(REPO_ROOT, ".github", "workflows", "verify.yml"), encoding="utf-8").read()
    assert "ruff check src --select F821,F601,B023,B006" in verify_yml

    restart_bat = open(os.path.join(REPO_ROOT, "restart_backend.bat"), encoding="utf-8").read()
    assert "8765" not in restart_bat
    assert "Get-NetTCPConnection" not in restart_bat


def test_mcts_scoring_requires_opt_in(monkeypatch):
    import inspect

    from src.core import loop_dispatcher

    monkeypatch.delenv("MERIDIAN_MCTS_SCORING", raising=False)
    src = inspect.getsource(loop_dispatcher.process_tool_turn)
    assert "MERIDIAN_MCTS_SCORING" in src
