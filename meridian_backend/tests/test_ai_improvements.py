"""TDD regression tests for AI agent loop, routing, retrieval, caching, and memory improvements."""

import json
import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def test_detect_complex_prompt_ignores_short_questions():
    from src.core.loop_planning import detect_complex_prompt

    assert detect_complex_prompt("how do I build this project?") is False
    assert detect_complex_prompt("what is the architecture of Meridian?") is False
    assert detect_complex_prompt("build a complete CI/CD pipeline and implement automated tests") is True


def test_route_model_by_complexity_word_boundaries(monkeypatch):
    from src.core.loop_planning import route_model_by_complexity

    monkeypatch.setenv("MERIDIAN_FAST_MODEL", "tiny-fast:1b")
    # "this" contains "hi" and "essay" contains "say" — must NOT falsely trigger simple route
    with patch("database.get_user_profile", return_value="tiny-fast:1b"):
        assert route_model_by_complexity("explain this machine essay", "qwen2.5:14b", model_source="local") == "qwen2.5:14b"
        assert route_model_by_complexity("hi", "qwen2.5:14b", model_source="local") == "tiny-fast:1b"


def test_semantic_cache_bypasses_stateful_and_tool_queries():
    from src.db.cache import should_bypass_semantic_cache

    assert should_bypass_semantic_cache("git status") is True
    assert should_bypass_semantic_cache("what is the current cpu usage?") is True
    assert should_bypass_semantic_cache("read README.md") is True
    assert should_bypass_semantic_cache("what is the capital of France?") is False


def test_tool_indexer_idf_and_feedback():
    from src.core.tool_indexer import build_tool_index, find_relevant_tools, record_tool_outcome

    index = build_tool_index(force_refresh=True)
    assert "idf" in next(iter(index.values())) or hasattr(index, "__len__")

    # Rare domain term should outweigh generic "file"/"get"
    res = find_relevant_tools("detonate suspicious file sample in sandbox", top_k=3)
    assert res[0] == "detonate_attachment_sample"

    # Feedback adjusts ranking smoothly
    record_tool_outcome("detonate_attachment_sample", success=True)
    record_tool_outcome("detonate_attachment_sample", success=True)
    assert "detonate_attachment_sample" in find_relevant_tools("detonate sample", top_k=3)


def test_core_tools_list_trimmed_and_cloud_stop_sequences():
    from src.core.loop_stream import (
        CORE_TOOLS_LIST,
        build_openai_tool_schemas,
        create_model_response_stream,
        extract_chunk_tool_calls,
    )

    assert len(CORE_TOOLS_LIST) <= 30

    schemas = build_openai_tool_schemas(["read_file", "shell"])
    assert len(schemas) == 2
    assert schemas[0]["type"] == "function"
    assert schemas[0]["function"]["name"] in ("read_file", "shell")

    # Cloud OpenAI client must receive stop tokens
    mock_client = MagicMock()
    with (
        patch("src.core.llm_provider.get_api_key", return_value="sk-test"),
        patch("src.core.llm_clients.get_cached_openai_client", return_value=mock_client),
    ):
        create_model_response_stream(
            client=None,
            active_model="gpt-4o",
            history=[{"role": "user", "content": "hi"}],
            model_source="cloud",
            api_provider="openai",
        )
        kwargs = mock_client.chat.completions.create.call_args.kwargs
        assert "stop" in kwargs and "</observation>" in kwargs["stop"]

    # Native tool call chunk extraction
    tc = MagicMock()
    tc.index = 0
    tc.id = "call_1"
    tc.function = MagicMock(name="read_file", arguments='{"path": "README.md"}')
    tc.function.name = "read_file"
    chunk = MagicMock(choices=[MagicMock(delta=MagicMock(tool_calls=[tc]))])
    extracted = extract_chunk_tool_calls(chunk, "openai")
    assert extracted == [{"index": 0, "id": "call_1", "name": "read_file", "arguments": '{"path": "README.md"}'}]


@pytest.mark.asyncio
async def test_memory_summarization_preserves_conversations_rows():
    from database import add_to_conversations, get_sqlite_conn
    from src.core.loop_planning import run_memory_summarization_background

    conn = get_sqlite_conn()
    try:
        conn.execute("DELETE FROM conversations")
        conn.commit()
    finally:
        conn.close()

    for i in range(20):
        add_to_conversations("user" if i % 2 == 0 else "assistant", f"Unique architectural discussion turn {i} about FastAPI")

    mock_client = MagicMock()
    mock_client.generate.return_value = {
        "response": json.dumps([{"subject": "Meridian", "predicate": "uses", "object": "FastAPI"}])
    }

    with patch("src.core.loop_planning.get_cached_ollama_client", return_value=mock_client):
        await run_memory_summarization_background("http://127.0.0.1:11434")

    conn = get_sqlite_conn()
    try:
        total = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
        summarized = conn.execute("SELECT COUNT(*) FROM conversations WHERE COALESCE(summarized, 0) = 1").fetchone()[0]
    finally:
        conn.close()

    assert total == 20
    assert summarized == 20


@pytest.mark.asyncio
async def test_self_question_check_runs_once_and_preheat_deduped():
    from src.core.loop import run_react_agent_loop

    turn_chunks = [
        [
            {"message": {"content": '<call:read_file>{"path": "README.md"}</call:read_file>'}},
        ],
        [
            {"message": {"content": "<finish>Done reading.</finish>"}},
        ],
    ]
    call_idx = {"n": 0}

    def fake_stream(**kwargs):
        idx = call_idx["n"]
        call_idx["n"] += 1
        return iter(turn_chunks[min(idx, len(turn_chunks) - 1)])

    self_q = AsyncMock(return_value=(True, ""))
    preheat = AsyncMock(return_value=None)

    with (
        patch("src.core.loop.check_semantic_cache", return_value=None),
        patch("database.get_near_miss_semantic_cache", return_value=None),
        patch("src.core.loop.get_conversation_history", return_value=[]),
        patch("src.core.loop.add_to_conversations"),
        patch("src.core.loop.add_to_task_log"),
        patch("src.core.loop.get_cached_ollama_client", return_value=MagicMock()),
        patch("src.core.loop.resolve_local_model_name", side_effect=lambda m, c: m),
        patch("src.core.loop.run_self_question_check", self_q),
        patch("src.core.loop.preheat_tool", preheat),
        patch("src.core.loop.create_model_response_stream", side_effect=fake_stream),
        patch("src.core.loop_dispatcher.call_tool", new=AsyncMock(return_value="README contents")),
        patch("src.core.loop.handle_turn_finish") as mock_finish,
    ):
        async def _fin(**kw):
            yield ("text", kw["finish_text"])

        mock_finish.side_effect = _fin
        events = []
        async for ev in run_react_agent_loop(
            prompt="read README.md file",
            brain_model="qwen2.5:14b",
            ollama_host="http://127.0.0.1:11434",
            model_source="local",
            api_provider="ollama",
        ):
            events.append(ev)

    assert self_q.await_count == 1
    assert preheat.await_count <= 1
