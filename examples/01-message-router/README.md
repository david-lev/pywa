# 🧭 Smart Support Router Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [`pywa.filters`](https://pywa.readthedocs.io/en/latest/content/filters/) —
composable conditions that decide which updates a handler receives.

A support bot whose routing lives almost entirely in filters: a denylist, business-hours-aware
escalation, order-number lookup, keyword FAQs, per-type media handling, a nearest-store finder from a
shared location, and a catch-all fallback.

## What it demonstrates

- **Priority tiers** (`priority=`): the first matching handler wins, so the denylist is a single
  high-priority handler that swallows the update instead of `& ~is_blocked` on every route
- Combining filters with `&`, `|`, and `~` (`is_open & filters.command(...)`, `filters.image | filters.video`)
- **Custom filters** with `@filters.new`, including `has_order_number`, which *captures* the regex
  match into `msg.shared_data` so the handler never parses the text twice
- Built-ins beyond text: `filters.document & filters.extensions(".pdf")`, `filters.audio`,
  `filters.sticker | filters.reaction | filters.forwarded`, `filters.unsupported`,
  `filters.location_in_radius`
- **Data-driven routes**: FAQs and stores are plain tables turned into handlers by
  small functions that call `wa.on_message(...)(callback)` in a loop

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added ([Get Started guide](https://pywa.readthedocs.io/en/latest/content/getting-started/))
- Your Phone Number ID, temporary/permanent token, App ID and App secret

## Setup

```bash
cd examples/01-message-router
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env with your credentials
```

## Run

```bash
pywa dev
```

`pywa dev` starts a local server with hot-reload. Meta must be able to reach your webhook, so expose
the server with a public HTTPS tunnel (e.g. ngrok or cloudflared), point your Meta App's
webhook to that URL and subscribe to the `messages` field.

## Try it

Send the bot a message on WhatsApp (commands need the `/` prefix):

- `/start` → greeting
- `what's your shipping policy?` / `I want a refund` → FAQ match
- `where is AB123456?` → order lookup (the number is captured by the filter)
- `/human` → forwarded to `SUPPORT_AGENT_NUMBER` during `OPEN_HOURS` (UTC), a "we're closed" note otherwise
- share your **location** → nearest store, or a nationwide-shipping note when none is within 3 km
- send a photo, a PDF or a voice note → a different reply for each
- anything else → fallback message

Add your own BSUID to `BLOCKED_BSUIDS` to see the bot go silent.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 01-message-router --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
