# 🧩 Existing FastAPI App Integration

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** the [`WhatsApp` client](https://pywa.readthedocs.io/en/latest/content/client/)'s
`server=` parameter — attaching pywa's webhook to an app you already own, instead of letting pywa
create and manage its own server.

Every other example in this gallery lets pywa create its own server (run via `pywa dev`/`pywa run`).
This one is the opposite: `app = FastAPI(...)` is created *first*, with its own unrelated routes
(`/`, `/health`), and pywa is handed that app via `server=app` — exactly what you'd do if your
WhatsApp bot is one feature bolted onto an existing product API.

## What it demonstrates

- `WhatsApp(server=app, ...)` — attach to an existing Flask/FastAPI app instead of a pywa-managed one
- `webhook_endpoint="/webhook/whatsapp"` — required here, since the app already uses `/` for its
  own route and pywa's default webhook path is also `/`
- `verify_token` + `app_secret`: pywa answers Meta's verification handshake and rejects any webhook
  with a bad signature, on *your* app's route
- **Two-way integration**: your own REST route (`POST /orders/{id}/ship`, protected by an API key) sends
  a WhatsApp message through the same `wa` client, and a button tap in WhatsApp updates the same order
  your REST routes read — one process, one data model
- WhatsApp errors mapped to a proper HTTP `502` instead of a `500`
- Why `pywa dev`/`pywa run` refuse to run this file (see below) and what to use instead

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added

## Setup

```bash
cd examples/12-existing-app-integration
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env with your credentials
```

## Run

```bash
fastapi dev main.py
```

**Not `pywa dev`/`pywa run`.** Those commands exist to run a server *for* you — they explicitly
refuse to start if the `WhatsApp` instance was already given a `server=`, since in that case the
app's lifecycle isn't pywa's to manage. When you own the app, you run it the same way you'd run
any other FastAPI/Flask app (`fastapi dev`/`fastapi run`, `uvicorn main:app`, `flask run`, a
production ASGI/WSGI server, etc.).

## Pywa Cloud

Not compatible. Pywa Cloud runs your bot with `pywa run`, which refuses a client created with `server=`. Use any
other example, or run this one on your own host.

## Try it

Set `PRODUCT_API_KEY`, `PYWA_VERIFY_TOKEN` and `DEMO_CUSTOMER_PHONE` (your own WhatsApp number) in `.env`, then:

- `curl http://localhost:8000/health` → your own route, unrelated to WhatsApp, works as normal.
- `curl -X POST http://localhost:8000/orders/1001/ship -H "X-API-Key: $PRODUCT_API_KEY"` → your product API
  sends you a WhatsApp message with a "Got it" button. Tap it, then `curl` `GET /orders/1001` (same header):
  the status is now `delivered`.
- Send `/order 1001` on WhatsApp → the bot reads the same order data.
- Register `https://<your-host>/webhook/whatsapp` as the webhook in the Meta dashboard, with your `PYWA_VERIFY_TOKEN`.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 12-existing-app-integration --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead (swap `fastapi dev` for `flask --app main run` if you also switch `server=` to a
Flask app — both are supported).
