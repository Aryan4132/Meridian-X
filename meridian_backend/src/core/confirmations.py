"""
confirmations.py — Human-in-the-loop approval gates and safety confirmations for agent tool executions.
"""
import logging

import os
import asyncio
from typing import Dict, Any, Tuple, Optional

active_confirmations: Dict[str, Any] = {}
_confirmations_lock: asyncio.Lock = asyncio.Lock()


def get_confirmations_lock() -> asyncio.Lock:
    return _confirmations_lock


async def register_confirmation(conf_id: str, conf_event: asyncio.Event) -> None:
    async with get_confirmations_lock():
        active_confirmations[conf_id] = {
            "event": conf_event,
            "approved": False
        }


async def approve_confirmation(conf_id: str, approved: bool) -> bool:
    async with get_confirmations_lock():
        if conf_id in active_confirmations:
            active_confirmations[conf_id]["approved"] = approved
            active_confirmations[conf_id]["event"].set()
            return True
        return False


async def pop_confirmation(conf_id: str) -> bool:
    async with get_confirmations_lock():
        conf_data = active_confirmations.pop(conf_id, {})
        return conf_data.get("approved", False)


# Tools that always need a human "yes", whatever their registry tier.
ALWAYS_CONFIRM_TOOLS = frozenset({"delete_file", "db_execute", "kill_process", "run_python"})

# Shell-style tools whose command text is checked against SAFE_SHELL_PREFIXES.
SHELL_TOOLS = frozenset({"run_command", "nl_run", "shell", "terminal", "nl_to_shell"})

# Read-only commands that may run without confirmation. Anything else asks.
# This is an allowlist on purpose: denylists of "dangerous words" are trivial to
# evade (Remove-Item, rm<TAB>, powershell -c, python -c "shutil.rmtree(...)").
SAFE_SHELL_PREFIXES = (
    "git status", "git log", "git diff", "git show", "git branch", "git remote -v",
    "ls", "dir", "pwd", "cd", "echo ", "whoami", "hostname", "date",
    "cat ", "type ", "head ", "tail ", "wc ", "where ", "which ",
    "python --version", "python -v", "node --version", "node -v", "npm --version",
    "pip list", "pip show ", "pip --version", "get-childitem", "get-location", "get-content ",
)

# Characters that chain, redirect or substitute commands; any of them makes a
# command unsafe to auto-run even if it starts with an allowlisted prefix.
_SHELL_META = (";", "&", "|", ">", "<", "`", "$(", "\n", "\r")

def _is_safe_shell_command(cmd: str) -> bool:
    cmd = cmd.strip().lower()
    if not cmd or any(m in cmd for m in _SHELL_META):
        return False
    for prefix in SAFE_SHELL_PREFIXES:
        p = prefix.rstrip()
        if cmd == p or cmd.startswith(p + " ") or (prefix.endswith(" ") and cmd.startswith(prefix)):
            return True
    return False


def _lookup_tier(tool_name: str) -> Optional[int]:
    try:
        from src.tools.registry import TOOL_REGISTRY
        meta = TOOL_REGISTRY.get(tool_name)
        return int(meta["tier"]) if meta else None
    except Exception:
        return None


def check_approval_gate(
    tool_name: str,
    kwargs: Optional[Dict[str, Any]] = None,
    *,
    tier: Optional[int] = None,
    **extra: Any,
) -> Tuple[bool, str]:
    """Decide whether a tool call needs a human "yes" before it runs (PL-12).

    Only the user can relax this gate: Unrestricted PC mode (security guard
    level 0) or MERIDIAN_DISABLE_SYSTEM_GUARD=1. Flags inside the tool
    arguments are written by the model and are never trusted.
    """
    args_map = dict(kwargs or {})
    args_map.update(extra)

    if os.getenv("MERIDIAN_DISABLE_SYSTEM_GUARD") == "1":
        return False, ""

    try:
        from database import get_unrestricted_pc_access
        if get_unrestricted_pc_access():
            return False, ""
    except Exception:
        logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    if tool_name in ALWAYS_CONFIRM_TOOLS:
        return True, f"Action '{tool_name}' requires explicit user confirmation."

    if tool_name in SHELL_TOOLS:
        cmd = str(args_map.get("command", "") or args_map.get("cmd", "") or args_map.get("natural_language", ""))
        if _is_safe_shell_command(cmd):
            return False, ""
        return True, f"Shell command needs confirmation: '{cmd[:200]}'"

    if tier is None:
        tier = _lookup_tier(tool_name)
    if tier is not None and tier >= 2:
        return True, f"'{tool_name}' is a tier {tier} action and requires explicit user confirmation."

    return False, ""
