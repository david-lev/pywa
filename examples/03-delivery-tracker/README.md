# 📬 Delivery Status Notifier Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [`pywa` updates](https://pywa.readthedocs.io/en/latest/content/updates/) —
specifically `MessageStatus` (sent/delivered/read/failed) paired with callback buttons, so you
know exactly what happened to an outbound notification instead of firing it and hoping for the best.

## What it demonstrates

- A **typed tracker**: `send_message(..., tracker=OrderRef(order_id))` plus
  `on_message_status(..., factory=OrderRef)` hands every status handler the exact object back
- **Forward-only state**: statuses can be duplicated or arrive out of order, so `Order.advance()` only
  accepts progress (pending → sent → delivered → read)
- `filters.sent | filters.delivered | filters.read` in one handler, and `filters.failed_with(...)` for
  `errors.MessageUndeliverable` / `errors.ReEngagementMessage` (e.g. the 24 h window closed) with a
  generic `filters.failed` fallback
- Handling failures that are raised synchronously (`errors.WhatsAppError`) *and* ones that only arrive
  later as a failed status
- `CallbackData` + `factory=` for the "Confirm receipt" / "Report an issue" buttons

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added

## Setup

```bash
cd examples/03-delivery-tracker
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env with your credentials
```

## Run

```bash
pywa dev
```

## Try it

1. Send `/ship` (or `/ship A1234`) to the bot's number — this simulates your backend notifying you
   that an order shipped.
2. Send `/orders` a few times: the order moves ⏳ → ✔️ → ✔️✔️ → 🔵 as WhatsApp reports each stage.
3. Tap "✅ Confirm receipt" or "⚠️ Report an issue" on the notification (the latter alerts `STAFF_NUMBER`).
4. To see the failure path, set `STAFF_NUMBER` and notify a number that hasn't messaged you in the last
   24 h — WhatsApp reports the send as failed and `on_undeliverable` alerts the staff number.

## Notes

`ORDERS` is an in-memory dict for clarity — replace it with your real order-management system.
In production, `notify_shipment` would be triggered by your backend (a shipping webhook, a cron
job, etc.), not by a chat command; the `/ship` command here exists purely to make the example
self-contained and runnable without extra infrastructure.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 03-delivery-tracker --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
