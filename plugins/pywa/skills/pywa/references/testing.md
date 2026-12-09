# Testing a bot without Meta

Feed a webhook payload to the client and capture what it sends. No network, no credentials. This was run against the
`pywa new` project (the handler echoes text).

```python
# tests/test_bot.py
import json

import httpx
import pytest


def text_update(text: str, phone_id: str = "1122334455667") -> bytes:
    """A minimal WhatsApp `messages` webhook for one incoming text message."""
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
                                    "phone_number_id": phone_id,
                                },
                                "contacts": [
                                    {
                                        "profile": {"name": "Test"},
                                        "wa_id": "972987654321",
                                        "user_id": "US.1",
                                    }
                                ],
                                "messages": [
                                    {
                                        "from": "972987654321",
                                        "id": "wamid.1",
                                        "timestamp": "1697043223",
                                        "type": "text",
                                        "text": {"body": text},
                                    }
                                ],
                            },
                        }
                    ],
                }
            ],
        }
    ).encode()


@pytest.fixture
def sent(monkeypatch):
    """Every request pywa makes to the Graph API lands here instead of reaching Meta."""
    requests: list[dict] = []

    def fake_send(self, request, **kwargs):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "messaging_product": "whatsapp",
                "contacts": [{"input": "1", "wa_id": "1"}],
                "messages": [{"id": "wamid.OUT"}],
            },
            request=request,
        )

    monkeypatch.setattr(httpx.Client, "send", fake_send)
    return requests


def test_echoes_text(monkeypatch, sent):
    monkeypatch.setenv(
        "PYWA_PHONE_ID", "1122334455667"
    )  # whatever main.py reads at import
    monkeypatch.setenv("PYWA_TOKEN", "test-token")
    monkeypatch.setenv("PYWA_APP_SECRET", "test-secret")
    import main

    _, status = main.wa.webhook_update_handler(text_update("hello"))
    assert status == 200
    assert sent[-1]["text"]["body"] == "You said: hello"
```

Notes:

- `phone_number_id` in the payload must equal the client's `phone_id`, and `entry[0].id` must equal its `waba_id` if it
  has one (or pass `filter_updates=False`), or the update is silently ignored; `--log-level debug` shows the drop. In
  `pywa_async`, `await wa.webhook_update_handler(...)` returns after the handler finished.
- The client needs a dummy `token` to reply, and an identical payload is skipped the second time
  (`skip_duplicate_updates=True` by default): vary `messages[0].id` or pass `skip_duplicate_updates=False`. The async
  client needs `httpx.AsyncClient.send` patched instead of `httpx.Client.send`.
- `webhook_update_handler` skips signature validation. To test the real HTTP path including the signature, build the app
  with `wa._setup_and_get_starlette_app()` (private) and post with `starlette.testclient.TestClient`, sending
  `X-Hub-Signature-256: sha256=<hmac-sha256(app_secret, body)>`.
- The repository's `tests/data/updates/*.json` holds real payloads for buttons, list selections, media, statuses and
  Flow completions; copy the shape you need.
- For a button tap, copy `callback_button.json` and set `interactive.button_reply.id` to your `callback_data`.
