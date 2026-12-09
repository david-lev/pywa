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
KEY = "k" * 24
_ids = itertools.count(1)


def pytest_configure():
    os.environ.update(
        PYWA_PHONE_ID=PHONE,
        PYWA_TOKEN="test-token",
        PYWA_APP_SECRET="test-secret",
        PYWA_VERIFY_TOKEN="verify",
        NOTIFY_API_KEY=KEY,
        MAX_ATTEMPTS="3",
    )
    tmp = os.environ.get("TMPDIR", "/tmp")
    os.environ["DB_PATH"] = str(pathlib.Path(tmp) / f"notify-test-{os.getpid()}.db")
    sys.path.insert(0, str(ROOT))


class Graph:
    """A scriptable fake of the Graph API: `fail_next` is a list of (http status, error body) to return first."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.fail_next: list[tuple[int, dict]] = []


@pytest.fixture
def graph(monkeypatch):
    g = Graph()
    real_send = httpx.AsyncClient.send

    async def fake_send(self, request, **kwargs):
        if (
            request.url.host != "graph.facebook.com"
        ):  # the tests' own calls into the app go through
            return await real_send(self, request, **kwargs)
        body = json.loads(request.content) if request.content else {}
        g.calls.append(body)
        if g.fail_next:
            status, error = g.fail_next.pop(0)
            return httpx.Response(status, json={"error": error}, request=request)
        reply = {
            "messaging_product": "whatsapp",
            "contacts": [{"input": "1", "wa_id": "1"}],
            "messages": [{"id": f"wamid.out{len(g.calls)}"}],
            "success": True,
        }
        return httpx.Response(200, json=reply, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", fake_send)
    return g


class Service:
    def __init__(self, main: Any):
        self.main = main
        self.headers = {"X-API-Key": KEY}

    def request(self, method: str, path: str, **kw):
        from httpx import ASGITransport

        async def go():
            async with httpx.AsyncClient(
                transport=ASGITransport(app=self.main.app), base_url="http://svc"
            ) as c:
                return await c.request(method, path, **kw)

        return asyncio.run(go())

    def send(
        self,
        template="order_shipped",
        to="+972 50-123-4567",
        params=None,
        key=None,
        headers=None,
    ):
        params = (
            {"name": "Dana", "order_id": "A1", "tracking_url": "https://x.co/1"}
            if params is None
            else params
        )
        body = {
            "template": template,
            "to": to,
            "params": params,
            "idempotency_key": key,
        }
        return self.request(
            "POST",
            "/notifications",
            json=body,
            headers=self.headers if headers is None else headers,
        )

    def webhook(self, status: str, tracker: str, error: dict | None = None):
        s: dict[str, Any] = {
            "id": "wamid.out1",
            "status": status,
            "timestamp": "1697043223",
            "recipient_id": "972501234567",
            "biz_opaque_callback_data": tracker,
        }
        if error:
            s["errors"] = [error]
        value = {
            "messaging_product": "whatsapp",
            "metadata": {"display_phone_number": "1", "phone_number_id": PHONE},
            "statuses": [s],
        }
        body = {
            "object": "whatsapp_business_account",
            "entry": [{"id": "1", "changes": [{"field": "messages", "value": value}]}],
        }
        asyncio.run(self.main.wa.webhook_update_handler(json.dumps(body).encode()))

    def customer_says(self, text: str, user: str = "972501234567"):
        value = {
            "messaging_product": "whatsapp",
            "metadata": {"display_phone_number": "1", "phone_number_id": PHONE},
            "contacts": [
                {"profile": {"name": "Dana"}, "wa_id": user, "user_id": "US.567"}
            ],
            "messages": [
                {
                    "from": user,
                    "id": f"wamid.in{next(_ids)}",
                    "timestamp": "1697043223",
                    "type": "text",
                    "text": {"body": text},
                }
            ],
        }
        body = {
            "object": "whatsapp_business_account",
            "entry": [{"id": "1", "changes": [{"field": "messages", "value": value}]}],
        }
        asyncio.run(self.main.wa.webhook_update_handler(json.dumps(body).encode()))


@pytest.fixture
def svc(graph):
    main: Any = importlib.import_module("main")
    for table in ("notifications", "optouts"):
        main.db._db.execute(f"DELETE FROM {table}")
    return Service(main)
