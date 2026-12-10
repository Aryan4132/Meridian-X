"""
loop_stream.py — SSE Event Stream & Token Budget Sub-module
Formats Server-Sent Events (SSE), handles mid-stream cancellation signals,
and tracks token budget heuristics for context window management.
"""
import asyncio
import inspect
import json
import logging
import time
from collections.abc import AsyncGenerator
from typing import Any

# Global mid-stream cancellation flags: {session_id: (timestamp, cancel_requested_bool)}
_cancel_signals: dict[str, tuple[float, bool]] = {}
_SIGNAL_TTL_SECONDS: float = 3600.0


def _prune_expired_signals(now: float | None = None) -> None:
    """Removes stale cancellation entries older than TTL to avoid memory leaks."""
    current_time = now if now is not None else time.time()
    expired = [
        sid for sid, (ts, _) in _cancel_signals.items()
        if (current_time - ts) > _SIGNAL_TTL_SECONDS
    ]
    for sid in expired:
        _cancel_signals.pop(sid, None)


def request_stream_cancellation(session_id: str) -> None:
    """Sets mid-stream cancel flag for the active session."""
    _prune_expired_signals()
    _cancel_signals[session_id] = (time.time(), True)


def is_cancellation_requested(session_id: str) -> bool:
    """Checks if user requested stream cancellation."""
    _prune_expired_signals()
    entry = _cancel_signals.get(session_id)
    return entry[1] if entry is not None else False


def clear_cancellation_signal(session_id: str) -> None:
    """Clears cancel flag on session startup or completion."""
    _cancel_signals.pop(session_id, None)
    _prune_expired_signals()

def reset_cancel_flag(session_id: str = "default") -> None:
    """Clears cancel flag on session startup or completion."""
    clear_cancellation_signal(session_id)


TOOL_SIGNATURES: dict[str, str] = {
    "browser_use_task": 'browser_use_task(task="<goal_or_instruction>", start_url="<optional_url>", visible=True)',
    "browser_open": 'browser_open(url="<url>", visible=True)',
    "browser_navigate": 'browser_navigate(url="<url>")',
    "browser_click_element": 'browser_click_element(index_or_selector="<1 or selector>")',
    "browser_type_element": 'browser_type_element(index_or_selector="<1 or selector>", text="<text>", press_enter=True)',
    "browser_press_key": 'browser_press_key(key="<Enter|Escape|Tab|ArrowDown>")',
    "browser_scroll": 'browser_scroll(direction="down", amount=500)',
    "browser_wait": 'browser_wait(seconds=2)',
    "browser_get_text": 'browser_get_text()',
    "browser_screenshot": 'browser_screenshot()',
    "browser_close": 'browser_close()',
    "read_file": 'read_file(path="<path>")',
    "write_file": 'write_file(path="<path>", content="<content>")',
    "list_directory": 'list_directory(path="<path>")',
    "universal_search": 'universal_search(query="<query>", domain_filter="all|code|docs|memory|files")',
    "search_web": 'search_web(query="<query>")',
    "shell": 'shell(command="<command>")',
    "terminal": 'terminal(command="<command>")',
    "run_command": 'run_command(command="<command>")',
    "nl_run": 'nl_run(command="<command_or_instruction>")',
    "explain_active_screen": 'explain_active_screen(focus_area="<optional_focus_topic_or_error>")',
    "chrome_get_active_tab": 'chrome_get_active_tab()',
    "chrome_read_page": 'chrome_read_page(max_length=6000)',
    "chrome_click_element": 'chrome_click_element(selector="<css_selector_or_text>", text="<optional_button_text>")',
    "chrome_fill_input": 'chrome_fill_input(selector="<input_selector>", value="<text>", submit=False)',
    "chrome_scroll": 'chrome_scroll(direction="down", amount=500)',
    "chrome_open_tab": 'chrome_open_tab(url="https://...")',
    "chrome_edit_element": 'chrome_edit_element(selector="<selector>", text="<new_text>", html="<new_html>")',
    "chrome_navigate": 'chrome_navigate(url="https://...")',
    "chrome_get_interactive_elements": 'chrome_get_interactive_elements()',
    "chrome_compose_gmail": 'chrome_compose_gmail(to="<email>", subject="<subject>", body="<body>")',
    "workspace_quick_audit": 'workspace_quick_audit(repo_path="<optional_path>")',
    "smart_clipboard_action": 'smart_clipboard_action(mode="auto")',
}

CORE_TOOLS_LIST = [
    # Filesystem (5)
    "read_file", "write_file", "list_directory", "search_files", "delete_file",
    # Shell (3)
    "shell", "nl_run", "run_python",
    # Developer (7)
    "git_status", "git_diff", "git_commit", "search_codebase", "run_tests", "review_file", "workspace_quick_audit",
    # Browser (3)
    "browser_use_task", "browser_open", "browser_close",
    # Desktop & Vision (3)
    "screenshot", "ocr_screen", "explain_active_screen",
    # System & Clipboard (3)
    "get_system_info", "clipboard_get", "smart_clipboard_action",
    # Memory, Comms & Vault (4)
    "universal_search", "kg_query", "send_notification", "vault_get",
]

DEFAULT_TOOL_STOP_SEQUENCES = ["</call>", "</observation>", "</tool_call>"]

MODE_SPECIALIZED_TOOLS = {
    "ENGINEER": ["git_create_snapshot", "git_rollback", "lsp_get_definition", "lsp_get_references", "lsp_get_hover_info", "lsp_diagnose_file", "format_file", "scaffold_project"],
    "REVIEWER": ["review_diff", "review_directory", "export_review", "run_security_audit"],
    "OPERATOR": ["gui_click", "gui_type", "browser_click_element", "browser_type_element", "browser_press_key", "browser_scroll", "browser_wait", "browser_screenshot", "chrome_click_element", "chrome_fill_input", "chrome_scroll", "chrome_open_tab", "chrome_edit_element", "chrome_get_interactive_elements"],
    "ANALYST": ["db_query", "db_schema", "watch_log", "tail_log", "get_network_connections", "get_wifi_networks", "get_disk_info"],
    "RESEARCHER": ["search_web", "search_news", "fetch_page", "scrape_table", "autonomous_research"],
}

KEYWORD_SKILLS_MAP = {
    ("bill", "invoice", "due"): ["register_recurring_bill", "get_bill_due_radar"],
    ("expiry", "passport", "visa"): ["add_expiry_document", "check_document_expiries", "list_expiry_documents"],
    ("flight", "trip", "travel", "leave"): ["create_trip", "calculate_leave_by_time", "get_upcoming_trips"],
    ("stock", "portfolio", "networth", "crypto", "price"): ["analyze_stock_sentiment", "get_market_watchlist", "get_networth_summary", "add_watched_product"],
    ("grocery", "chore", "download", "bookmark", "reading"): ["add_grocery_item", "add_household_chore", "get_household_summary", "scan_downloads_folder", "organize_downloads", "add_bookmark", "add_to_learning_queue"],
    ("health", "step", "sleep", "heart", "hydration"): ["sync_wearable_health_data", "get_health_metrics_summary", "track_hydration", "trigger_ergonomic_break", "calculate_daily_wellness_score"],
    ("weather", "location", "geo"): ["resolve_location", "get_localized_weather", "bias_query_spatially"],
    ("phishing", "password", "totp", "wifi", "dns", "usb", "sandbox", "audit"): ["check_url_reputation", "generate_totp_code", "audit_password_strength", "assess_wifi_security", "audit_dns_health", "audit_usb_peripherals", "detonate_attachment_sample"],
    ("chrome", "gmail", "tab", "extension"): ["chrome_get_active_tab", "chrome_read_page", "chrome_navigate", "chrome_compose_gmail", "chrome_open_tab", "chrome_click_element", "chrome_fill_input", "chrome_scroll", "chrome_edit_element", "chrome_get_interactive_elements"],
    ("email", "mail", "whatsapp", "message"): ["send_email", "read_emails", "send_whatsapp_message"],
    ("word", "pdf", "excel", "powerpoint", "document"): ["read_document_text", "create_word_document", "create_pdf_document", "create_excel_document"],
    ("git", "commit", "lint", "schedule", "timer"): ["git_commit", "lint_file", "schedule_task", "schedule_once", "list_scheduled"],
}


def build_openai_tool_schemas(tool_names: list[str] | None = None) -> list[dict[str, Any]]:
    """Convert registered tools into OpenAI/Gemini/DeepSeek compatible function-calling schemas."""
    from src.tools.registry import TOOL_REGISTRY

    names = tool_names if tool_names is not None else CORE_TOOLS_LIST
    schemas: list[dict[str, Any]] = []
    type_map = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}

    for name in names:
        info = TOOL_REGISTRY.get(name)
        if not info:
            continue
        func = info.get("func")
        raw_doc = (getattr(func, "__doc__", "") or "").strip() if func else ""
        desc = info.get("description") or (raw_doc.splitlines()[0] if raw_doc else name)
        properties: dict[str, Any] = {}
        required: list[str] = []
        if func and callable(func):
            try:
                sig = inspect.signature(func)
                for p in sig.parameters.values():
                    if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY):
                        json_t = type_map.get(p.annotation, "string")
                        properties[p.name] = {"type": json_t}
                        if p.default is inspect.Parameter.empty:
                            required.append(p.name)
            except Exception:
                logging.getLogger(__name__).debug("Suppressed signature error", exc_info=True)
        schemas.append({
            "type": "function",
            "function": {
                "name": name,
                "description": desc,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        })
    return schemas

def get_dynamic_tool_signature(name: str, func: Any) -> str:
    """Extract readable callable signature dynamically using inspect."""
    if not func or not callable(func):
        return name
    try:
        sig = inspect.signature(func)
        params = []
        for p in sig.parameters.values():
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY):
                if p.default == inspect.Parameter.empty:
                    params.append(f'{p.name}="<{p.name}>"')
                else:
                    params.append(f'{p.name}={repr(p.default)}')
        return f"{name}({', '.join(params)})"
    except Exception:
        return name


def generate_tools_doc(mode: str | None = None, prompt: str | None = None, brain_model: str | None = None) -> str:
    """Returns formatted string documentation presenting tools (compact 5-8 tools for SLMs/small models, full suite for cloud/large models)."""
    from src.core.mode import is_small_model
    from src.tools.registry import TOOL_REGISTRY

    # SLM / Small Model Mode: Prune tools drastically to prevent context overflow and model confusion
    if brain_model and is_small_model(brain_model):
        selected_tools = set()
        if prompt:
            p_lower = prompt.lower()
            for kws, tools in KEYWORD_SKILLS_MAP.items():
                if any(kw in p_lower for kw in kws):
                    for t in tools[:3]:
                        selected_tools.add(t)
            try:
                from src.core.tool_indexer import find_relevant_tools
                for t in find_relevant_tools(prompt, top_k=4):
                    selected_tools.add(t)
            except Exception:
                logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

        # Ensure general primary tools are present if list is small
        essential_tools = ["shell", "read_file", "write_file", "search_web", "list_directory"]
        for et in essential_tools:
            if len(selected_tools) >= 8:
                break
            selected_tools.add(et)
    else:
        selected_tools = set(CORE_TOOLS_LIST)

        # 1. Mode-based skill injection
        if mode and mode.upper() in MODE_SPECIALIZED_TOOLS:
            for t in MODE_SPECIALIZED_TOOLS[mode.upper()]:
                selected_tools.add(t)

        # 2. Keyword-based lazy skill injection
        if prompt:
            p_lower = prompt.lower()
            for kws, tools in KEYWORD_SKILLS_MAP.items():
                if any(kw in p_lower for kw in kws):
                    for t in tools:
                        selected_tools.add(t)

        # 3. Data-driven skill packs (plugins/skills/*/SKILL.md + tools.yaml).
        try:
            from src.core.skills_loader import load_skill_packs, match_skills_for_prompt
            for t in match_skills_for_prompt(prompt or "", load_skill_packs()):
                selected_tools.add(t)
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

        # 4. Semantic inverted index tool retrieval
        if prompt:
            try:
                from src.core.tool_indexer import find_relevant_tools
                for t in find_relevant_tools(prompt, top_k=6):
                    selected_tools.add(t)
            except Exception:
                logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    lines = []
    for name in selected_tools:
        info = TOOL_REGISTRY.get(name)
        if not info:
            continue
        desc = info.get("description", "")
        sig = TOOL_SIGNATURES.get(name)
        if not sig:
            sig = get_dynamic_tool_signature(name, info.get("func"))
        if desc:
            lines.append(f"- {sig}: Tier {info['tier']} — {desc}")
        else:
            lines.append(f"- {sig}: Tier {info['tier']}")
    return "\n".join(lines)

def format_sse_event(event_type: str, data: Any) -> str:
    """Formats payload as standard Server-Sent Event string."""
    payload = json.dumps({"event": event_type, "data": data}, ensure_ascii=False)
    return f"data: {payload}\n\n"



def format_thought_event(thought_text: str, session_id: str = "default", step_index: int = 0, tool_name: str = "") -> str:
    """BK-08: Formats SSE event for thought introspection and persists to database."""
    try:
        from database import add_thought_log
        add_thought_log(thought_text, session_id=session_id, step_index=step_index, tool_name=tool_name)
    except Exception as e:
        print("[Loop Stream] Failed to persist thought log:", e)
    return format_sse_event("thought", {"text": thought_text, "session_id": session_id, "step": step_index, "tool": tool_name})




import re

_CJK_RE = re.compile(r'[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]')
_CODE_RE = re.compile(r'```[\s\S]*?```|def |class |import |from .+ import|function |const |let |var ')

def estimate_token_count(text: str) -> int:
    """
    Content-aware token estimation.
    - Code-heavy text: ~3.0 chars/token
    - CJK-dominant text: ~1.2 chars/token
    - Default prose: ~4.0 chars/token
    """
    if not text:
        return 0
    length = len(text)
    cjk_count = len(_CJK_RE.findall(text))
    if cjk_count > length * 0.10:
        return max(1, int(length / 1.2))
    if _CODE_RE.search(text):
        return max(1, int(length / 3.0))
    return max(1, int(length / 4.0))




def trim_history_to_token_budget(messages: list, max_tokens: int = 8000) -> list:
    """
    Trims conversation message history from the top (preserving system prompt)
    if estimated total tokens exceeds max_tokens budget.
    """
    if not messages:
        return messages

    system_msg = messages[0] if messages[0].get("role") == "system" else None
    working = messages[1:] if system_msg else list(messages)

    current_tokens = sum(estimate_token_count(m.get("content", "")) for m in messages)
    while current_tokens > max_tokens and len(working) > 2:
        # Drop oldest user/assistant pair
        working.pop(0)
        current_tokens = (estimate_token_count(system_msg.get("content", "")) if system_msg else 0) + sum(estimate_token_count(m.get("content", "")) for m in working)

    return ([system_msg] + working) if system_msg else working


def create_model_response_stream(
    client: Any,
    active_model: str,
    history: list[dict[str, Any]],
    model_source: str,
    api_provider: str,
    brain_model: str = "",
    ollama_host: str = "",
) -> Any:
    """Configures and starts the streaming response for local or cloud LLM providers."""
    # OPS-04: Local-Only Air-Gap Mode Check
    try:
        from src.core.mode import get_local_only_mode
        if get_local_only_mode():
            if (api_provider or "").lower() != "ollama" or model_source in ("cloud", "api"):
                raise PermissionError("Error: Local-Only Air-Gap Mode is active. Outbound cloud API requests are hard-blocked.")

            model_lower = (active_model or brain_model or "").lower()
            if ":cloud" in model_lower or "cloud" in model_lower:
                raise PermissionError(f"Error: Local-Only Air-Gap Mode is active. Cloud Ollama model '{active_model}' is hard-blocked.")

            from src.core.config import is_local_loopback_host
            if not is_local_loopback_host(ollama_host):
                raise PermissionError(f"Error: Local-Only Air-Gap Mode is active. Remote Ollama host '{ollama_host}' is hard-blocked.")
    except PermissionError:
        raise
    except Exception:
        logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    if model_source == "local" or (api_provider or "").lower() == "ollama":
        from src.core.mode import is_small_model
        is_slm = is_small_model(active_model or brain_model)

        # SLM Tuning: Dynamic context sizing and low temperature to ensure strict tool syntax
        ctx_tokens = 4096 if is_slm else 8192
        try:
            from database import get_user_profile
            user_ctx = get_user_profile("context_token_limit")
            if user_ctx and str(user_ctx).isdigit():
                ctx_tokens = int(user_ctx)
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

        options = {
            "temperature": 0.2 if is_slm else 0.5,
            "repeat_penalty": 1.15,
            "top_p": 0.9,
            "num_ctx": ctx_tokens,
            "num_predict": 2048,
            "stop": DEFAULT_TOOL_STOP_SEQUENCES,
        }

        # Keep model warm in VRAM/RAM for 30m to eliminate multi-second cold starts between turns
        chat_kwargs: dict[str, Any] = {
            "model": active_model,
            "messages": history,
            "stream": True,
            "options": options,
            "keep_alive": "30m"
        }
        try:
            return client.chat(**chat_kwargs)
        except TypeError:
            chat_kwargs.pop("keep_alive", None)
            return client.chat(**chat_kwargs)


    from src.core.llm_clients import get_cached_anthropic_client, get_cached_openai_client
    from src.core.llm_provider import get_api_key

    if api_provider == "gemini":
        gemini_key = get_api_key("gemini")
        if not gemini_key:
            raise ValueError("GEMINI_API_KEY is not configured in environment or database profile.")
        openai_client = get_cached_openai_client(
            api_key=gemini_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
        )
        return openai_client.chat.completions.create(
            model=active_model,
            messages=history,
            stream=True,
            stop=DEFAULT_TOOL_STOP_SEQUENCES,
        )
    elif api_provider == "openai":
        openai_key = get_api_key("openai")
        if not openai_key:
            raise ValueError("OPENAI_API_KEY is not configured in environment or database profile.")
        openai_client = get_cached_openai_client(api_key=openai_key)
        return openai_client.chat.completions.create(
            model=active_model,
            messages=history,
            stream=True,
            stop=DEFAULT_TOOL_STOP_SEQUENCES,
        )
    elif api_provider == "deepseek":
        deepseek_key = get_api_key("deepseek")
        if not deepseek_key:
            raise ValueError("DEEPSEEK_API_KEY is not configured in environment or database profile.")
        openai_client = get_cached_openai_client(
            api_key=deepseek_key,
            base_url="https://api.deepseek.com/v1"
        )
        return openai_client.chat.completions.create(
            model=active_model,
            messages=history,
            stream=True,
            stop=DEFAULT_TOOL_STOP_SEQUENCES,
        )
    elif api_provider in ("anthropic", "claude"):
        anthropic_key = get_api_key("anthropic") or get_api_key("claude")
        if not anthropic_key:
            raise ValueError("ANTHROPIC_API_KEY is not configured in environment or database profile.")
        anthropic_client = get_cached_anthropic_client(api_key=anthropic_key)
        system_msg = ""
        claude_history = []
        for m in history:
            if m.get("role") == "system":
                system_msg = m.get("content", "")
            else:
                role = "assistant" if m.get("role") == "assistant" else "user"
                claude_history.append({"role": role, "content": m.get("content", "")})

        return anthropic_client.messages.create(
            model=active_model,
            system=system_msg,
            messages=claude_history,
            max_tokens=4096,
            stream=True,
            stop_sequences=DEFAULT_TOOL_STOP_SEQUENCES,
        )
    elif (api_provider or "").lower() == "ollama":
        return client.chat(
            model=active_model,
            messages=history,
            stream=True
        )
    else:
        raise ValueError(f"Unsupported API Provider: '{api_provider}'")


async def async_iter_stream(stream: Any) -> AsyncGenerator[Any, None]:
    """Wraps synchronous or asynchronous generator streams into an async generator without thread deadlock."""
    if hasattr(stream, "__aiter__"):
        async for item in stream:
            yield item
        return

    iterator = iter(stream)
    sentinel = object()
    while True:
        try:
            item = await asyncio.to_thread(lambda: next(iterator, sentinel))
        except Exception as exc:
            yield {"error": str(exc)}
            break
        if item is sentinel:
            break
        yield item


def extract_chunk_content(chunk: Any, model_source: str, api_provider: str) -> str:
    """Extracts raw text delta from varied LLM provider streaming chunk formats."""
    if model_source == "local" or (api_provider or "").lower() == "ollama":
        if hasattr(chunk, "message") and hasattr(chunk.message, "content"):
            return chunk.message.content or ""
        elif isinstance(chunk, dict):
            return chunk.get("message", {}).get("content", "") if isinstance(chunk.get("message"), dict) else ""
        return ""
    if api_provider == "anthropic":
        if getattr(chunk, "type", None) == "content_block_delta" or (isinstance(chunk, dict) and chunk.get("type") == "content_block_delta"):
            delta = getattr(chunk, "delta", None) or (chunk.get("delta") if isinstance(chunk, dict) else None)
            return getattr(delta, "text", "") if delta else (delta.get("text", "") if isinstance(delta, dict) else "")
        return ""
    choices = getattr(chunk, "choices", None) or (chunk.get("choices") if isinstance(chunk, dict) else None)
    if choices and len(choices) > 0:
        first_choice = choices[0]
        delta = getattr(first_choice, "delta", None) or (first_choice.get("delta") if isinstance(first_choice, dict) else None)
        if delta:
            return getattr(delta, "content", "") or (delta.get("content", "") if isinstance(delta, dict) else "")
    return ""


def extract_chunk_tool_calls(chunk: Any, api_provider: str) -> list[dict[str, Any]]:
    """Extracts native streaming tool_calls deltas from OpenAI-compatible or Ollama chunks."""
    calls: list[dict[str, Any]] = []
    if (api_provider or "").lower() == "ollama":
        msg = getattr(chunk, "message", None) or (chunk.get("message") if isinstance(chunk, dict) else None)
        tcs = getattr(msg, "tool_calls", None) or (msg.get("tool_calls") if isinstance(msg, dict) else None)
        if tcs:
            for idx, tc in enumerate(tcs):
                fn = getattr(tc, "function", None) or (tc.get("function") if isinstance(tc, dict) else None)
                if fn:
                    name = getattr(fn, "name", "") or (fn.get("name", "") if isinstance(fn, dict) else "")
                    args = getattr(fn, "arguments", "") or (fn.get("arguments", "") if isinstance(fn, dict) else "")
                    calls.append({"index": idx, "id": "", "name": name, "arguments": args if isinstance(args, str) else json.dumps(args)})
        return calls

    choices = getattr(chunk, "choices", None) or (chunk.get("choices") if isinstance(chunk, dict) else None)
    if not choices:
        return calls
    first = choices[0]
    delta = getattr(first, "delta", None) or (first.get("delta") if isinstance(first, dict) else None)
    tcs = getattr(delta, "tool_calls", None) or (delta.get("tool_calls") if isinstance(delta, dict) else None) if delta else None
    if not tcs:
        return calls
    for tc in tcs:
        fn = getattr(tc, "function", None) or (tc.get("function") if isinstance(tc, dict) else None)
        calls.append({
            "index": getattr(tc, "index", 0) if not isinstance(tc, dict) else tc.get("index", 0),
            "id": (getattr(tc, "id", "") or "") if not isinstance(tc, dict) else (tc.get("id") or ""),
            "name": (getattr(fn, "name", "") or "") if fn and not isinstance(fn, dict) else (fn.get("name", "") if isinstance(fn, dict) else ""),
            "arguments": (getattr(fn, "arguments", "") or "") if fn and not isinstance(fn, dict) else (fn.get("arguments", "") if isinstance(fn, dict) else ""),
        })
    return calls

