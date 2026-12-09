"""
Support Desk — a shared WhatsApp inbox with human handoff.

Customers write to ONE business number; your agents answer from their own WhatsApp. The bot is the
switchboard in between:

    customer ──▶ bot ──▶ every agent (🙋 Claim) ──first to tap wins──▶ that agent only
    customer ◀── bot ◀── agent  (the agent just *replies* to the relayed message)

Production concerns handled here: state in SQLite, race-free claiming, routing by WhatsApp "reply"
(so one agent can serve several customers at once), media relay, business hours, WhatsApp's 24-hour
window (+ re-opening with a template), CSAT rating, delivery errors reported to the agent.
"""

import dataclasses
import os
import sqlite3
import time

import db
from config import settings

from pywa_async import WhatsApp, errors, filters, types
from pywa_async.types.templates import BodyText, TemplateLanguage

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ.get("PYWA_VERIFY_TOKEN"),
    callback_url=os.environ.get("CALLBACK_URL"),
    app_id=os.environ.get("PYWA_APP_ID"),
)

is_agent = filters.from_users(*settings.agent_ids)


@dataclasses.dataclass(frozen=True, slots=True)
class Claim(types.CallbackData):
    conversation: int


@dataclasses.dataclass(frozen=True, slots=True)
class Rate(types.CallbackData):
    conversation: int
    score: int


# ── Customers ─────────────────────────────────────────────────────────────────────────────────────


def preview(msg: types.Message) -> str:
    return msg.text or f"[{msg.type.value}]"


async def relay_to_agent(msg: types.Message, conversation: sqlite3.Row) -> None:
    """Forward what the customer sent to the agent who owns the conversation, remembering the message id."""
    header = f"*#{conversation['id']} {conversation['name']}*"
    if msg.type == types.MessageType.TEXT:
        sent = await wa.send_message(conversation["agent"], f"{header}\n{msg.text}")
    else:  # photos, documents, voice notes, locations... are copied as they are
        caption = getattr(msg.media, "caption", None) if msg.has_media else None
        sent = await msg.copy(
            to=conversation["agent"], body=f"{header}\n{caption or ''}".strip()
        )
    db.remember_relay(sent.id, conversation["id"])


async def notify_agents(conversation_id: int, name: str, first: str) -> None:
    for agent in settings.agent_ids:
        try:
            await wa.send_message(
                agent,
                f"🆕 *#{conversation_id} {name}*\n{first[:300]}",
                buttons=[
                    types.Button("🙋 Claim", callback_data=Claim(conversation_id))
                ],
            )
        except errors.WhatsAppError as e:
            wa.logger.error("could not notify agent %s: %s", agent, e)


@wa.on_message(~is_agent & ~filters.reaction & ~filters.sticker)
async def from_customer(_: WhatsApp, msg: types.Message):
    customer = msg.from_user.bsuid
    conversation = db.current(customer)
    if conversation is None:
        name = msg.from_user.name or "Customer"
        conversation_id = db.create(customer, name)
        db.log(conversation_id, "customer", preview(msg))
        await notify_agents(conversation_id, name, preview(msg))
        ahead = db.position(conversation_id) - 1
        text = (
            "Thanks for contacting us 🙏 An agent will be with you shortly."
            if ahead == 0
            else f"Thanks for contacting us 🙏 You're number {ahead + 1} in line."
        )
        if not settings.is_open():
            text = (
                f"We're closed right now (open {settings.hours}). "
                "Your message is saved and an agent will reply when we open."
            )
        await msg.reply(text)
        return

    db.touch(conversation["id"])
    db.log(conversation["id"], "customer", preview(msg))
    if conversation["status"] == "assigned":
        await relay_to_agent(msg, conversation)
    else:
        await msg.react(
            "⏳"
        )  # still waiting for an agent: we have it, nothing more to say


@wa.on_callback_button(factory=Rate)
async def rated(_: WhatsApp, clb: types.CallbackButton[Rate]):
    db.rate(clb.data.conversation, clb.data.score)
    await clb.reply("Thank you for the feedback! 💚")


# ── Agents ────────────────────────────────────────────────────────────────────────────────────────


@wa.on_callback_button(is_agent, factory=Claim)
async def claim(_: WhatsApp, clb: types.CallbackButton[Claim]):
    conversation = db.get(clb.data.conversation)
    if conversation is None:
        return
    name = clb.from_user.name or "an agent"
    if not db.claim(conversation["id"], clb.from_user.bsuid, name):
        await clb.reply(
            f"#{conversation['id']} was already taken"
            + (
                f" by {conversation['agent_name']}."
                if conversation["agent_name"]
                else "."
            )
        )
        return
    recap = "\n".join(
        f"{'👤' if e['who'] == 'customer' else '🧑‍💼'} {e['text']}"
        for e in db.transcript(conversation["id"])
    )
    await clb.reply(
        f"✅ You have *#{conversation['id']} {conversation['name']}*.\n\n{recap}\n\n"
        "Reply to a message from them to answer. /close when you're done."
    )
    await wa.send_message(
        conversation["customer"],
        f"👋 {name} from {settings.business_name} support is here.",
    )


def find_conversation(msg: types.Message) -> sqlite3.Row | None:
    """Which customer does this agent message belong to? (1) the message they replied to, (2) `#12` in
    the text of a command, (3) their only open conversation."""
    if msg.reply_to_message:
        conversation_id = db.conversation_for_relay(msg.reply_to_message.id)
        if conversation_id:
            return db.get(conversation_id)
    for word in (msg.text or "").split():
        if word.startswith("#") and word[1:].isdigit():
            return db.get(int(word[1:]))
    mine = db.assigned_to(msg.from_user.bsuid)
    return mine[0] if len(mine) == 1 else None


@wa.on_message(is_agent & filters.command("queue"), priority=10)
async def queue(_: WhatsApp, msg: types.Message):
    rows = db.queued()
    await msg.reply(
        "\n".join(
            f"#{r['id']} {r['name']} — waiting {int((time.time() - r['opened']) // 60)} min"
            for r in rows
        )
        or "Nobody is waiting 🎉"
    )


@wa.on_message(is_agent & filters.command("mine"), priority=10)
async def mine(_: WhatsApp, msg: types.Message):
    rows = db.assigned_to(msg.from_user.bsuid)
    await msg.reply(
        "\n".join(f"#{r['id']} {r['name']}" for r in rows)
        or "You have no open conversations."
    )


@wa.on_message(is_agent & filters.command("close"), priority=10)
async def close(_: WhatsApp, msg: types.Message):
    conversation = find_conversation(msg)
    if conversation is None:
        await msg.reply("Which one? Reply to their message, or send `/close #12`.")
        return
    if not db.close(conversation["id"]):
        await msg.reply("That conversation is already closed.")
        return
    await msg.reply(f"✅ Closed #{conversation['id']}.")
    await wa.send_message(
        conversation["customer"],
        "Your conversation is closed. How did we do?",
        buttons=[
            types.Button(label, callback_data=Rate(conversation["id"], score))
            for label, score in (("😀 Great", 3), ("😐 OK", 2), ("🙁 Poor", 1))
        ],
    )


@wa.on_message(is_agent & filters.command("reopen"), priority=10)
async def reopen(_: WhatsApp, msg: types.Message):
    """After 24h of customer silence free-form messages are rejected; a template is the way back in."""
    conversation = find_conversation(msg)
    if conversation is None or conversation["status"] == "closed":
        await msg.reply("Reply to the customer's message, or send `/reopen #12`.")
        return
    try:
        await wa.send_template(
            to=conversation["customer"],
            name=settings.reopen_template,
            language=TemplateLanguage.ENGLISH_US,
            params=[
                BodyText.params(
                    name=conversation["name"], business=settings.business_name
                )
            ],
        )
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ Could not send the template: {e}")
        return
    await msg.reply(
        "📨 Template sent. When the customer answers, the chat continues here."
    )


@wa.on_message(is_agent & filters.command("help", "start"), priority=10)
async def help_(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "*Support desk*\n"
        "Tap 🙋 Claim on a new conversation. Then *reply* to the customer's messages to answer them.\n"
        "/queue — who is waiting\n/mine — your conversations\n"
        "/close — finish (reply to a message, or `/close #12`)\n"
        "/reopen — message a customer after the 24h window with a template"
    )


@wa.on_message(is_agent & ~filters.reaction, priority=1)
async def agent_to_customer(_: WhatsApp, msg: types.Message):
    conversation = find_conversation(msg)
    if conversation is None:
        await msg.reply(
            "I don't know which customer that's for. Reply to one of their messages."
        )
        return
    if conversation["status"] == "closed":
        await msg.reply("That conversation is closed.")
        return
    if not db.window_open(conversation):
        await msg.reply(
            "⏰ The customer wrote more than 24 hours ago, so WhatsApp won't deliver free-form "
            f"messages. Send `/reopen #{conversation['id']}` to message them with a template."
        )
        return
    try:
        if msg.type == types.MessageType.TEXT:
            await wa.send_message(conversation["customer"], msg.text or "")
        else:
            await msg.copy(to=conversation["customer"])
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ Not delivered: {e}")
        return
    db.log(conversation["id"], "agent", preview(msg))
    await msg.react("✅")


@wa.on_message_status(filters.failed)
async def delivery_failed(_: WhatsApp, status: types.MessageStatus):
    wa.logger.warning("message to %s failed: %s", status.from_user.bsuid, status.error)
