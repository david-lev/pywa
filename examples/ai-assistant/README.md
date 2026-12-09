# 🤖 AI Assistant

A WhatsApp customer-support assistant backed by an LLM — the most common thing people build with pywa,
done the way you would run it for real customers.

**Starter, not a toy:** conversations are stored in SQLite and survive restarts, the model only sees
what it should, failures degrade gracefully, and the project ships with tests, a `Dockerfile` and a
`compose.yml`.

## What's in it

| Concern | How it is handled | Where |
|---|---|---|
| Memory | Last `HISTORY_TURNS` messages per customer in SQLite; `/reset` forgets them | `db.py` |
| Grounding | `knowledge.md` goes in the system prompt; the model is told to answer only from it | `assistant.py` |
| Tools | `lookup_order` (scoped to the asking customer — a customer can never read someone else's order) and `escalate_to_human` | `assistant.py` |
| Any model | One `httpx` call to any OpenAI-compatible `/chat/completions`: OpenAI, OpenRouter, Ollama, vLLM, LiteLLM | `llm.py` |
| LLM outage | One retry, then *"Sorry, I'm having trouble"* — never silence | `main.py`, `llm.py` |
| Human handoff | Staff gets a WhatsApp message with the customer id; the bot goes quiet for that customer until `/resume <id>` | `main.py` |
| Abuse / cost | Sliding-window rate limit per customer; one in-flight answer per customer | `main.py` |
| WhatsApp limits | Replies split below 4096 chars; `**bold**` → `*bold*`; voice notes and images get an honest answer | `main.py` |
| Duplicates | pywa skips redelivered webhooks for you (`skip_duplicate_updates`) | built in |

## Run it

```bash
cp .env.example .env     # fill in the WhatsApp credentials and LLM_API_KEY
uv sync
uv run pywa dev          # or: uv run pywa run
```

Meta delivers webhooks to a public **https** URL: expose port 8000 (ngrok / Cloudflare Tunnel) and set it
as `CALLBACK_URL`, or register it by hand under *App Dashboard → WhatsApp → Configuration*.

With Docker:

```bash
docker compose up --build        # the database lives in the `bot-data` volume
```

Run the tests (no network, no credentials):

```bash
uv run pytest tests
```

## Try it

Set `DEMO_MODE=1`, then message the bot:

1. `/demo` — creates sample orders `A1001` and `A1002` for you
2. *"Where is my order A1001?"* — the model calls `lookup_order`
3. *"What is your return policy?"* — answered from `knowledge.md`
4. *"I want to talk to a person"* — staff (`STAFF_ID`) is notified; the bot goes quiet for you
5. As staff: `/resume <customer id>`

## Make it yours

- **Knowledge:** edit `knowledge.md`. Past a few thousand words, switch to retrieval (embed + search) inside `assistant.knowledge()`.
- **Your data:** replace `db.find_order` with a call to your order system. Add tools in `assistant.TOOLS` / `run_tool`.
- **Voice notes / images:** download with `msg.download_media()`, transcribe or describe, then feed the text to `assistant.respond`.
- **More than one process:** the rate limiter and the per-customer lock are in memory. Move them to Redis, and SQLite to Postgres, before running `--workers > 1`.
- **After 24 hours:** the assistant only *replies*, which is always inside WhatsApp's customer-service window. To write first, use an approved template (see `notification-service`).

> This project is AI-generated and reviewed by a maintainer. Read the code before putting it in front of customers.
