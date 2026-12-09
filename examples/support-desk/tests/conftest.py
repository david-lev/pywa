import asyncio
import importlib
import itertools
import json
import os
import pathlib
import sys
from typing import Any

import httpx
import pytest

ROOT = pathlib.Path(__file__).parent.parent
PHONE = "1122334455667"
AGENT_A, AGENT_B = "972111111111", "972222222222"
_ids = itertools.count(1)


def pytest_configure():
    os.environ.update(
        PYWA_PHONE_ID=PHONE,
        PYWA_TOKEN="test-token",
        PYWA_APP_SECRET="test-secret",
        AGENT_IDS=f"{AGENT_A},{AGENT_B}",
        BUSINESS_HOURS="00:00-23:59",
        WORK_DAYS="0,1,2,3,4,5,6",
    )
    tmp = os.environ.get("TMPDIR", "/tmp")
    os.environ["DB_PATH"] = str(pathlib.Path(tmp) / f"desk-test-{os.getpid()}.db")
    sys.path.insert(0, str(ROOT))


def update(
    message: dict, user: str, name: str = "Dana", statuses: list | None = None
) -> bytes:
    value: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "1", "phone_number_id": PHONE},
        "contacts": [
            {"profile": {"name": name}, "wa_id": user, "user_id": "US." + user[-3:]}
        ],
    }
    value["messages"] = [
        {
            "from": user,
            "id": f"wamid.in{next(_ids)}",
            "timestamp": "1697043223",
            **message,
        }
    ]
    entry = {"id": "1", "changes": [{"field": "messages", "value": value}]}
    return json.dumps(
        {"object": "whatsapp_business_account", "entry": [entry]}
    ).encode()


@pytest.fixture
def sent(monkeypatch):
    """Everything pywa sends to the Graph API (each send gets its own message id, like the real API)."""
    out: list[dict] = []

    async def fake_send(self, request, **kwargs):
        body = json.loads(request.content) if request.content else {}
        out.append(body)
        reply = {
            "messaging_product": "whatsapp",
            "contacts": [{"input": "1", "wa_id": "1"}],
            "messages": [{"id": f"wamid.out{len(out)}"}],
            "success": True,
        }
        return httpx.Response(200, json=reply, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send)
    return out


class Desk:
    def __init__(self, main: Any, sent: list[dict]):
        self.main, self.sent = main, sent

    def feed(self, message: dict, user: str, **kw) -> list[dict]:
        before = len(self.sent)
        asyncio.run(self.main.wa.webhook_update_handler(update(message, user, **kw)))
        return self.sent[before:]

    def say(self, text: str, user: str, reply_to: str | None = None, **kw):
        message: dict[str, Any] = {"type": "text", "text": {"body": text}}
        if reply_to:
            message["context"] = {"from": PHONE, "id": reply_to}
        return self.feed(message, user, **kw)

    def tap(self, callback_data: str, user: str):
        message = {
            "type": "interactive",
            "interactive": {
                "type": "button_reply",
                "button_reply": {"id": callback_data, "title": "x"},
            },
            "context": {"from": PHONE, "id": "wamid.out0"},
        }
        return self.feed(message, user)


@pytest.fixture
def desk(sent):
    main: Any = importlib.import_module("main")
    for table in ("conversations", "events", "relays"):
        main.db._db.execute(f"DELETE FROM {table}")
    return Desk(main, sent)


def to(call: dict) -> str | None:
    return call.get("to") or call.get("recipient")


def texts(calls: list[dict]) -> list[str]:
    return [c["text"]["body"] for c in calls if c.get("type") == "text"]


def claim_data(calls: list[dict], agent: str) -> str:
    for c in calls:
        if to(c) == agent and c.get("type") == "interactive":
            return c["interactive"]["action"]["buttons"][0]["reply"]["id"]
    raise AssertionError("no claim button was sent to " + agent)
