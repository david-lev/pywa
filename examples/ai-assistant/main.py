"""
AI Assistant — a WhatsApp customer-support bot backed by an LLM.

What makes this usable in production rather than a demo:

* **Memory that survives restarts** (SQLite) and is bounded (last N messages go to the model).
* **Grounded answers**: the model sees `knowledge.md` and can call tools (`lookup_order`, `escalate_to_human`);
  tools only ever see the asking customer's data.
* **Failure handling**: LLM down or slow -> a polite fallback, never silence; replies longer than
  WhatsApp's 4096-character limit are split; per-user rate limit; one answer at a time per customer so fast
  typists don't interleave replies.
* **Human handoff**: escalation notifies staff and mutes the bot for that customer until `/resume <id>`.
* Non-text messages get an honest answer instead of a crash or silence.

Run it with `pywa dev` (hot reload) or `pywa run`. See README.md.
"""

import asyncio
import collections
import os
import re
import time
import weakref

import assistant
import db
import llm
from config import settings

from pywa_async import WhatsApp, filters, types

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ.get("PYWA_VERIFY_TOKEN"),
    callback_url=os.environ.get("CALLBACK_URL"),
    app_id=os.environ.get("PYWA_APP_ID"),
)

is_staff = filters.from_users(settings.staff_id) if settings.staff_id else filters.false

# One conversation at a time per customer. Weak values: a lock disappears once nobody uses it.
_locks: weakref.WeakValueDictionary[str, asyncio.Lock] = weakref.WeakValueDictionary()
# Sliding-window rate limit, in memory (a restart resets it; use Redis if you run several processes).
_recent: dict[str, collections.deque[float]] = collections.defaultdict(
    collections.deque
)


def rate_limited(user: str) -> bool:
    now, window = time.monotonic(), _recent[user]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        return True
    window.append(now)
    return False


def whatsapp_format(text: str) -> str:
    """Models like markdown (`**bold**`, `# Title`); WhatsApp wants `*bold*`."""
    text = re.sub(r"\*\*(.+?)\*\*", r"*\1*", text)
    return re.sub(r"^#{1,6}\s*(.+)$", r"*\1*", text, flags=re.MULTILINE)


def chunks(text: str, size: int = 4000) -> list[str]:
    """Split on paragraph/line boundaries so no message exceeds WhatsApp's 4096 characters."""
    parts: list[str] = []
    while len(text) > size:
        cut = max(text.rfind("\n\n", 0, size), text.rfind("\n", 0, size))
        cut = cut if cut > size // 2 else size
        parts.append(text[:cut].strip())
        text = text[cut:].lstrip()
    return [*parts, text] if text else parts


# ── Staff ─────────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(is_staff & filters.command("resume"), priority=10)
async def resume(_: WhatsApp, msg: types.Message):
    """`/resume <customer id>`: give the conversation back to the assistant."""
    parts = (msg.text or "").split()
    if len(parts) != 2:
        await msg.reply("Usage: /resume <customer id>")
    elif db.resume(parts[1]):
        await msg.reply("✅ The assistant is back on for that customer.")
        await wa.send_message(
            parts[1], "You're back with our assistant 🤖 How can I help?"
        )
    else:
        await msg.reply("That customer isn't handed off.")


# ── Customers ─────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("reset"), priority=10)
async def reset(_: WhatsApp, msg: types.Message):
    db.forget(msg.from_user.bsuid)
    await msg.reply("🧹 Done — I've forgotten our previous conversation.")


@wa.on_message(filters.command("demo"), priority=10)
async def demo(_: WhatsApp, msg: types.Message):
    """DEMO_MODE=1 only: creates two sample orders for you, so you can ask "where is my order A1001?"."""
    if not settings.demo_mode:
        await msg.reply("Demo mode is off.")
        return
    db.seed_demo_orders(msg.from_user.bsuid)
    await msg.reply("Created sample orders A1001 and A1002 for you. Ask me about them!")


@wa.on_message(~filters.text)
async def not_text(_: WhatsApp, msg: types.Message):
    # Stickers, reactions and "message deleted" notices need no answer.
    if msg.type in (types.MessageType.STICKER, types.MessageType.REACTION):
        return
    await msg.reply(
        "I can only read text messages for now — could you type your question?"
    )


@wa.on_message(filters.text & ~filters.is_command)
async def answer(_: WhatsApp, msg: types.Message):
    user = msg.from_user.bsuid
    if db.is_handed_off(user):
        await msg.react(
            "👀"
        )  # a human has this conversation; the assistant stays out of it
        return
    if rate_limited(user):
        await msg.reply("You're sending messages very fast — give me a moment ⏳")
        return

    lock = _locks.get(user) or _locks.setdefault(user, asyncio.Lock())
    async with lock:
        await msg.indicate_typing()

        async def escalate(reason: str) -> None:
            db.hand_off(user, reason)
            if settings.staff_id:
                await wa.send_message(
                    settings.staff_id,
                    f"🙋 *{msg.from_user.name or user}* needs a human.\n"
                    f"Reason: {reason}\nCustomer id: `{user}`\n"
                    f"Reply to them, then send `/resume {user}` to give the chat back to the assistant.",
                )

        ctx = assistant.Context(
            user=user, name=msg.from_user.name or "", escalate=escalate
        )
        try:
            text = await assistant.respond(ctx, msg.text or "")
        except llm.LLMError as e:
            wa.logger.error("assistant failed for %s: %s", user, e)
            await msg.reply(
                "Sorry, I'm having trouble right now. Please try again in a minute."
            )
            return
        for part in chunks(whatsapp_format(text)):
            await msg.reply(part)


@wa.on_message_status(filters.failed)
async def delivery_failed(_: WhatsApp, status: types.MessageStatus):
    """A reply the API accepted but WhatsApp could not deliver (e.g. the 24h window closed)."""
    wa.logger.warning("reply to %s failed: %s", status.from_user.bsuid, status.error)
