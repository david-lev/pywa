"""
Voice Call-Back Bot
=====================
Feature focus: the WhatsApp Calling API (`pywa.types.calls`) — requesting call permission,
initiating/accepting calls, and reacting to the full call lifecycle (ringing, answered, rejected,
terminated).

What makes this a call-back *service* rather than a log of events:

* **Typed tracker.** `initiate_call(..., tracker=CallRef(reason))` comes back on the call's status
  updates (`factory=CallRef`), so every outcome knows *why* the call was made.
* **Permission handling.** Business-initiated calls need the user's permission; `/call_me` checks it,
  asks if missing (`CallPermissionRequestButton`) and calls once granted.
* **Guard rails.** No second callback while one is in flight, and incoming calls outside opening hours
  are rejected politely instead of ringing into the void.
* **Closing the loop.** A rejected or unanswered callback sends the customer a text and offers a retry;
  `/calls` shows a summary of recent calls.

⚠️ pywa transports call *signaling* (permissions, SDP offers/answers, lifecycle events) — it does
not negotiate or carry audio itself. A real deployment still needs a WebRTC/VoIP media stack to
produce actual SDP answers and handle the RTP audio stream. This example uses a static placeholder
SDP (`answer.sdp`) so you can see the full call flow without that extra infrastructure — see
README.md for what a production setup additionally needs.
"""

import dataclasses
import datetime
import os
import pathlib

import dotenv

from pywa_async import WhatsApp, errors, filters, types
from pywa_async.types.calls import (
    CallDirection,
    CallPermissionStatus,
    CallTerminateStatus,
    SessionDescription,
)

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

STAFF_NUMBER = os.getenv("STAFF_NUMBER")
OPEN_HOUR, CLOSE_HOUR = (
    int(h) for h in os.getenv("OPEN_HOURS", "0-24").split("-")
)  # UTC

_PLACEHOLDER_SDP = SessionDescription(
    sdp_type="answer",
    sdp=(pathlib.Path(__file__).parent / "answer.sdp").read_text(),
)


@dataclasses.dataclass(frozen=True, slots=True)
class CallRef(types.CallbackData):
    """Why a call was started. Attached as the tracker, returned on the call's updates."""

    reason: str


@dataclasses.dataclass
class CallRecord:
    when: datetime.datetime
    user: str
    direction: str
    outcome: str
    seconds: int = 0


CALL_LOG: list[CallRecord] = []
IN_FLIGHT: set[str] = set()  # bsuids we're currently calling back


def is_open_now() -> bool:
    return OPEN_HOUR <= datetime.datetime.now(datetime.timezone.utc).hour < CLOSE_HOUR


def log(user: str, direction: str, outcome: str, seconds: int = 0) -> None:
    CALL_LOG.append(
        CallRecord(
            datetime.datetime.now(datetime.timezone.utc),
            user,
            direction,
            outcome,
            seconds,
        )
    )


def request_button() -> types.CallPermissionRequestButton:
    return types.CallPermissionRequestButton()


async def call_back(user: str, reason: str) -> bool:
    """Start a call to `user`. Returns False (and tells nobody) when it couldn't be started."""
    if user in IN_FLIGHT:
        return False
    IN_FLIGHT.add(user)
    try:
        call = await wa.initiate_call(
            to=user, sdp=_PLACEHOLDER_SDP, tracker=CallRef(reason)
        )
    except errors.WhatsAppError as e:
        IN_FLIGHT.discard(user)
        wa.logger.error("couldn't call %s: %s", user, e)
        return False
    wa.logger.info("Calling %s back (call id: %s, reason: %s)", user, call.id, reason)
    return True


# ── Asking for and using permission ───────────────────────────────────────────────────────────────


@wa.on_message(filters.command("call_me", ignore_case=True))
async def request_callback(_: WhatsApp, msg: types.Message):
    user = msg.from_user.bsuid
    if user in IN_FLIGHT:
        await msg.reply("📞 We're already calling you — please pick up!")
        return
    permissions = await wa.get_call_permissions(from_user=user)
    if permissions.permission.status == CallPermissionStatus.NO_PERMISSION:
        await msg.reply(
            "We'd like to call you back about your request — is that okay?",
            buttons=request_button(),
        )
    elif await call_back(user, "callback_request"):
        await msg.reply("Calling you now! 📞")
    else:
        await msg.reply(
            "😕 I couldn't start the call right now. Please try again in a moment."
        )


@wa.on_call_permission_update(filters.call_permission_accepted)
async def on_permission_granted(_: WhatsApp, update: types.CallPermissionUpdate):
    if await call_back(update.from_user.bsuid, "permission_granted"):
        await update.reply("Great, calling you now! 📞")
    else:
        await update.reply(
            "Thanks! We couldn't start the call just now — send /call_me to retry."
        )


@wa.on_call_permission_update(filters.call_permission_rejected)
async def on_permission_denied(_: WhatsApp, update: types.CallPermissionUpdate):
    await update.reply("No problem — you can text us here anytime instead.")


# ── Incoming calls ────────────────────────────────────────────────────────────────────────────────


@wa.on_call_connect(filters.incoming_call)
async def on_incoming_call(_: WhatsApp, call: types.CallConnect):
    """
    A customer is calling the business directly. Outside opening hours we reject politely and offer a
    callback; otherwise pre-accepting first (recommended by Meta) reduces audio clipping once we
    `accept` right after. Both use the placeholder SDP — see the docstring at the top of this file.
    """
    user = call.from_user.bsuid
    if not is_open_now():
        await call.reject()
        log(user, "incoming", "rejected (closed)")
        await wa.send_message(
            user,
            f"🌙 We're closed right now (open {OPEN_HOUR}:00-{CLOSE_HOUR}:00 UTC). Want us to call you back?",
            buttons=request_button(),
        )
        return
    await call.pre_accept(sdp=_PLACEHOLDER_SDP)
    await call.accept(sdp=_PLACEHOLDER_SDP)
    wa.logger.info("Answered an incoming call from %s", user)


# ── Callback lifecycle (business-initiated calls carry our tracker) ───────────────────────────────


@wa.on_call_status(filters.call_ringing, factory=CallRef)
async def on_ringing(_: WhatsApp, status: types.CallStatus):
    # The tracker comes back as the `CallRef` we attached in `call_back` (None for calls we didn't track).
    reason = status.tracker.reason if isinstance(status.tracker, CallRef) else "-"
    wa.logger.info(
        "Call to %s is ringing… (reason: %s)", status.from_user.bsuid, reason
    )


@wa.on_call_status(filters.call_answered, factory=CallRef)
async def on_answered(_: WhatsApp, status: types.CallStatus):
    wa.logger.info("Call to %s was answered!", status.from_user.bsuid)


@wa.on_call_status(filters.call_rejected, factory=CallRef)
async def on_call_status_rejected(_: WhatsApp, status: types.CallStatus):
    user = status.from_user.bsuid
    IN_FLIGHT.discard(user)
    log(user, "outgoing", "rejected by user")
    # Close the loop: tell the customer how to get a callback later, and flag it to a human.
    await wa.send_message(
        user,
        "We tried to call you but couldn't connect. Reply /call_me when it suits you.",
    )
    if STAFF_NUMBER:
        await wa.send_message(STAFF_NUMBER, f"Callback to {user} was rejected.")


@wa.on_call_terminate
async def on_call_terminate(_: WhatsApp, call: types.CallTerminate):
    user = call.from_user.bsuid
    IN_FLIGHT.discard(user)
    outcome = call.status.value.lower()
    if (
        call.status == types.calls.CallTerminateStatus.FAILED
        and call.direction.value == "BUSINESS_INITIATED"
    ):
        await wa.send_message(
            user, "We couldn't reach you by phone. Reply /call_me to try again."
        )
    log(user, call.direction.value.lower(), outcome, call.duration or 0)
    wa.logger.info(
        "Call with %s ended: status=%s, duration=%ss", user, outcome, call.duration or 0
    )


@wa.on_message(filters.command("calls", ignore_case=True))
async def calls_summary(_: WhatsApp, msg: types.Message):
    """Recent calls with this customer."""
    mine = [c for c in CALL_LOG if c.user == msg.from_user.bsuid][-5:]
    await msg.reply(
        "\n".join(
            f"{c.when:%m-%d %H:%M} · {c.direction} · {c.outcome} · {c.seconds}s"
            for c in mine
        )
        or "No calls yet — send /call_me."
    )


# Run with: pywa dev
