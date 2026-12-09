# pywa examples

> 🤖 **AI-generated.** Every project, README, and the manifest in this directory were written by an AI
> coding assistant, then reviewed by a maintainer. Read the code before you run it or put it in front of customers.

Two kinds of examples, for two different needs:

| | **Starters** | **Recipes** |
|---|---|---|
| For | projects you can take, configure and run for real | learning one pywa feature at a time |
| State | SQLite on disk — survives restarts and redeploys | in memory — resets on restart |
| Quality bar | tests, `Dockerfile` + `compose.yml`, input validation, failure handling, races handled in the database | a single readable `main.py` |
| Style | async only | async (a sync version is generated on download) |

## ⭐ Starters

| Starter | What it is |
|---|---|
| [🤖 ai-assistant](ai-assistant) | A customer-support assistant on any OpenAI-compatible LLM: memory, tool calling scoped to the customer, rate limits, fallbacks, human handoff |
| [🎧 support-desk](support-desk) | A shared inbox: customers write to one number, agents answer from their own WhatsApp. Claiming, reply routing, media relay, the 24-hour window, CSAT |
| [📅 appointment-booking](appointment-booking) | Book, remind and cancel in WhatsApp: a dynamic Flow with real availability, double booking impossible, template reminders |
| [🔔 notification-service](notification-service) | An HTTP API any backend can call to send approved templates: idempotency, outbox, retries, delivery tracking, opt-out |
| [📣 campaigns](campaigns) | Broadcasts done responsibly: consent-only imports, frozen audiences, paced and resumable sends, reports, every opt-out honored |

## 📖 Recipes

Each one is built around a single core pywa feature.

| # | Recipe | Feature focus |
|---|-----|----------------|
| [01](01-message-router) | 🧭 Smart Support Router Bot | [`filters`](https://pywa.readthedocs.io/en/latest/content/filters/) |
| [02](02-order-bot) | 🍕 Quick-Serve Restaurant Ordering Bot | [`types`](https://pywa.readthedocs.io/en/latest/content/types/) (keyboards & media) |
| [03](03-delivery-tracker) | 📬 Delivery Status Notifier Bot | [`updates`](https://pywa.readthedocs.io/en/latest/content/updates/) (message status) |
| [04](04-otp-verification) | 🔐 Account Verification (OTP) Bot | [`templates`](https://pywa.readthedocs.io/en/latest/content/templates/) |
| [05](05-loan-application-flow) | 🏦 Loan Application Flow Bot | [`flows`](https://pywa.readthedocs.io/en/latest/content/flows/) |
| [06](06-onboarding-survey) | 🧑‍🚀 New Customer Onboarding Survey Bot | [`listeners`](https://pywa.readthedocs.io/en/latest/content/listeners/) |
| [07](07-helpdesk-ticket-bot) | 🎫 Multi-Channel Helpdesk Ticket Bot | [`handlers`](https://pywa.readthedocs.io/en/latest/content/handlers/) |
| [08](08-business-profile-manager) | 🛠️ WhatsApp-Native Admin Console Bot | [`client`](https://pywa.readthedocs.io/en/latest/content/client/) (business profile) |
| [09](09-call-center-bot) | 📞 Voice Call-Back Bot | [`calls`](https://pywa.readthedocs.io/en/latest/content/calls/) — *API shape only: it answers with a placeholder SDP, so no audio flows* |
| [10](10-community-group-manager) | 👥 Community Group Concierge Bot | [`groups`](https://pywa.readthedocs.io/en/latest/content/groups/) |
| [11](11-media-inbox-bot) | 📥 Media Inbox Bot | `types` (media download/upload) |
| [12](12-existing-app-integration) | 🧩 Existing FastAPI App Integration | `client` (`server=` an app you own) |

Not sure where to start? Pick the starter closest to your idea, run it, then read the recipe that
teaches the feature you want to change.

## Getting one locally

Clone the repo and `cd` into any directory, or use the `pywa` CLI to fetch just one:

```bash
pip install pywa   # the `pywa` CLI ships with the base package

pywa new examples                        # list everything
pywa new examples ai-assistant           # a starter (always async) into ./ai-assistant
pywa new examples 01-message-router      # a recipe, as synchronous code, into ./01-message-router
pywa new examples 01-message-router --async -o ./my-bot
```

Recipes are written with `pywa_async`; the CLI converts them to synchronous `pywa` code unless you pass
`--async`. Starters use async libraries and `asyncio`, so they are always downloaded as async.

## Running a starter

```bash
cd ai-assistant
cp .env.example .env     # fill in the credentials (every starter documents its own variables)
uv sync && uv run pytest tests    # offline, no credentials needed
uv run pywa dev                   # or: docker compose up --build
```

Starters that need extra one-time setup (a Flow, templates) have a `setup*.py` script; their READMEs list the steps.

## Running a recipe

```bash
cd 01-message-router
uv sync && source .venv/bin/activate
cp .env.example .env   # fill in your credentials
pywa dev
```

## Deploying to Pywa Cloud

Recipes 01–11 and the starters `ai-assistant`, `support-desk` and `campaigns` run on [Pywa Cloud](https://pywa.cloud)
with `pywa deploy`: they read their credentials from the `PYWA_*` variables Pywa Cloud provides. Things to know:

- **Recipes keep state in memory.** The dicts in 02, 03, 04, 05, 06, 07, 08, 09 and 11 reset on every deploy and
  restart. The starters use SQLite: point `DB_PATH` at storage that persists, or move them to Postgres.
- **The code folder is read-only**, apart from a small scratch space (recipe 11 uses the temp dir).
- **`appointment-booking`, `notification-service` and recipe 12 do not work there**: they pass `server=` (their own
  FastAPI app), which `pywa run` rejects. Run them with `uvicorn` or Docker anywhere that serves public https.
