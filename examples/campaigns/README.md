# 📣 Campaigns

WhatsApp broadcasts done responsibly: import contacts **with consent**, freeze an audience, send paced and
resumable, read a delivery report — and honor every opt-out. Marketing on WhatsApp lives or dies by
consent and quality rating; this starter makes the safe path the easy one.

```bash
uv run python campaigns.py import contacts.csv                       # phone,name,consent — only consent=yes is imported
uv run python campaigns.py create --name "Black Friday" --template weekly_deals --param headline="20% off mugs"
uv run python campaigns.py send 1 --dry-run                          # how many would be sent, how many skipped
uv run python campaigns.py send 1                                    # paced; Ctrl+C is safe, run it again to continue
uv run python campaigns.py report 1
```

## What's in it

| Concern | How it is handled |
|---|---|
| Consent | rows without `consent=yes` are never imported; the customer's own STOP / "stop promotions" always beats an import (`kept-opted-out`) |
| Opt-out during a run | checked again right before each send — someone who unsubscribed 5 minutes ago is skipped |
| Safe to stop and re-run | the audience is frozen into one `deliveries` row per contact; each row is claimed with an atomic `UPDATE` before sending, so nobody is messaged twice |
| WhatsApp limits | `--rate` messages/second; on repeated throttling the run stops cleanly with the rest still `pending` (resume later) instead of burning through errors |
| One bad number | fails alone with its WhatsApp error code; shows up in the report grouped by code |
| Reports | `sent → delivered → read` per contact from the webhook (forward-only), delivery and read rates |
| Restarts | SQLite, shared by the CLI and the webhook server |

Two processes, one database:

- **`main.py`** — the webhook server (`uv run pywa run`): delivery statuses, STOP/START replies, WhatsApp's marketing preferences. It must be running to track results and capture opt-outs.
- **`campaigns.py`** — the operator's CLI for importing, creating and sending.

## Run it

```bash
cp .env.example .env
uv sync
uv run python setup_template.py           # once: creates the `weekly_deals` marketing template (wait for approval)
uv run pywa dev                           # webhook server; register its public URL in the Meta dashboard
```

```bash
docker compose up --build -d              # the webhook server
docker compose exec bot python campaigns.py send 1
uv run pytest tests                       # offline: consent, resume, throttling, opt-outs
```

## Make it yours

- **Segments:** add a `tags` column to `contacts` and filter in `db.create_campaign`.
- **Images / buttons in the template:** build the extra components in `sender.one` (see `notification-service` for the template catalog pattern).
- **Scheduling:** run `campaigns.py send N` from cron at the time you want — it is idempotent.
- **Marketing limits:** per-user marketing caps and your messaging tier are enforced by WhatsApp; the run stops cleanly when they bite.

> AI-generated and reviewed by a maintainer. Marketing messages need approved templates and real opt-in — you are responsible for both.
