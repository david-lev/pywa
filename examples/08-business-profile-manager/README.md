# 🛠️ WhatsApp-Native Admin Console Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** the [`WhatsApp` client](https://pywa.readthedocs.io/en/latest/content/client/)'s
business-management API — reading/updating your business profile and commerce settings, and
checking phone number health, all from chat commands. No separate admin dashboard required.

## What it demonstrates

- `wa.get_business_profile()` / `wa.update_business_profile(...)`, driven by a **table of editable fields**
  with the real length limits and validators
- **Confirm before publishing**: `/set` previews the change and waits for ✅ / ❌ with
  `sent.wait_for_click(..., ignore_updates=False)`, so other commands keep working while it waits
- `wa.get_commerce_settings()` / `wa.update_commerce_settings(...)` and `wa.get_business_phone_number()`
- Access control with an `is_admin` filter built from `filters.from_users(...)` — and it **fails closed**
  when `ADMIN_NUMBERS` is empty
- An audit trail (`/audit`) and `errors.WhatsAppError` handling around every API call
- **Proactive alerts**: `@wa.on_account_update(...)` pushes policy violations, restrictions and bans to every admin

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added

## Setup

```bash
cd examples/08-business-profile-manager
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env — set ADMIN_NUMBERS to your own WhatsApp ID!
```

## Run

```bash
pywa dev
```

## Try it

From an `ADMIN_NUMBERS` number, send `/help` to see the command list, then try:

- `/profile` — view the current business profile
- `/set about We build great coffee ☕` — see a preview, then tap ✅ Publish (or ❌ Cancel)
- `/set email nope` / a too-long `/set about …` — rejected with the reason, nothing is sent to WhatsApp
- `/audit` — what was changed through this console
- `/commerce`, `/cart on`, `/catalog off` — commerce settings
- `/number_info` — phone number status and quality rating

From any other number, every command is met with "not authorized".

## Notes

This bot doesn't persist any state of its own — every command reads/writes directly against the
Graph API, so `/profile` and `/commerce` always reflect what's live on your account.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 08-business-profile-manager --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
