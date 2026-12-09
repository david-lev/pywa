"""
Campaigns — the webhook side: delivery tracking and everything that keeps you compliant.

The sending side is `campaigns.py` (a CLI you run when you want to send). This process must be running
to receive:
  * delivery statuses  (sent / delivered / read / failed) -> campaign reports
  * STOP / START replies and WhatsApp's own "stop promotions" choice -> the opt-out list

Run it:  uv run pywa run        (see README.md)
"""

import db
import sender
from client import wa
from config import settings

from pywa_async import WhatsApp, filters, types
from pywa_async.types.user_preferences import MarketingPreference


def who(user: types.User) -> str:
    return user.wa_id or user.bsuid


# ── Delivery tracking ─────────────────────────────────────────────────────────────────────────────


@wa.on_message_status(
    filters.sent | filters.delivered | filters.read, factory=sender.Ref
)
async def progressed(_: WhatsApp, status: types.MessageStatus[sender.Ref]):
    if status.tracker:
        db.advance(
            status.tracker.campaign, status.tracker.phone, status.status.value.lower()
        )


@wa.on_message_status(filters.failed, factory=sender.Ref)
async def failed(_: WhatsApp, status: types.MessageStatus[sender.Ref]):
    if status.tracker:
        code = status.error.code if status.error else None
        db.fail(status.tracker.campaign, status.tracker.phone, code, str(status.error))
        wa.logger.warning(
            "campaign %s: %s failed: %s",
            status.tracker.campaign,
            status.tracker.phone,
            status.error,
        )


# ── Consent ───────────────────────────────────────────────────────────────────────────────────────


@wa.on_user_marketing_preferences
async def preference_changed(_: WhatsApp, update: types.UserMarketingPreferences):
    """WhatsApp's own "stop promotions" / "resume promotions" choice. Obey it, always."""
    db.set_opt_in(
        who(update.from_user),
        update.value != MarketingPreference.STOP,
        "whatsapp: preference",
    )


@wa.on_message(
    filters.matches("stop", "unsubscribe", "הסר", ignore_case=True), priority=10
)
async def stop(_: WhatsApp, msg: types.Message):
    db.set_opt_in(who(msg.from_user), False, "reply: STOP")
    await msg.reply(
        "You've been unsubscribed and won't get promotions from us. Reply START to subscribe again."
    )


@wa.on_message(
    filters.matches("start", "subscribe", "הרשם", ignore_case=True), priority=10
)
async def start(_: WhatsApp, msg: types.Message):
    db.set_opt_in(who(msg.from_user), True, "reply: START")
    await msg.reply("You're subscribed again ✅ Reply STOP any time to unsubscribe.")


@wa.on_message(filters.text)
async def anything_else(_: WhatsApp, msg: types.Message):
    await msg.reply(
        f"Thanks for writing to {settings.business_name}! Reply STOP to unsubscribe from promotions."
    )
