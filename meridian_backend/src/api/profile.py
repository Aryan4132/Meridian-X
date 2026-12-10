import logging
import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import (
    add_clipboard_history,
    get_clipboard_history,
    get_mongo_db,
    get_sqlite_conn,
    get_user_profile,
    save_user_profile,
)
from src.api.deps import (
    ENV_KEY_MAP,
    is_masked_secret,
    is_sensitive_profile_key,
    mask_secret,
    update_local_env_file,
)

router = APIRouter(tags=["profile"])

class ProfileSaveRequest(BaseModel):
    tavily_key: str | None = None
    discord_token: str | None = None
    telegram_token: str | None = None
    telegram_chat_id: str | None = None
    meridian_model: str | None = None
    meridian_vision_model: str | None = None
    meridian_model_source: str | None = None
    groq_key: str | None = None
    openrouter_key: str | None = None
    mistral_key: str | None = None
    openai_key: str | None = None
    anthropic_key: str | None = None
    gemini_key: str | None = None
    deepseek_key: str | None = None
    meridian_provider: str | None = None
    ollama_host: str | None = None
    first_run_completed: bool | None = None
    meridian_auditor_model: str | None = None
    meridian_voice: str | None = None
    wakeword_threshold: float | None = None
    wakeword_model_filename: str | None = None
    wakeword_phrase: str | None = None
    stt_model_size: str | None = None
    stt_silence_timeout: float | None = None
    stt_vad_threshold: float | None = None
    stt_max_duration: float | None = None
    browser_viewport_width: int | None = None
    browser_viewport_height: int | None = None
    cpu_warn_threshold: float | None = None
    ram_warn_threshold: float | None = None
    disk_warn_threshold: float | None = None
    distraction_sites: list[str] | None = None
    smtp_server: str | None = None
    smtp_port: int | None = None
    smtp_email: str | None = None
    smtp_password: str | None = None
    imap_server: str | None = None
    mongodb_uri: str | None = None
    meridian_log_level: str | None = None
    embedding_model: str | None = None
    custom_llm_base_url: str | None = None
    custom_llm_api_key: str | None = None
    custom_llm_model: str | None = None
    context_token_limit: int | None = None

class ClipboardRequest(BaseModel):
    text: str

@router.post("/api/profile/save")
def profile_save(req: ProfileSaveRequest):
    try:
        update_data = req.model_dump(exclude_unset=True)
        for k, v in update_data.items():
            if v is None:
                continue
            sensitive = is_sensitive_profile_key(k)
            if sensitive and is_masked_secret(v):
                continue
            save_user_profile(k, v)
            env_key = ENV_KEY_MAP.get(k)
            if env_key:
                os.environ[env_key] = str(v)
                if not sensitive:
                    update_local_env_file(env_key, str(v))
        save_user_profile("first_run_completed", True)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/profile/all")
def profile_get_all():
    try:
        keys = [
            "tavily_key", "discord_token", "telegram_token", "telegram_chat_id",
            "meridian_model", "meridian_vision_model", "meridian_model_source",
            "openai_key", "anthropic_key", "gemini_key", "deepseek_key", "groq_key", "openrouter_key", "mistral_key",
            "custom_llm_base_url", "custom_llm_api_key", "custom_llm_model", "context_token_limit",
            "meridian_provider", "ollama_host", "first_run_completed",
            "meridian_auditor_model", "meridian_voice", "wakeword_threshold",
            "wakeword_model_filename", "wakeword_phrase", "stt_model_size",
            "stt_silence_timeout", "stt_vad_threshold", "stt_max_duration",
            "browser_viewport_width", "browser_viewport_height",
            "cpu_warn_threshold", "ram_warn_threshold", "disk_warn_threshold",
            "distraction_sites", "smtp_server", "smtp_port", "smtp_email",
            "smtp_password", "imap_server", "mongodb_uri", "meridian_log_level"
        ]
        profile = {}
        for k in keys:
            val = get_user_profile(k)
            if val is not None:
                if is_sensitive_profile_key(k) and isinstance(val, str) and val != "":
                    profile[k] = mask_secret(val)
                else:
                    profile[k] = val
        return profile
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/profile/get")
def profile_get(key: str):
    try:
        val = get_user_profile(key)
        if is_sensitive_profile_key(key) and isinstance(val, str) and val != "":
            return {"key": key, "value": mask_secret(val), "configured": True}
        return {"key": key, "value": val}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/profile/pomodoro/increment")
def increment_pomodoro():
    try:
        current = get_user_profile("pomodoros_completed")
        if current is None:
            current = 0
        try:
            current = int(current)
        except Exception:
            current = 0
        new_val = current + 1
        save_user_profile("pomodoros_completed", new_val)
        return {"status": "success", "pomodoros_completed": new_val}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/clipboard/add")
def clipboard_add(request: ClipboardRequest):
    try:
        add_clipboard_history(request.text)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/clipboard/history")
def clipboard_history(limit: int | None = 50):
    try:
        history = get_clipboard_history(limit or 50)
        return {"history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/clipboard/clear")
def clipboard_clear():
    try:
        db = get_mongo_db()
        if db is not None:
            try:
                db["smart_clipboard"].delete_many({})
            except Exception:
                logging.getLogger(__name__).debug("Suppressed error", exc_info=True)
        conn = get_sqlite_conn()
        conn.execute("DELETE FROM clipboard_history;")
        conn.commit()
        conn.close()
        return {"status": "cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
