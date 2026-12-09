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
_ids = itertools.count(1)
PHONE = "1122334455667"


def pytest_configure():
    os.environ.update(
        PYWA_PHONE_ID=PHONE,
        PYWA_TOKEN="test-token",
        PYWA_APP_SECRET="test-secret",
        STAFF_ID="972111111111",
        DEMO_MODE="1",
        RATE_LIMIT_PER_MINUTE="5",
    )
    os.environ["DB_PATH"] = str(
        pathlib.Path(os.environ.get("TMPDIR", "/tmp"))
        / f"assistant-test-{os.getpid()}.db"
    )
    sys.path.insert(0, str(ROOT))


def payload(
    text: str | None = None, *, user: str = "972987654321", kind: str = "text"
) -> bytes:
    next_id = next(_ids)
    message = {
        "from": user,
        "id": f"wamid.{next_id}",
        "timestamp": "1697043223",
        "type": kind,
    }
    message[kind] = (
        {"body": text}
        if kind == "text"
        else {"id": "1", "mime_type": "audio/ogg", "sha256": "x", "voice": True}
    )
    return json.dumps(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "1",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {
                                    "display_phone_number": "1",
                                    "phone_number_id": PHONE,
                                },
                                "contacts": [
                                    {
                                        "profile": {"name": "Dana"},
                                        "wa_id": user,
                                        "user_id": "US." + user[-3:],
                                    }
                                ],
                                "messages": [message],
                            },
                        }
                    ],
                }
            ],
        }
    ).encode()


@pytest.fixture
def sent(monkeypatch):
    """Everything pywa sends to the Graph API."""
    out: list[dict] = []

    async def fake_send(self, request, **kwargs):
        body = json.loads(request.content) if request.content else {}
        out.append(body)
        return httpx.Response(
            200,
            json={
                "messaging_product": "whatsapp",
                "contacts": [{"input": "1", "wa_id": "1"}],
                "messages": [{"id": "wamid.OUT"}],
                "success": True,
            },
            request=request,
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send)
    return out


@pytest.fixture
def bot(sent):
    main: Any = importlib.import_module("main")

    main.db._db.execute("DELETE FROM messages")
    main.db._db.execute("DELETE FROM handoffs")
    main._recent.clear()

    class Bot:
        module = main

        def say(self, text=None, **kw):
            before = len(sent)
            asyncio.run(main.wa.webhook_update_handler(payload(text, **kw)))
            return sent[before:]

    return Bot()


def texts(calls: list[dict]) -> list[str]:
    return [c["text"]["body"] for c in calls if c.get("type") == "text"]
