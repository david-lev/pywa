"""
Notification Service — send WhatsApp template notifications from ANY backend over a small HTTP API.

    your backend ── POST /notifications ──▶ this service ──▶ WhatsApp ──▶ customer
                                                  ▲                         │
                                                  └── delivery statuses ◀───┘  (sent / delivered / read / failed)

What a real notification service needs, and has here:
* **Idempotency** — the same `idempotency_key` never sends twice, so your backend can retry freely.
* **An outbox** in SQLite — every notification, its status (forward-only), the WhatsApp message id, the error.
* **Retries with backoff** for transient failures (rate limits, WhatsApp outages), a clear failure for permanent ones.
* **Opt-out** — a customer who replies STOP is never messaged again until they send START; WhatsApp's own
  "user stopped marketing messages" error is honored too.
* **Validation** against a template catalog, an API key on every route, and a /stats endpoint for monitoring.

Run:  uvicorn main:app --host 0.0.0.0 --port 8000      (see README.md)
"""

import asyncio
import contextlib
import dataclasses
import hmac
import json
import os
import re
import sqlite3
from typing import Annotated

import db
import httpx
from catalog import CATALOG
from config import settings
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from pywa_async import WhatsApp, errors, filters, types
from pywa_async.types.templates import BodyText, TemplateLanguage


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(
        retry_loop()
    )  # referenced here, so it can't be garbage collected mid-flight
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="WhatsApp notification service", lifespan=lifespan)

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ["PYWA_VERIFY_TOKEN"],
    server=app,
    webhook_endpoint="/webhook",
)


@dataclasses.dataclass(frozen=True, slots=True)
class Tracker(types.CallbackData):
    """Attached to every send; WhatsApp returns it on the status webhooks, so we know which notification it is."""

    notification: str


# ── Sending ───────────────────────────────────────────────────────────────────────────────────────


def backoff(attempts: int) -> float:
    return min(30 * 2**attempts, 3600)


def is_transient(error: Exception) -> bool:
    return isinstance(
        error, httpx.TransportError | errors.ThrottlingError | errors.ServiceUnavailable
    ) or bool(getattr(error, "is_transient", False))


async def attempt(notification_id: str) -> str:
    """Try to send one notification now. Returns its new status."""
    row = db.get(notification_id)
    if row is None:
        return "missing"
    params = json.loads(row["params"])
    try:
        sent = await wa.send_template(
            to=row["recipient"],
            name=row["template"],
            language=TemplateLanguage.ENGLISH_US,
            params=[BodyText.params(**params)],
            tracker=Tracker(notification_id),
        )
    except errors.UserStoppedMarketingMessages as e:
        db.opt_out(row["recipient"])  # WhatsApp told us: stop. Remember it.
        db.fail(notification_id, e.code, str(e), row["attempts"] + 1)
    except (httpx.TransportError, errors.WhatsAppError) as e:
        code = getattr(e, "code", None)
        if is_transient(e) and row["attempts"] + 1 < settings.max_attempts:
            db.schedule_retry(notification_id, code, str(e), backoff(row["attempts"]))
        else:
            db.fail(notification_id, code, str(e), row["attempts"] + 1)
    else:
        db.mark_accepted(notification_id, sent.id)
    updated = db.get(notification_id)
    return updated["status"] if updated else "missing"


async def retry_loop() -> None:
    while True:
        try:
            for row in db.due_retries():
                if db.claim_retry(row["id"]):
                    await attempt(row["id"])
        except Exception:
            wa.logger.exception("retry loop error")
        await asyncio.sleep(10)


# ── The HTTP API ──────────────────────────────────────────────────────────────────────────────────


def require_key(x_api_key: Annotated[str, Header()] = "") -> None:
    if not hmac.compare_digest(x_api_key.encode(), settings.api_key.encode()):
        raise HTTPException(401, "invalid API key")


class NotificationRequest(BaseModel):
    template: str
    to: str = Field(
        description="Recipient phone number with country code, digits only or E.164 (+972...)"
    )
    params: dict[str, str] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, max_length=128)


def view(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "template": row["template"],
        "to": row["recipient"],
        "status": row["status"],
        "attempts": row["attempts"],
        "message_id": row["message_id"],
        "error": {"code": row["error_code"], "message": row["error"]}
        if row["error"]
        else None,
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/notifications", status_code=202, dependencies=[Depends(require_key)])
async def send_notification(body: NotificationRequest):
    spec = CATALOG.get(body.template)
    if spec is None:
        raise HTTPException(
            422, f"unknown template {body.template!r}; known: {sorted(CATALOG)}"
        )
    if set(body.params) != set(spec.params):
        raise HTTPException(
            422,
            f"template {spec.name!r} needs exactly these params: {list(spec.params)}",
        )
    recipient = re.sub(r"[\s\-()]", "", body.to).lstrip("+")
    if not re.fullmatch(r"\d{8,15}", recipient):
        raise HTTPException(
            422, "`to` must be a phone number with country code, e.g. +972501234567"
        )
    if db.is_opted_out(recipient):
        raise HTTPException(409, "recipient opted out of notifications")

    notification_id, created = db.create(
        spec.name, recipient, body.params, body.idempotency_key
    )
    if created:
        await attempt(notification_id)
    row = db.get(notification_id)
    assert row is not None
    if row["status"] == "failed":
        raise HTTPException(502, detail=view(row))
    return view(row)


@app.get("/notifications/{notification_id}", dependencies=[Depends(require_key)])
async def get_notification(notification_id: str):
    row = db.get(notification_id)
    if row is None:
        raise HTTPException(404, "no such notification")
    return view(row)


@app.get("/stats", dependencies=[Depends(require_key)])
async def stats():
    return db.stats()


# ── Delivery statuses from WhatsApp ───────────────────────────────────────────────────────────────


@wa.on_message_status(filters.sent | filters.delivered | filters.read, factory=Tracker)
async def progressed(_: WhatsApp, status: types.MessageStatus[Tracker]):
    if status.tracker:
        db.advance(status.tracker.notification, status.status.value.lower())


@wa.on_message_status(filters.failed, factory=Tracker)
async def failed_later(_: WhatsApp, status: types.MessageStatus[Tracker]):
    """The API accepted the message but WhatsApp could not deliver it."""
    if not status.tracker:
        return
    error = status.error
    code = error.code if error else None
    wa.logger.warning("notification %s failed: %s", status.tracker.notification, error)
    if isinstance(error, errors.UserStoppedMarketingMessages):
        row = db.get(status.tracker.notification)
        if row:
            db.opt_out(row["recipient"])
    db.fail(status.tracker.notification, code, str(error))


# ── Customers writing back ────────────────────────────────────────────────────────────────────────

STOP = filters.matches("stop", "unsubscribe", "cancel", "end", "הסר", ignore_case=True)
START = filters.matches("start", "subscribe", "הרשם", ignore_case=True)


@wa.on_message(STOP, priority=10)
async def stop(_: WhatsApp, msg: types.Message):
    db.opt_out(msg.from_user.wa_id or msg.from_user.bsuid)
    await msg.reply(
        "You won't receive notifications from us anymore. Reply START to subscribe again."
    )


@wa.on_message(START, priority=10)
async def start(_: WhatsApp, msg: types.Message):
    db.opt_in(msg.from_user.wa_id or msg.from_user.bsuid)
    await msg.reply("You're subscribed again ✅")


@wa.on_message(filters.text)
async def anything_else(_: WhatsApp, msg: types.Message):
    await msg.reply(
        f"This number sends notifications from {settings.business_name}. Reply STOP to unsubscribe."
    )
