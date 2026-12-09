"""
Multi-Channel Helpdesk Ticket Bot
===================================
Feature focus: `pywa` handlers — how several handlers for one update type cooperate, and how to
organise a bot of any real size into modules.

* Handlers live in `handlers/*.py` instead of one giant `main.py`.
  Handlers are declared with class-level decorators, `@WhatsApp.on_message(...)`, so a module needs
  no reference to the client; each callback receives it as its first argument. This file only passes
  the modules via `handlers_modules=[...]`.
* `priority=`: audit (100) → maintenance (50) → commands (10) → relay (5) → fallback (0). The first
  matching handler wins, unless it opts out of that with `msg.continue_handling()`.
* `continue_handling()` + `shared_data`: `handlers/audit.py` acts as middleware — it logs and looks up
  the customer's open ticket, shares it with later handlers, and lets them run.
* `stop_handling()`: the maintenance handler answers and prevents everything after it.
* A filter that reads runtime state: staff toggle maintenance mode with `/maintenance on|off`.
* `factory=`: typed `CallbackData` on the claim/close/rating buttons.
"""

import os

import dotenv
from handlers import audit, customer, staff

from pywa_async import WhatsApp

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
    # Registration order is irrelevant: `priority=` decides which handler runs first.
    handlers_modules=[audit, staff, customer],
)

# Run with: pywa dev
