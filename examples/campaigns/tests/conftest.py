import asyncio
import importlib
import json
import os
import pathlib
import sys
from typing import Any

import httpx
import pytest

ROOT = pathlib.Path(__file__).parent.parent
PHONE = "1122334455667"


def pytest_configure():
    os.environ.update(
        PYWA_PHONE_ID=PHONE,
        PYWA_TOKEN="test-token",
        PYWA_APP_SECRET="test-secret",
        PYWA_VERIFY_TOKEN="verify",
    )
    tmp = os.environ.get("TMPDIR", "/tmp")
    os.environ["DB_PATH"] = str(pathlib.Path(tmp) / f"campaigns-test-{os.getpid()}.db")
    sys.path.insert(0, str(ROOT))


class Graph:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.errors: dict[
            str, tuple[int, dict]
        ] = {}  # recipient -> (http status, error body)

    def recipients(self) -> list[str]:
        return [c["to"] for c in self.calls if c.get("type") == "template"]


@pytest.fixture
def graph(monkeypatch):
    g = Graph()

    async def fake_send(self, request, **kwargs):
        body = json.loads(request.content) if request.content else {}
        g.calls.append(body)
        if body.get("to") in g.errors:
            status, error = g.errors[body["to"]]
            return httpx.Response(status, json={"error": error}, request=request)
        reply = {
            "messaging_product": "whatsapp",
            "contacts": [{"input": "1", "wa_id": "1"}],
            "messages": [{"id": f"wamid.out{len(g.calls)}"}],
        }
        return httpx.Response(200, json=reply, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send)
    return g


class Env:
    def __init__(self, main: Any, graph: Graph):
        self.main, self.graph = main, graph
        self.db = main.db
        self.sender: Any = importlib.import_module("sender")

    def seed(self, *phones: str) -> None:
        for p in phones:
            self.db.upsert_contact(p, f"N{p[-2:]}", "test")

    def run(self, campaign_id: int, **kw):
        kw.setdefault("rate", 1000)
        kw.setdefault("throttle_pause", 0)
        return asyncio.run(self.sender.run(self.main.wa, campaign_id, **kw))

    def webhook(self, field: str, value: dict) -> None:
        value = {
            "messaging_product": "whatsapp",
            "metadata": {"display_phone_number": "1", "phone_number_id": PHONE},
            **value,
        }
        body = {
            "object": "whatsapp_business_account",
            "entry": [{"id": "1", "changes": [{"field": field, "value": value}]}],
        }
        asyncio.run(self.main.wa.webhook_update_handler(json.dumps(body).encode()))

    def status(
        self, campaign: int, phone: str, status: str, error: dict | None = None
    ) -> None:
        s: dict[str, Any] = {
            "id": "wamid.x",
            "status": status,
            "timestamp": "1697043223",
            "recipient_id": phone,
            "biz_opaque_callback_data": self.sender.Ref(campaign, phone).to_str(),
        }
        if error:
            s["errors"] = [error]
        self.webhook("messages", {"statuses": [s]})

    def says(self, phone: str, text: str) -> None:
        self.webhook(
            "messages",
            {
                "contacts": [
                    {
                        "profile": {"name": "X"},
                        "wa_id": phone,
                        "user_id": "US." + phone[-3:],
                    }
                ],
                "messages": [
                    {
                        "from": phone,
                        "id": f"wamid.in{len(self.graph.calls)}{text}",
                        "timestamp": "1697043223",
                        "type": "text",
                        "text": {"body": text},
                    }
                ],
            },
        )


@pytest.fixture
def env(graph):
    main: Any = importlib.import_module("main")
    for table in ("contacts", "campaigns", "deliveries"):
        main.db._db.execute(f"DELETE FROM {table}")
    return Env(main, graph)
