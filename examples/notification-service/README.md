# 🔔 Notification Service

Send WhatsApp notifications from **any** backend with one HTTP call — order shipped, payment failed,
appointment tomorrow. Your Django, Rails, Node or PHP app never touches WhatsApp; it POSTs to this service.

```
your backend ── POST /notifications ──▶ this service ──▶ WhatsApp ──▶ customer
                                              ▲                          │
                                              └─ sent / delivered / read / failed ─┘
```

```bash
curl -X POST localhost:8000/notifications -H "X-API-Key: $NOTIFY_API_KEY" -H "content-type: application/json" -d '{
  "template": "order_shipped", "to": "+972501234567",
  "params": {"name": "Dana", "order_id": "A1001", "tracking_url": "https://example.com/t/A1001"},
  "idempotency_key": "order-A1001-shipped"
}'
# 202 {"id": "…", "status": "accepted", "message_id": "wamid.…", …}
```

## What's in it

| Concern | How it is handled |
|---|---|
| Your backend retries | the same `idempotency_key` returns the original notification and **never sends twice** |
| Where is my message? | `GET /notifications/{id}`: `accepted → sent → delivered → read` (forward-only: statuses arrive out of order) or `failed` with WhatsApp's error code |
| Transient failures | rate limits, WhatsApp outages and network errors are retried with exponential backoff (up to `MAX_ATTEMPTS`); permanent ones (`131026` undeliverable…) fail immediately with a 502 |
| Opt-out | a customer who replies STOP, or uses WhatsApp's own "stop promotions", is never messaged again until START. Your API answers `409` |
| Only approved templates | the catalog (`catalog.py`) is validated on every request, and `setup_templates.py` creates the same templates on WhatsApp |
| Security | `X-API-Key` on every route (constant-time compare); the service refuses to start without a strong key; webhooks are signature-checked |
| Monitoring | `GET /stats` (counts by status), `GET /health` |
| Restarts | the outbox is SQLite; retries survive restarts |

## Run it

```bash
cp .env.example .env                  # NOTIFY_API_KEY: openssl rand -hex 24
uv sync
uv run python setup_templates.py      # once; wait for Meta's approval
uv run uvicorn main:app --port 8000
```

Register `https://<your-public-url>/webhook` as the webhook (verify token = `PYWA_VERIFY_TOKEN`) —
that's where delivery statuses and STOP replies arrive.

```bash
docker compose up --build        # data lives in the `notify-data` volume
uv run pytest tests              # offline: idempotency, retries, statuses, opt-out
```

## Make it yours

- **Your templates:** add a `Spec` to `catalog.py`, run `setup_templates.py`.
- **Authentication codes, media headers, buttons:** extend `attempt()` to build the other template components.
- **Call it from your app:** it is one `httpx.post`. Treat `409` (opted out) as "don't notify", `502` as "tell the user it failed", `5xx`/timeouts as "retry with the same idempotency key".
- **Higher volume:** run several workers — retries are claimed atomically — and move SQLite to Postgres.

> AI-generated and reviewed by a maintainer. Read the code before sending real customer data through it.
