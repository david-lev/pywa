# 🍕 Quick-Serve Restaurant Ordering Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [`pywa.types`](https://pywa.readthedocs.io/en/latest/content/types/) —
interactive keyboards (`SectionList`, `Button`, `URLButton`), typed callback data and trackers.

A restaurant ordering bot: browse a categorized menu, add items, adjust quantities in place, check
out, and get live "preparing → ready" updates — all without leaving WhatsApp.

## What it demonstrates

- `types.CallbackData` dataclasses (`OpenItem`, `Change`, `CartAction`) instead of hand-parsed
  `"cart:add:soup"` strings; handlers receive typed objects (`clb.data.item_id`) via `factory=`
- Filtering on typed fields (`filters.new(lambda _, clb: clb.data.op is op)`) — filters run *after*
  the factory converts the data
- `types.SectionList` / `Section` / `SectionRow` for the menu, `types.Button` for the cart, `types.URLButton` on checkout
- In-place cart editing (➕/➖) with `react()` feedback
- `tracker=OrderRef(...)` on a sent message: the same typed object comes back on its `MessageStatus`
  updates (`on_message_status(..., factory=OrderRef)`), so receipts map to orders with no message-ID bookkeeping
- Proactive status messages: a kitchen `/advance <order>` command pushes "preparing" / "ready" to the customer outside any customer-initiated handler
- An `on_message_status(filters.failed)` handler: some failures (e.g. the 24 h window closing) only arrive asynchronously

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added

## Setup

```bash
cd examples/02-order-bot
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env with your credentials
```

## Run

```bash
pywa dev
```

## Try it

1. Send `/menu` → a section list of categories/items appears.
2. Tap an item → its details (and photo, for mains) with "Add to cart" / "View cart".
3. Tap "Add to cart", then "One more" / "One less" to change the quantity.
4. `/cart` → review, then "Checkout" → confirmation with a "Track online" button.
5. Play the kitchen: `/advance 1001` (the order number from step 4) → you get "preparing"; again → "ready". `/status` lists your orders.
   By default anyone may `/advance`; set `KITCHEN_IDS` to restrict it.

## Notes

The menu and cart are kept in memory (`MENU`, `CARTS` dicts) for clarity — swap them for a real
catalog/database and persistent storage in production. For a larger catalog you may prefer pywa's
native WhatsApp Catalog support (`wa.send_catalog` / `wa.send_product`) instead of a hand-rolled menu.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 02-order-bot --async` to fetch
it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`) version instead.
