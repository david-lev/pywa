"""
Appointment Booking — book, remind and cancel appointments entirely inside WhatsApp.

    /book  ──▶ a WhatsApp Flow (service + date) ──▶ server computes the REAL free times ──▶ booked
    reminder ──▶ approved template, sent REMINDER_HOURS before ──▶ customer
    /my ──▶ list + cancel

Production concerns handled here:
* double booking is impossible: slots are database rows with a primary key (see `db.py`);
* the free-times list is computed per request from the database and the business hours (`scheduling.py`);
* reminders go out as *templates* (the 24h window will usually be closed days after booking) from a
  background task that survives restarts and can't double-send (atomic `reminded` flag);
* the app is your own FastAPI app (`server=app`), so health checks and the reminder task are yours.

Run:  uvicorn main:app --host 0.0.0.0 --port 8000        (see README.md)
"""

import asyncio
import contextlib
import dataclasses
import datetime
import os

import db
import scheduling
from config import SERVICE_BY_ID, SERVICES, settings
from fastapi import FastAPI
from flow_json import book_screen, done_screen, times_screen

from pywa_async import WhatsApp, errors, filters, types
from pywa_async.types import FlowRequest, FlowResponse
from pywa_async.types.templates import BodyText, TemplateLanguage


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(
        send_reminders()
    )  # held here: a task nobody references can be garbage collected
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Appointment booking", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ["PYWA_VERIFY_TOKEN"],
    business_private_key=os.environ["PYWA_BUSINESS_PRIVATE_KEY"],
    business_private_key_password=os.environ.get("PYWA_BUSINESS_PRIVATE_KEY_PASSWORD"),
    server=app,
    webhook_endpoint="/webhook",
)


@dataclasses.dataclass(frozen=True, slots=True)
class Cancel(types.CallbackData):
    booking: int


def pretty(start: datetime.datetime | str) -> str:
    if isinstance(start, str):
        start = datetime.datetime.fromisoformat(start)
    return start.strftime("%a %d %b, %H:%M")


# ── The Flow: server side ─────────────────────────────────────────────────────────────────────────


def book_screen_data() -> dict:
    today = settings.now().date()
    return {
        "services": [{"id": s.id, "title": s.title} for s in SERVICES],
        "min_date": today.isoformat(),
        "max_date": (today + datetime.timedelta(days=settings.days_ahead)).isoformat(),
        "unavailable_dates": scheduling.unavailable_dates(),
    }


def times_screen_data(service: str, day: str) -> dict:
    when = datetime.date.fromisoformat(day)
    return {
        "slots": [{"id": t, "title": t} for t in scheduling.free_times(when, service)],
        "service": service,
        "date": day,
        "heading": f"Free times on {when.strftime('%A, %d %b')}",
    }


@wa.on_flow_request(endpoint="/flows/booking")
async def booking_flow(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    raise NotImplementedError(req)  # only reached for unknown actions


@booking_flow.on_init
async def on_init(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    return req.respond(screen=book_screen, data=book_screen_data())


@booking_flow.on_data_exchange(screen=book_screen)
async def on_book(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    data = req.data or {}
    service, day = str(data.get("service", "")), str(data.get("date", ""))
    if service not in SERVICE_BY_ID:
        return req.respond(
            screen=book_screen, data=book_screen_data(), error_message="Pick a service."
        )
    try:
        times = times_screen_data(service, day)
    except ValueError:
        return req.respond(
            screen=book_screen, data=book_screen_data(), error_message="Pick a date."
        )
    if not times["slots"]:
        return req.respond(
            screen=book_screen,
            data=book_screen_data(),
            error_message="Nothing is free that day — try another date.",
        )
    return req.respond(screen=times_screen, data=times)


@booking_flow.on_data_exchange(screen=times_screen)
async def on_times(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    data = req.data or {}
    service, day, time_ = (str(data.get(k, "")) for k in ("service", "date", "time"))
    customer = req.flow_token or ""
    try:
        start = scheduling.parse_start(day, time_)
        slots = SERVICE_BY_ID[service].slots
    except (ValueError, KeyError):
        return req.respond(
            screen=times_screen,
            data=times_screen_data(service, day),
            error_message="Pick a time.",
        )

    # The slot may have been taken since the list was shown: the database decides.
    booking_id = (
        db.book(customer, db.name_of(customer), service, start, slots)
        if time_ in scheduling.free_times(start.date(), service)
        else None
    )
    if booking_id is None:
        return req.respond(
            screen=times_screen,
            data=times_screen_data(service, day),
            error_message="Sorry, that time was just taken. Pick another one.",
        )

    summary = f"{SERVICE_BY_ID[service].title.split(' (')[0]}, {pretty(start)}"
    # Confirm in the chat too: the Flow's "Done" button is optional for the customer to press.
    await wa.send_message(
        customer,
        f"✅ Booked: *{summary}*\nWe'll remind you {settings.reminder_hours} hours before.",
        buttons=[types.Button("❌ Cancel it", callback_data=Cancel(booking_id))],
    )
    return req.respond(
        screen=done_screen, data={"summary": summary, "booking_id": str(booking_id)}
    )


# ── The chat around it ────────────────────────────────────────────────────────────────────────────


@wa.on_message(priority=100)
async def remember(_: WhatsApp, msg: types.Message):
    db.remember_name(msg.from_user.bsuid, msg.from_user.name or "there")
    msg.continue_handling()


async def offer_booking(msg: types.Message) -> None:
    if not settings.flow_id:
        await msg.reply("Booking isn't set up yet (BOOKING_FLOW_ID is missing).")
        return
    await msg.reply(
        f"Let's book you in at *{settings.business_name}* 💇",
        buttons=types.FlowButton(
            title="Book now",
            flow_id=settings.flow_id,
            flow_token=msg.from_user.bsuid,  # comes back on every Flow request: tells us who is booking
            flow_action_type=types.FlowActionType.DATA_EXCHANGE,
            mode=(
                types.FlowStatus.DRAFT
                if os.environ.get("FLOW_MODE") == "DRAFT"
                else types.FlowStatus.PUBLISHED
            ),
        ),
    )


@wa.on_message(filters.command("book", "start", "hi", ignore_case=True), priority=10)
async def book(_: WhatsApp, msg: types.Message):
    await offer_booking(msg)


@wa.on_message(filters.command("my", ignore_case=True), priority=10)
async def my_bookings(_: WhatsApp, msg: types.Message):
    rows = db.upcoming(msg.from_user.bsuid)
    if not rows:
        await msg.reply("You have no upcoming appointments. Send /book to make one.")
        return
    await msg.reply(
        "Your upcoming appointments:",
        buttons=types.SectionList(
            button_title="Manage",
            sections=[
                types.Section(
                    title="Tap one to cancel it",
                    rows=[
                        types.SectionRow(
                            title=pretty(r["start"])[:24],
                            description=SERVICE_BY_ID[r["service"]].title,
                            callback_data=Cancel(r["id"]),
                        )
                        for r in rows[:10]
                    ],
                )
            ],
        ),
    )


async def cancel_booking(
    update: types.CallbackButton[Cancel] | types.CallbackSelection[Cancel],
):
    booking = db.get(update.data.booking)
    if booking and db.cancel(booking["id"], update.from_user.bsuid):
        await update.reply(
            f"Cancelled: {pretty(booking['start'])}. Send /book to pick another time."
        )
    else:
        await update.reply("That appointment was already cancelled (or isn't yours).")


@wa.on_callback_button(factory=Cancel)
async def cancel_from_button(_: WhatsApp, clb: types.CallbackButton[Cancel]):
    await cancel_booking(clb)


@wa.on_callback_selection(factory=Cancel)
async def cancel_from_list(_: WhatsApp, sel: types.CallbackSelection[Cancel]):
    await cancel_booking(sel)


@wa.on_message(filters.text)
async def fallback(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "Send /book to book an appointment or /my to see (and cancel) yours."
    )


# ── Reminders ─────────────────────────────────────────────────────────────────────────────────────


async def remind_due() -> int:
    """One pass: remind customers whose appointment is within REMINDER_HOURS. The customer last wrote days
    ago, so this has to be a template (`setup.py` creates it). Returns how many reminders were sent."""
    sent = 0
    for booking in db.due_reminders(settings.reminder_hours * 3600):
        if not db.mark_reminded(booking["id"]):
            continue  # another worker already took it
        try:
            await wa.send_template(
                to=booking["customer"],
                name=settings.reminder_template,
                language=TemplateLanguage.ENGLISH_US,
                params=[
                    BodyText.params(
                        name=booking["name"],
                        service=SERVICE_BY_ID[booking["service"]].title.split(" (")[0],
                        business=settings.business_name,
                        when=pretty(booking["start"]),
                    )
                ],
            )
            sent += 1
        except errors.WhatsAppError as e:
            wa.logger.error("reminder for booking %s failed: %s", booking["id"], e)
            db.unmark_reminded(booking["id"])  # try again next minute
    return sent


async def send_reminders() -> None:
    while True:
        try:
            await remind_due()
        except Exception:
            wa.logger.exception("reminder loop error")
        await asyncio.sleep(60)
