"""The phone can answer safety-gate approvals for prompts it sent, and only those."""
import asyncio
import json
import uuid

import pytest
from fastapi.testclient import TestClient


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


@pytest.fixture
def fake_agent_loop(monkeypatch):
    """Agent loop that asks for approval once, then reports the decision."""
    from src.core import loop as loop_module
    from src.core.confirmations import register_confirmation, pop_confirmation

    async def fake_loop(prompt, brain_model, ollama_host, **kwargs):
        conf_id = f"conf-{uuid.uuid4()}"
        event = asyncio.Event()
        await register_confirmation(conf_id, event)
        yield _sse("confirmation", {
            "id": conf_id, "tool": "run_command", "args": {"command": "rm -rf build"},
            "tier": 2, "reason": "Shell command needs confirmation",
        })
        try:
            await asyncio.wait_for(event.wait(), timeout=5)
        except asyncio.TimeoutError:
            pass
        approved = await pop_confirmation(conf_id)
        yield _sse("final", {"chat": "approved" if approved else "rejected"})

    monkeypatch.setattr(loop_module, "run_react_agent_loop", fake_loop)


def _receive_until(ws, msg_type: str, limit: int = 20) -> dict:
    for _ in range(limit):
        msg = json.loads(ws.receive_text())
        if msg.get("type") == msg_type:
            return msg
    raise AssertionError(f"no {msg_type} message received")


@pytest.mark.parametrize("approve", [True, False])
def test_phone_answers_approval_for_its_prompt(fake_agent_loop, approve):
    from api import app
    with TestClient(app) as c, c.websocket_connect("/ws") as ws:
        _receive_until(ws, "handshake_ack")
        ws.send_text(json.dumps({"type": "user_prompt", "content": "clean the build"}))
        req = _receive_until(ws, "confirmation_request")
        assert req["tool"] == "run_command"
        assert req["args"] == {"command": "rm -rf build"}

        ws.send_text(json.dumps({"type": "confirmation_response", "id": req["id"], "approved": approve}))
        closed = _receive_until(ws, "confirmation_closed")
        assert closed["status"] == ("approved" if approve else "rejected")
        reply = _receive_until(ws, "agent_reply")
        assert reply["content"] == ("approved" if approve else "rejected")


def test_phone_cannot_answer_unknown_or_foreign_confirmation():
    from api import app
    from src.core.confirmations import active_confirmations
    foreign_id = "conf-desktop-only"
    active_confirmations[foreign_id] = {"event": asyncio.Event(), "approved": False}
    try:
        with TestClient(app) as c, c.websocket_connect("/ws") as ws:
            _receive_until(ws, "handshake_ack")
            ws.send_text(json.dumps({"type": "confirmation_response", "id": foreign_id, "approved": True}))
            closed = _receive_until(ws, "confirmation_closed")
            assert closed["status"] == "unknown_or_expired"
        assert active_confirmations[foreign_id]["approved"] is False
    finally:
        active_confirmations.pop(foreign_id, None)


def test_pairing_qr_uses_real_token_and_encodes_url():
    from api import app
    from src.core.auth import get_mobile_pairing_token
    with TestClient(app) as c:
        info = c.get("/api/system/pairing-info").json()
    assert info["auth_token"] == get_mobile_pairing_token()
    assert info["auth_token"] != "meridian_local_pair"
    assert info["pairing_uri"].startswith("meridian://pair?url=ws%3A%2F%2F")
    assert "lan_enabled" in info
