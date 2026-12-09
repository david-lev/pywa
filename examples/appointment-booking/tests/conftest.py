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
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = pathlib.Path(__file__).parent.parent
PHONE = "1122334455667"
_ids = itertools.count(1)


def pytest_configure():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    os.environ.update(
        PYWA_PHONE_ID=PHONE,
        PYWA_TOKEN="test-token",
        PYWA_APP_SECRET="test-secret",
        PYWA_VERIFY_TOKEN="verify",
        PYWA_BUSINESS_PRIVATE_KEY=pem,
        BOOKING_FLOW_ID="999",
        FLOW_MODE="DRAFT",
        OPEN_TIME="09:00",
        CLOSE_TIME="17:00",
        WORK_DAYS="0,1,2,3,4,5,6",
        MIN_NOTICE_HOURS="0",
        TIMEZONE="UTC",
    )
    tmp = os.environ.get("TMPDIR", "/tmp")
    os.environ["DB_PATH"] = str(pathlib.Path(tmp) / f"booking-test-{os.getpid()}.db")
    sys.path.insert(0, str(ROOT))


@pytest.fixture
def sent(monkeypatch):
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


class Shop:
    def __init__(self, main: Any, sent: list[dict]):
        self.main, self.sent = main, sent

    def say(
        self, text: str, user: str = "972987654321", name: str = "Dana"
    ) -> list[dict]:
        before = len(self.sent)
        value = {
            "messaging_product": "whatsapp",
            "metadata": {"display_phone_number": "1", "phone_number_id": PHONE},
            "contacts": [
                {"profile": {"name": name}, "wa_id": user, "user_id": "US." + user[-3:]}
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
        return self.sent[before:]


@pytest.fixture
def shop(sent):
    main: Any = importlib.import_module("main")
    for table in ("bookings", "taken", "customers"):
        main.db._db.execute(f"DELETE FROM {table}")
    return Shop(main, sent)
