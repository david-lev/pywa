"""
WhatsApp-Native Admin Console Bot
===================================
Feature focus: the `pywa.client.WhatsApp` business-management API — reading/updating your business
profile and commerce settings, and checking phone number health, all driven by chat commands from an
admin's own WhatsApp number. No separate admin dashboard required.

What makes this a console you could actually leave on:

* **Access control as a filter.** `is_admin` gates every command; everyone else gets one polite
  refusal. If `ADMIN_NUMBERS` is empty, *nobody* is an admin (fail closed).
* **Confirm before publishing.** Profile edits are public to every customer, so `/set` shows a preview
  and waits for ✅ / ❌ with `wait_for_click` (`ignore_updates=False`, so the admin can still run other
  commands while it waits).
* **Validated, table-driven fields** with the real limits, instead of one handler per field.
* **An audit trail** (`/audit`) of who changed what, and API errors reported instead of crashing.
* **Proactive alerts:** account violations / restrictions / bans are pushed to every admin the moment
  Meta sends the `account_update` webhook.
"""

import dataclasses
import datetime
import os
import re
from collections.abc import Callable

import dotenv

from pywa_async import WhatsApp, errors, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

ADMIN_IDS = tuple(
    n.strip() for n in os.getenv("ADMIN_NUMBERS", "").split(",") if n.strip()
)
is_admin = filters.from_users(*ADMIN_IDS) if ADMIN_IDS else filters.false  # fail closed

CONFIRM_TIMEOUT = 60  # seconds the admin has to confirm a change
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


# ── Editable profile fields ───────────────────────────────────────────────────────────────────────


@dataclasses.dataclass(frozen=True)
class Field:
    max_len: int
    validate: Callable[[str], str | None] | None = (
        None  # returns an error message, or None
    )


def _email(value: str) -> str | None:
    return None if EMAIL_RE.fullmatch(value) else "That's not a valid email address."


def _websites(value: str) -> str | None:
    urls = [u.strip() for u in value.split(",")]
    if len(urls) > 2:
        return "At most 2 websites (comma separated)."
    return (
        None
        if all(u.startswith(("http://", "https://")) for u in urls)
        else "Websites must start with http(s)://"
    )


FIELDS = {  # limits come from the WhatsApp Business Profile docs
    "about": Field(139),
    "description": Field(512),
    "address": Field(256),
    "email": Field(128, _email),
    "websites": Field(256 * 2 + 2, _websites),
}


async def apply_change(field: str, value: str) -> None:
    """The one place that talks to the profile API (explicit keywords keep it fully typed)."""
    match field:
        case "about":
            await wa.update_business_profile(about=value)
        case "description":
            await wa.update_business_profile(description=value)
        case "address":
            await wa.update_business_profile(address=value)
        case "email":
            await wa.update_business_profile(email=value)
        case "websites":
            await wa.update_business_profile(
                websites=[u.strip() for u in value.split(",")]
            )
        case _:
            raise ValueError(field)


@dataclasses.dataclass
class Change:
    at: datetime.datetime
    admin: str
    field: str
    old: str
    new: str


AUDIT: list[Change] = []  # in-memory; persist it if you need a real history


# ── Access control ────────────────────────────────────────────────────────────────────────────────


@wa.on_message(~is_admin)
async def deny_non_admins(_: WhatsApp, msg: types.Message):
    await msg.reply("This number is not authorized to use the admin console.")


# ── Commands (admin only) ─────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("help", "start", ignore_case=True) & is_admin)
async def help_(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "*Admin console*\n"
        "/profile — show the business profile\n"
        f"/set <{'|'.join(FIELDS)}> <value> — change a profile field (asks to confirm)\n"
        "/audit — recent changes made here\n"
        "/commerce — show commerce (catalog/cart) settings\n"
        "/cart on|off · /catalog on|off — toggle commerce settings\n"
        "/number_info — phone number health & quality rating"
    )


@wa.on_message(filters.command("profile", ignore_case=True) & is_admin)
async def show_profile(_: WhatsApp, msg: types.Message):
    await msg.indicate_typing()  # the Graph API call below can take a second
    try:
        profile = await wa.get_business_profile()
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ Couldn't load the profile: {e}")
        return
    await msg.reply(
        "*Business profile*\n"
        f"About: {profile.about or '—'}\n"
        f"Description: {profile.description or '—'}\n"
        f"Email: {profile.email or '—'}\n"
        f"Address: {profile.address or '—'}\n"
        f"Websites: {', '.join(profile.websites) if profile.websites else '—'}"
    )


@wa.on_message(filters.command("set", ignore_case=True) & is_admin)
async def set_field(_: WhatsApp, msg: types.Message):
    _cmd, field, value = ((msg.text or "").split(maxsplit=2) + ["", ""])[:3]
    field, value = field.lower(), value.strip()
    if field not in FIELDS or not value:
        await msg.reply(f"Usage: /set <{'|'.join(FIELDS)}> <value>")
        return
    spec = FIELDS[field]
    if len(value) > spec.max_len:
        await msg.reply(
            f"❌ Too long: {len(value)}/{spec.max_len} characters for *{field}*."
        )
        return
    if spec.validate and (error := spec.validate(value)):
        await msg.reply(f"❌ {error}")
        return

    try:
        current = getattr(await wa.get_business_profile(), field, None)
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ Couldn't load the profile: {e}")
        return
    old = ", ".join(current) if isinstance(current, tuple) else (current or "")

    sent = await msg.reply(
        f"*Preview* — this is public to every customer:\n\n*{field}*\n❌ {old or '—'}\n✅ {value}",
        buttons=[
            types.Button("✅ Publish", callback_data="set:yes"),
            types.Button("❌ Cancel", callback_data="set:no"),
        ],
    )
    try:
        click = await sent.wait_for_click(
            filters=filters.from_users(msg.from_user.bsuid),
            ignore_updates=False,  # other commands from this admin keep working while we wait
            timeout=CONFIRM_TIMEOUT,
        )
    except types.ListenerTimeout:
        await msg.reply("⌛ No answer — nothing was changed.")
        return
    if click.data != "set:yes":
        await click.reply("Cancelled — nothing was changed.")
        return
    try:
        await apply_change(field, value)
    except errors.WhatsAppError as e:
        await click.reply(f"❌ WhatsApp rejected the change: {e}")
        return
    AUDIT.append(
        Change(
            datetime.datetime.now(datetime.timezone.utc),
            msg.from_user.bsuid,
            field,
            old,
            value,
        )
    )
    await click.reply(f"✅ Updated *{field}*.")


@wa.on_message(filters.command("audit", ignore_case=True) & is_admin)
async def audit(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "\n".join(
            f"{c.at:%Y-%m-%d %H:%M} · {c.admin} · *{c.field}*: {c.old[:30] or '—'} → {c.new[:30]}"
            for c in AUDIT[-10:]
        )
        or "No changes made through this console yet."
    )


@wa.on_message(filters.command("commerce", ignore_case=True) & is_admin)
async def show_commerce(_: WhatsApp, msg: types.Message):
    settings = await wa.get_commerce_settings()
    await msg.reply(
        "*Commerce settings*\n"
        f"Catalog visible: {settings.is_catalog_visible}\n"
        f"Cart enabled: {settings.is_cart_enabled}"
    )


@wa.on_message(filters.regex(r"(?i)^/(cart|catalog)\s+(on|off)$") & is_admin)
async def toggle_commerce(_: WhatsApp, msg: types.Message):
    setting, value = (msg.text or "").lstrip("/").lower().split()
    enabled = value == "on"
    try:
        if setting == "cart":
            await wa.update_commerce_settings(is_cart_enabled=enabled)
        else:
            await wa.update_commerce_settings(is_catalog_visible=enabled)
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ WhatsApp rejected the change: {e}")
        return
    await msg.reply(
        f"✅ {setting.capitalize()} is now {'enabled' if enabled else 'disabled'}."
    )


@wa.on_message(filters.command("number_info", ignore_case=True) & is_admin)
async def number_info(_: WhatsApp, msg: types.Message):
    number = await wa.get_business_phone_number()
    await msg.reply(
        "*Phone number health*\n"
        f"Display number: {number.display_phone_number}\n"
        f"Verified name: {number.verified_name}\n"
        f"Status: {number.status}\n"
        f"Quality rating: {number.quality_rating}"
    )


# ── Proactive alerts ──────────────────────────────────────────────────────────────────────────────


@wa.on_account_update(
    filters.account_violation | filters.account_restriction | filters.account_disabled
)
async def alert_admins(_: WhatsApp, update: types.AccountUpdate):
    """Policy problems need a human *now* — push them to every admin instead of waiting for a poll."""
    for admin in ADMIN_IDS:
        await wa.send_message(
            admin,
            f"🚨 WhatsApp account alert: *{update.event.value}*. Check WhatsApp Manager.",
        )


# Run with: pywa dev
