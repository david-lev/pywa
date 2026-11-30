import json
import logging
import pathlib

import httpx
import pytest

from pywa import WhatsApp, _logging
from pywa._logging import log_api_response, log_once, unreachable_url_hint, url_host
from pywa_async import WhatsApp as WhatsAppAsync

_MESSAGE_UPDATE = json.loads(
    pathlib.Path("tests/data/updates/message.json").read_text()
)["text"]


@pytest.fixture(autouse=True)
def _reset_log_once():
    _logging._logged_once.clear()


def _api_error(code: int, status: int = 400) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": "boom"}})


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (190, "access token is invalid or expired"),
        (131030, "not in the allowed list"),
        (131047, "24-hour customer service window"),
    ],
)
def test_api_error_hints(caplog, code, expected):
    caplog.set_level(logging.WARNING, logger="pywa")
    log_api_response(
        logging.getLogger("pywa.api"), "POST", "/1/messages", _api_error(code), 0.0
    )
    assert expected in caplog.text
    assert f"code={code}" in caplog.text


def test_api_error_without_hint(caplog):
    caplog.set_level(logging.WARNING, logger="pywa")
    log_api_response(
        logging.getLogger("pywa.api"), "POST", "/1/messages", _api_error(999), 0.0
    )
    assert "code=999" in caplog.text
    assert "[" not in caplog.text.split("code=999")[1]


def test_log_once_dedupes_per_key(caplog):
    logger = logging.getLogger("pywa.test_once")
    caplog.set_level(logging.WARNING, logger="pywa")
    for _ in range(3):
        log_once(logger, logging.WARNING, "k1", "first")
    log_once(logger, logging.WARNING, "k2", "second")
    assert caplog.text.count("first") == 1
    assert caplog.text.count("second") == 1


def test_url_host_hides_signed_path():
    assert (
        url_host(
            "https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1&hash=SECRET"
        )
        == "lookaside.fbsbx.com"
    )


def test_duplicate_update_not_logged_at_info(caplog):
    wa = WhatsApp(
        phone_id="1122334455667",
        token="xyz",
        filter_updates=False,
        skip_duplicate_updates=True,
    )
    caplog.set_level(logging.INFO, logger="pywa")
    body = json.dumps(_MESSAGE_UPDATE).encode()
    wa.webhook_update_handler(body)
    caplog.clear()
    wa.webhook_update_handler(body)
    assert "duplicate" not in caplog.text


@pytest.mark.parametrize(
    "url",
    [
        "https://localhost/webhook",
        "https://127.0.0.1/webhook",
        "https://192.168.1.5/webhook",
        "http://example.com/webhook",
        "https://bot.internal/webhook",
    ],
)
def test_unreachable_url_hint_for_urls_meta_cannot_call(url):
    assert "tunnel" in unreachable_url_hint(url)


@pytest.mark.parametrize("url", ["https://example.com/webhook", "https://8.8.8.8/x"])
def test_unreachable_url_hint_is_none_for_public_https(url):
    assert unreachable_url_hint(url) is None


# --- secrets never reach the logs ---


def _mock_client(handler, cls=WhatsApp):
    transport = httpx.MockTransport(handler)
    session = (httpx.AsyncClient if cls is WhatsAppAsync else httpx.Client)(
        transport=transport, base_url="https://graph.facebook.com/v26.0"
    )
    return cls(phone_id="1", token="MY-TOKEN", session=session, validate_updates=False)


def test_request_log_masks_pin_and_codes(caplog):
    from pywa._logging import describe_request_kwargs

    shown = describe_request_kwargs(
        {
            "json": {"pin": "123456", "messaging_product": "whatsapp"},
            "params": {
                "code": "654321",
                "client_secret": "S",
                "fb_exchange_token": "T",
            },
        }
    )
    assert not any(secret in shown for secret in ("123456", "654321", "'S'", "'T'"))
    assert "whatsapp" in shown


def test_response_log_masks_tokens_but_keeps_error_codes(caplog):
    caplog.set_level(5, logger="pywa")
    ok = httpx.Response(
        200, json={"access_token": "SECRET-TOKEN", "token_type": "bearer"}
    )
    log_api_response(
        logging.getLogger("pywa.api"), "GET", "/oauth/access_token", ok, 0.0
    )
    assert "SECRET-TOKEN" not in caplog.text
    assert "bearer" in caplog.text  # the rest of the body is still there

    caplog.clear()
    log_api_response(
        logging.getLogger("pywa.api"), "POST", "/1/messages", _api_error(190), 0.0
    )
    assert '"code":190' in caplog.text  # an error code is not a secret


def test_httpx_info_log_masks_secrets_in_the_url(caplog):
    caplog.set_level(logging.INFO, logger="httpx")
    httpx_logger = logging.getLogger("httpx")
    httpx_logger.info(
        'HTTP Request: %s %s "%s %d %s"',
        "GET",
        "https://graph.facebook.com/v26.0/oauth/access_token?client_id=1&client_secret=TOP-SECRET&code=654321",
        "HTTP/1.1",
        200,
        "OK",
    )
    assert "TOP-SECRET" not in caplog.text and "654321" not in caplog.text
    assert "client_id=1" in caplog.text and "client_secret=***" in caplog.text


def test_non_json_success_response_is_logged_with_context(caplog):
    wa = _mock_client(lambda request: httpx.Response(200, text="<html>gateway</html>"))
    caplog.set_level(logging.WARNING, logger="pywa")
    with pytest.raises(ValueError):
        wa.api._request("GET", "/1/whatever")
    assert "GET /1/whatever -> 200" in caplog.text
    assert "not JSON" in caplog.text


@pytest.mark.asyncio
async def test_non_json_success_response_is_logged_with_context_async(caplog):
    wa = _mock_client(
        lambda request: httpx.Response(200, text="<html>gateway</html>"), WhatsAppAsync
    )
    caplog.set_level(logging.WARNING, logger="pywa")
    with pytest.raises(ValueError):
        await wa.api._request("GET", "/1/whatever")
    assert "GET /1/whatever -> 200" in caplog.text and "not JSON" in caplog.text


# --- why an update was not handled ---


def _wa(**kwargs):
    return WhatsApp(
        phone_id="1122334455667", token="xyz", validate_updates=False, **kwargs
    )


def _send(wa, payload):
    return wa.webhook_update_handler(json.dumps(payload).encode())


def test_raising_filter_is_reported_as_such_and_does_not_hide_other_handlers(caplog):
    from pywa import filters, handlers

    wa = _wa(continue_handling=True)
    ran = []
    wa.add_handlers(handlers.MessageHandler(lambda *_: ran.append("a"), filters.text))
    wa.add_handlers(
        handlers.MessageHandler(
            lambda *_: ran.append("b"), filters.new(lambda *_: 1 / 0)
        )
    )
    wa.add_handlers(handlers.MessageHandler(lambda *_: ran.append("c"), filters.text))
    caplog.set_level(logging.INFO, logger="pywa")
    assert _send(wa, _MESSAGE_UPDATE) == ("ok", 200)
    assert ran == ["a", "c"]
    assert "while checking the filters of" in caplog.text
    access = [r.getMessage() for r in caplog.records if r.name == "pywa.access"]
    assert len(access) == 1 and "<lambda> (filter raised)" in access[0]
    assert "Failed to process update" not in caplog.text  # no IndexError masking it


def test_raising_filter_of_the_first_handler(caplog):
    from pywa import filters, handlers

    wa = _wa()
    wa.add_handlers(
        handlers.MessageHandler(lambda *_: None, filters.new(lambda *_: 1 / 0))
    )
    caplog.set_level(logging.INFO, logger="pywa")
    assert _send(wa, _MESSAGE_UPDATE) == ("ok", 200)
    assert "IndexError" not in caplog.text
    assert "ZeroDivisionError" in caplog.text


def test_unsupported_field_warns(caplog):
    wa = _wa()
    payload = json.loads(json.dumps(_MESSAGE_UPDATE))
    payload["entry"][0]["changes"][0]["field"] = "some_new_meta_field"
    caplog.set_level(logging.WARNING, logger="pywa")
    _send(wa, payload)
    assert "Unknown update field: some_new_meta_field" in caplog.text


def test_unknown_nfm_reply_warns(caplog):
    wa = _wa()
    payload = json.loads(json.dumps(_MESSAGE_UPDATE))
    msg = payload["entry"][0]["changes"][0]["value"]["messages"][0]
    msg["type"] = "interactive"
    msg.pop("text", None)
    msg["interactive"] = {
        "type": "nfm_reply",
        "nfm_reply": {"name": "brand_new_reply", "response_json": "{}"},
    }
    caplog.set_level(logging.WARNING, logger="pywa")
    _send(wa, payload)
    assert "Unknown nfm_reply name: brand_new_reply" in caplog.text


def test_no_handlers_warning_when_the_server_starts(caplog):
    pytest.importorskip("starlette")
    caplog.set_level(logging.WARNING, logger="pywa")
    wa = WhatsApp(phone_id="1", token="t", verify_token="v", validate_updates=False)
    wa._setup_and_get_starlette_app()
    assert "No handlers are registered" in caplog.text

    caplog.clear()
    wa = WhatsApp(phone_id="1", token="t", verify_token="v", validate_updates=False)
    wa.on_message(lambda *_: None)
    wa._setup_and_get_starlette_app()
    assert "No handlers are registered" not in caplog.text
