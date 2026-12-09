"""
Account Verification (OTP) Bot
================================
Feature focus: `pywa` message templates — sending a pre-approved *authentication* template to
deliver a one-time password, then verifying the user's reply.

What makes this safe enough to copy:

* The code comes from `secrets` (not `random`) and is compared with `hmac.compare_digest`.
* A code expires (matching the template's footer), allows a few attempts, and can't be re-requested
  in a tight loop (resend cooldown) — the three things an OTP flow needs against guessing and abuse.
* The wait for the user's answer is one listener loop (`wait_for_reply`) with a timeout and `/cancel`.
* A protected command is gated with a plain *filter* (`is_verified`), not an `if` in the handler.
* Sends can fail (`errors.WhatsAppError`: template not approved yet, number can't receive it); the
  user hears about it instead of waiting for a code that will never come.

Run `setup_template.py` once (and wait for Meta's approval) before starting this bot.
"""

import hmac
import os
import secrets
import time

import dotenv

from pywa_async import WhatsApp, errors, filters, types
from pywa_async.types import TemplateStatusUpdate
from pywa_async.types.templates import (
    AuthenticationBody,
    CopyCodeOTPButton,
    TemplateLanguage,
    TemplateStatus,
)

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
    waba_id=os.environ["PYWA_WABA_ID"],
)

TEMPLATE_NAME = os.getenv("OTP_TEMPLATE_NAME", "account_verification_code")
CODE_TTL = (
    10 * 60
)  # seconds; keep in sync with `code_expiration_minutes` in setup_template.py
MAX_ATTEMPTS = 3
RESEND_COOLDOWN = 60  # seconds before the same user may ask for another code

VERIFIED_USERS: set[str] = set()  # bsuid. Swap for a real user store in production.
LAST_SENT: dict[
    str, float
] = {}  # bsuid -> monotonic time of the last code, for the cooldown

is_verified = filters.new(
    lambda _, msg: msg.from_user.bsuid in VERIFIED_USERS, name="is_verified"
)
CANCEL = filters.matches("/cancel", ignore_case=True)


@wa.on_message(filters.command("verify", ignore_case=True))
async def verify(_: WhatsApp, msg: types.Message):
    user = msg.from_user.bsuid
    if user in VERIFIED_USERS:
        await msg.reply("You're already verified ✅")
        return
    if (wait := LAST_SENT.get(user, 0) + RESEND_COOLDOWN - time.monotonic()) > 0:
        await msg.reply(
            f"⏳ Please wait {int(wait) + 1}s before asking for a new code."
        )
        return

    code = f"{secrets.randbelow(1_000_000):06d}"
    try:
        sent = await wa.send_template(
            to=user,
            name=TEMPLATE_NAME,
            language=TemplateLanguage.ENGLISH_US,
            params=[
                AuthenticationBody.params(otp=code),
                CopyCodeOTPButton.params(otp=code),
            ],
        )
    except errors.WhatsAppError as e:
        wa.logger.error("couldn't send the OTP template: %s", e)
        await msg.reply(
            "😕 I couldn't send you a code right now. Please try again later."
        )
        return
    LAST_SENT[user] = time.monotonic()
    expires = time.monotonic() + CODE_TTL

    try:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            # `filters=~CANCEL`: a listener checks `filters` before `cancelers`, so without this
            # "/cancel" would be accepted as a (wrong) code instead of cancelling. Other commands
            # (like a repeated "/verify") are skipped too, so they don't burn an attempt.
            reply = await sent.wait_for_reply(
                filters=filters.text & ~CANCEL & ~filters.is_command,
                cancelers=CANCEL,
                timeout=CODE_TTL,
            )
            if time.monotonic() > expires:
                await reply.reply(
                    "⌛ That code expired. Send /verify to get a new one."
                )
                return
            if hmac.compare_digest(
                (reply.text or "").strip(), code
            ):  # constant-time compare
                VERIFIED_USERS.add(user)
                await reply.react("✅")
                await reply.reply("You're verified! Welcome aboard 🎉 Try /account.")
                return
            left = MAX_ATTEMPTS - attempt
            if left:
                sent = await reply.reply(
                    f"❌ That code doesn't match. {left} attempt(s) left."
                )
        await msg.reply("🔒 Too many wrong codes. Send /verify to get a new one.")
    except types.ListenerTimeout:
        await msg.reply("⌛ Verification timed out. Send /verify to get a new code.")
    except types.ListenerCanceled:
        await msg.reply("Verification canceled.")


@wa.on_message(is_verified & filters.command("account", ignore_case=True))
async def account(_: WhatsApp, msg: types.Message):
    """Only reachable for verified users — the gate is the filter, not code in the handler."""
    await msg.reply("🔓 Here's your account area. (Put the protected feature here.)")


@wa.on_message(~is_verified & filters.command("account", ignore_case=True))
async def account_locked(_: WhatsApp, msg: types.Message):
    await msg.reply("🔒 Please verify first: send /verify.")


@wa.on_template_status_update
async def on_template_status(_: WhatsApp, update: TemplateStatusUpdate):
    if update.new_status == TemplateStatus.APPROVED:
        wa.logger.info(
            "Template %s approved — the bot can now send OTPs!", update.template_id
        )
    elif update.new_status == TemplateStatus.REJECTED:
        wa.logger.warning("Template %s rejected: %s", update.template_id, update.reason)


# Run with: pywa dev
