# 🎫 Multi-Channel Helpdesk Ticket Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [`pywa` handlers](https://pywa.readthedocs.io/en/latest/content/handlers/) —
how several handlers cooperate, and how to organise a bot into modules.

Customers open tickets with `/ticket <description>`; staff get a notification with **Claim** /
**Close** buttons, chat with the customer through the bot, and the customer rates the service
afterwards. The interesting part is how the handlers are wired together.

## Layout

```
main.py             # creates the client, loads the handler modules
config.py           # env settings + shared filters (`is_staff`)
store.py            # tickets + typed CallbackData (TicketAction, Rating)
handlers/audit.py     # priority 100: middleware that logs, enriches, then continues
handlers/staff.py     # claim/close buttons, /tickets, /say, /maintenance on|off
handlers/customer.py  # /ticket, relay to the agent, rating, fallback
```

## What it demonstrates

- Handlers split across modules, each with a `register(wa)` function, so `main.py` stays tiny
  (with the sync client you can use `handlers_modules=[...]` and class-level decorators instead)
- `priority=`: audit (100) → maintenance (50) → commands (10) → relay (5) → fallback (0)
- **Middleware pattern**: `audit_and_enrich` runs first, looks up the customer's open ticket, puts it in
  `msg.shared_data`, and calls `msg.continue_handling()` so the real handler still runs
- `msg.stop_handling()` in the maintenance handler so no other handler answers
- A filter that reads runtime state: staff toggle maintenance mode with `/maintenance on|off`, no handler juggling
- `types.CallbackData` + `factory=` for the claim/close buttons and the 1-5 rating list
- `on_edited_message` / `on_deleted_message` alongside `on_message`

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added
- Two WhatsApp numbers to try it (one acts as staff, one as the customer)

## Setup

```bash
cd examples/07-helpdesk-ticket-bot
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env: set STAFF_IDS to the number of your "agent" phone
```

## Run

```bash
pywa dev
```

## Try it

1. From the customer phone: `/ticket My printer isn't working` → ticket confirmation; the staff phone gets a notification with buttons.
2. Staff taps **Claim** → the customer is told an agent picked it up.
3. Customer sends more text → it is added to the ticket and forwarded to the agent. Agent answers with `/say T0001 <text>`.
4. Staff: `/tickets` lists the queue; `/maintenance on` makes customers get a maintenance notice, `/maintenance off` restores normal handling.
5. Staff taps **Close** → the customer gets a 1-5 star list to rate the service.
6. Edit or delete a message you sent → watch the terminal for the audit lines.

## Notes

Tickets are an in-memory `TicketStore` for clarity — replace it with a real database or ticketing
system. `continue_handling()` and `stop_handling()` work by raising, so nothing after them runs and a
bare `except Exception` around them would swallow them.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 07-helpdesk-ticket-bot --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
