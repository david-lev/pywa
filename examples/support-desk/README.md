# 🎧 Support Desk

A shared WhatsApp inbox for your support team. Customers talk to **one** business number; your agents
answer from **their own WhatsApp** — no dashboard to build or log in to. The bot is the switchboard.

```
customer ──▶ bot ──▶ every agent  [🙋 Claim]      first to tap wins
customer ◀── bot ◀── that agent    (the agent just *replies* to the relayed message)
```

## What's in it

| Concern | How it is handled |
|---|---|
| Two agents claim at once | one atomic `UPDATE … WHERE status = 'queued'` — exactly one wins (`db.claim`) |
| One agent, several customers | replies are routed by WhatsApp's *reply-to*: every relayed message id is stored, so replying to a message answers *that* customer. With a single open conversation, no reply is needed |
| Photos, documents, voice notes, locations | copied to the agent as they are (`msg.copy`) and back |
| WhatsApp's 24-hour window | free text is refused after 24 h of customer silence, with a pointer to `/reopen`, which sends an approved **template** |
| Business hours | out-of-hours customers are told when you open; the message is still queued |
| Quality | CSAT buttons (😀 😐 🙁) after `/close`, stored per conversation |
| Restarts | everything is in SQLite (`data/desk.db`) |
| Bad deliveries | an agent gets *"❌ Not delivered: …"* instead of silent failure |

Agent commands: `/queue` · `/mine` · `/close [#id]` · `/reopen [#id]` · `/help`.

## Run it

```bash
cp .env.example .env        # AGENT_IDS is required: your team's numbers, e.g. 972501234567,972521234567
uv sync
uv run python setup_template.py     # once: creates the /reopen template (wait for approval)
uv run pywa dev
```

Meta delivers webhooks to a public **https** URL: expose port 8000 (ngrok / Cloudflare Tunnel) and set
`CALLBACK_URL`, or register it in *App Dashboard → WhatsApp → Configuration*.

```bash
docker compose up --build         # data lives in the `desk-data` volume
uv run pytest tests               # offline, no credentials
```

## Try it

1. From a customer phone, message the business number.
2. Every agent gets *"🆕 #1 Dana …"* with a **Claim** button. Tap it.
3. Reply to the relayed messages to answer; `/close` to finish and collect a rating.

## Make it yours

- **More agents / teams:** `AGENT_IDS` is the whole routing table. Add a `team` column and pick who is notified.
- **Reminders for waiting customers:** a background task over `db.queued()` (see `appointment-booking` for the pattern).
- **Not in the WhatsApp Business app?** Agents use their personal WhatsApp here — they only need to be in `AGENT_IDS`.
- **Many workers:** the state is in SQLite, so the bot is already safe to run twice; move SQLite to Postgres for several machines.

> AI-generated and reviewed by a maintainer. Read the code before putting it in front of customers.
