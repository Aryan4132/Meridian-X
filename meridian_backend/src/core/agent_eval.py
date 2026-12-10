"""Offline deterministic evaluation benchmark for Meridian-X AI agent components."""

import inspect
import json
from typing import Any

from src.core.loop_executor import auto_heal_tool_args, sanitize_tool_args_str
from src.core.loop_parser import StreamingXMLParser, fallback_extract_tool_calls
from src.core.loop_planning import detect_complex_prompt, route_model_by_complexity
from src.core.loop_stream import generate_tools_doc
from src.core.tool_indexer import find_relevant_tools
from src.db.cache import should_bypass_semantic_cache

RETRIEVAL_CASES: list[tuple[str, str]] = [
    ("detonate suspicious sample attachment in sandbox", "detonate_attachment_sample"),
    ("audit my connected usb peripherals", "audit_usb_peripherals"),
    ("calculate leave by time for my trip", "calculate_leave_by_time"),
    ("check dns health and security", "audit_dns_health"),
    ("generate totp 2fa verification code", "generate_totp_code"),
    ("compose a gmail draft in chrome", "chrome_compose_gmail"),
    ("scan downloads folder for clutter", "scan_downloads_folder"),
]

ROUTING_CASES: list[tuple[str, Any, Any]] = [
    ("complex_false_question", "how do I build this project?", False),
    ("complex_false_explain", "explain the architecture of Meridian-X", False),
    ("complex_true_build", "build a complete CI/CD pipeline and deploy it", True),
    ("route_no_substring_hi", "explain this machine essay", "qwen2.5-eval-brain:32b"),
    ("route_actual_hi", "hi", "fast-routed"),
    ("cache_bypass_git", "git status", True),
    ("cache_bypass_file", "read README.md", True),
    ("cache_allow_static", "what is the capital of France?", False),
]


def run_agent_eval_suite() -> dict[str, Any]:
    """Run offline golden benchmark across retrieval, routing, cache, and parsing."""
    retrieval_hits = 0
    for prompt, expected_tool in RETRIEVAL_CASES:
        found = find_relevant_tools(prompt, top_k=5)
        doc = generate_tools_doc(prompt=prompt, brain_model="gpt-4o")
        slm_doc = generate_tools_doc(prompt=prompt, brain_model="llama3.2:1b")
        slm_count = len([ln for ln in slm_doc.splitlines() if ln.strip()])
        if expected_tool in found and expected_tool in doc and slm_count <= 10:
            retrieval_hits += 1
    retrieval_precision = retrieval_hits / len(RETRIEVAL_CASES)

    routing_hits = 0
    for kind, prompt, expected in ROUTING_CASES:
        if kind.startswith("complex_"):
            actual = detect_complex_prompt(prompt)
        elif kind.startswith("route_"):
            actual = route_model_by_complexity(prompt, "qwen2.5-eval-brain:32b", model_source="local")
            if expected == "fast-routed" and actual != "qwen2.5-eval-brain:32b":
                actual = "fast-routed"
        else:
            actual = should_bypass_semantic_cache(prompt)
        if actual == expected:
            routing_hits += 1
    routing_accuracy = routing_hits / len(ROUTING_CASES)

    parser_checks = 0
    parser_hits = 0

    # 1. Streaming XML call parsing
    parser_checks += 1
    p = StreamingXMLParser()
    events = p.feed('<thought>Check repo</thought><call:read_file>{"path": "README.md"}</call:read_file>')
    if any(e.get("type") == "call" and e.get("name") == "read_file" for e in events):
        parser_hits += 1

    # 2. Fallback markdown JSON extraction
    parser_checks += 1
    fb = fallback_extract_tool_calls('```json\n{"tool": "shell", "command": "git status"}\n```')
    if fb and fb[0][0] == "shell":
        parser_hits += 1

    # 3. Malformed JSON argument sanitization
    for raw_arg in ("{'command': 'dir'}", 'command="dir"', "dir /w", '{command: "dir",}'):
        parser_checks += 1
        try:
            parsed = json.loads(sanitize_tool_args_str(raw_arg, tool_name="shell"))
            if parsed.get("command"):
                parser_hits += 1
        except Exception:
            pass

    # 4. Signature type auto-healing
    parser_checks += 1

    def _sig_fn(path: str, limit: int, strict: bool = False):
        return None

    healed, changed = auto_heal_tool_args(
        inspect.signature(_sig_fn),
        {"path": '"C:\\a\\b.py"', "limit": "10", "strict": "true"},
    )
    if changed and healed == {"path": "C:/a/b.py", "limit": 10, "strict": True}:
        parser_hits += 1

    parser_recovery_rate = parser_hits / parser_checks
    overall_pass = (
        retrieval_precision >= 0.85
        and routing_accuracy >= 0.90
        and parser_recovery_rate >= 0.95
    )

    return {
        "retrieval_precision": round(retrieval_precision, 3),
        "routing_accuracy": round(routing_accuracy, 3),
        "parser_recovery_rate": round(parser_recovery_rate, 3),
        "overall_pass": overall_pass,
    }
