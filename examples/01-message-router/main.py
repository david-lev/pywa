"""
Smart Support Router Bot
=========================
Feature focus: `pywa.filters` — composable conditions that decide which updates a handler receives.

A support bot whose routing logic lives almost entirely in filters, not in `if` chains:

* **Priority tiers.** The first matching handler wins, so a denylist is *one* high-priority handler
  that swallows the update — no `& ~is_blocked` repeated on every route.
* **Composition** with `&`, `|` and `~` (`filters.image | filters.video`, `is_open & command(...)`).
* **Custom filters** with `@filters.new` / `filters.new(...)`, including a filter that *captures* a
  regex match into `msg.shared_data` so the handler doesn't have to parse the text a second time.
* **Built-ins beyond text:** documents by extension, voice notes, stickers, `location_in_radius`,
  forwarded messages and `filters.unsupported`.
* **Data-driven routes:** FAQs and stores are tables turned into handlers by small functions.
"""

import datetime
import os
import re

import dotenv

from pywa_async import WhatsApp, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

# Comma separated BSUIDs to ignore. `wa_id` (the phone number) can be missing for users who enabled
# WhatsApp usernames, so `bsuid` — always present — is the identifier to key a denylist on.
BLOCKED_BSUIDS = {
    n.strip() for n in os.getenv("BLOCKED_BSUIDS", "").split(",") if n.strip()
}
SUPPORT_AGENT_NUMBER = os.getenv(
    "SUPPORT_AGENT_NUMBER"
)  # where escalations are forwarded
OPEN_HOUR, CLOSE_HOUR = (
    int(h) for h in os.getenv("OPEN_HOURS", "9-17").split("-")
)  # UTC

# Priority tiers (higher runs first). Within a tier, handlers run in registration order.
GATE, COMMAND, SPECIFIC = 100, 50, 10  # everything else defaults to 0

ORDER_RE = re.compile(r"\b([A-Z]{2}\d{6})\b", re.IGNORECASE)
STORES = {  # name -> (lat, lon, address)
    "Downtown": (32.0853, 34.7818, "1 Rothschild Blvd"),
    "Harbor": (32.0530, 34.7500, "12 Namal St"),
}


# ── Custom filters ────────────────────────────────────────────────────────────────────────────────


@filters.new
def is_blocked(_: WhatsApp, msg: types.Message) -> bool:
    """A custom filter is any callable `(client, update) -> bool`."""
    return msg.from_user.bsuid in BLOCKED_BSUIDS


@filters.new
def is_open(_: WhatsApp, __: types.Message) -> bool:
    return OPEN_HOUR <= datetime.datetime.now(datetime.timezone.utc).hour < CLOSE_HOUR


@filters.new
def has_order_number(_: WhatsApp, msg: types.Message) -> bool:
    """Matches texts containing an order number *and* stashes it for the handler."""
    if msg.text and (m := ORDER_RE.search(msg.text)):
        msg.shared_data["order_number"] = m.group(1).upper()
        return True
    return False


# ── Gate: silently drop abusive users ─────────────────────────────────────────────────────────────


@wa.on_message(is_blocked, priority=GATE)
async def drop_blocked(_: WhatsApp, msg: types.Message):
    wa.logger.warning("ignoring blocked user %s", msg.from_user.bsuid)
    # Returning is enough: the first matching handler wins, so nothing below runs for this message.


# ── Commands ──────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(
    filters.command("start", "hi", "hello", ignore_case=True), priority=COMMAND
)
async def greet(_: WhatsApp, msg: types.Message):
    await msg.react("👋")
    await msg.reply(
        f"Hi {msg.from_user.name}! I can help with *shipping*, *returns*, *pricing*, your order "
        "(just send the order number, e.g. AB123456), or find a *store* (share your location).\n"
        "Send /human to talk to a person."
    )


@wa.on_message(
    is_open & filters.command("human", "agent", ignore_case=True), priority=COMMAND
)
async def escalate(_: WhatsApp, msg: types.Message):
    await msg.reply("🙋 Connecting you with a human agent — hang tight!")
    if SUPPORT_AGENT_NUMBER:
        who = msg.from_user.wa_id or msg.from_user.bsuid
        await wa.send_message(
            SUPPORT_AGENT_NUMBER, f"📨 {msg.from_user.name} ({who}) asked for a human."
        )


@wa.on_message(
    ~is_open & filters.command("human", "agent", ignore_case=True), priority=COMMAND
)
async def escalate_closed(_: WhatsApp, msg: types.Message):
    await msg.reply(
        f"🌙 Our agents are available {OPEN_HOUR}:00-{CLOSE_HOUR}:00 UTC. Leave a message and we'll reply first thing."
    )


# ── Specific content ──────────────────────────────────────────────────────────────────────────────


@wa.on_message(has_order_number, priority=SPECIFIC)
async def order_lookup(_: WhatsApp, msg: types.Message):
    order = msg.shared_data[
        "order_number"
    ]  # captured by the filter — no second regex here
    await msg.reply(
        f"📦 Order *{order}* is on its way. (Hook this up to your order system.)"
    )


@wa.on_message(filters.document & filters.extensions(".pdf"), priority=SPECIFIC)
async def pdf_received(_: WhatsApp, msg: types.Message):
    await msg.reply("📄 Thanks for the PDF — an agent will review it shortly.")


@wa.on_message(filters.image | filters.video, priority=SPECIFIC)
async def photo_received(_: WhatsApp, msg: types.Message):
    await msg.react("📥")
    await msg.reply(
        "Thanks, we received your photo — please add a short description of the problem."
    )


@wa.on_message(filters.audio, priority=SPECIFIC)
async def voice_note(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "🎧 I can't listen to voice notes yet — could you type it out, or send /human?"
    )


@wa.on_message(
    filters.sticker | filters.reaction | filters.forwarded, priority=SPECIFIC
)
async def ignore_noise(_: WhatsApp, __: types.Message):
    """Stickers, reactions and forwards need no reply; matching them stops the fallback."""


@wa.on_message(filters.unsupported, priority=SPECIFIC)
async def unsupported(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "I can't read that type of message. Please send text, a photo or a PDF."
    )


def register_store(name: str, lat: float, lon: float, address: str) -> None:
    """One handler per store, keyed by a `location_in_radius` filter (radius in km)."""

    async def callback(_: WhatsApp, msg: types.Message):
        await msg.reply(f"📍 You're close to our *{name}* store — {address}.")

    # `wa.on_message(...)` is a plain function call too, so handlers can be registered in a loop.
    wa.on_message(filters.location_in_radius(lat, lon, radius=3), priority=SPECIFIC)(
        callback
    )


for _name, (_lat, _lon, _address) in STORES.items():
    register_store(_name, _lat, _lon, _address)


@wa.on_message(
    filters.location, priority=SPECIFIC - 1
)  # runs only if no store was within 3 km
async def no_store_nearby(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "😕 There's no store within 3 km of you. We deliver nationwide — try *shipping*."
    )


# ── FAQ: a table of keywords → answer, turned into handlers ───────────────────────────────────────

FAQS = {
    (
        "shipping",
        "delivery",
        "ship",
    ): "📦 Orders ship within 1-2 business days and arrive in 3-5 days domestically.",
    (
        "return",
        "refund",
        "exchange",
    ): "↩️ You can return any item within 30 days for a full refund — just reply with your order number.",
    (
        "price",
        "pricing",
        "cost",
        "how much",
    ): "💰 Pricing depends on the plan. Send /human for a custom quote.",
}


def register_faq(keywords: tuple[str, ...], answer: str) -> None:
    async def callback(_: WhatsApp, msg: types.Message):
        await msg.reply(answer)

    wa.on_message(filters.text & filters.contains(*keywords, ignore_case=True))(
        callback
    )


for _keywords, _answer in FAQS.items():
    register_faq(_keywords, _answer)


# ── Fallback ──────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.text, priority=-1)
async def fallback(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "🤔 I didn't catch that. Try *shipping*, *returns*, *pricing*, an order number, or /human."
    )


# Run with: pywa dev
