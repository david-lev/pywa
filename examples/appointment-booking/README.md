# 📅 Appointment Booking

Customers book, get reminded and cancel appointments without leaving WhatsApp. It is the pattern behind
salons, clinics, garages, tutors and consultants.

```
/book ─▶ WhatsApp Flow: service + date ─▶ the server computes the REAL free times ─▶ booked ─▶ confirmation
                                                                                         └▶ reminder template, 24 h before
/my ─▶ list ─▶ tap to cancel
```

## What's in it

| Concern | How it is handled |
|---|---|
| Double booking | a slot is a row in `taken` with the slot as PRIMARY KEY. Two people booking 10:00 together: one `INSERT` wins, the other is told *"that time was just taken"* and gets fresh times (`db.book`) |
| Always-correct availability | the Flow is a **dynamic** Flow: times are computed per request from the database and the business rules (`scheduling.py`) — never baked into the Flow JSON |
| Different service lengths | a 1-hour service occupies two 30-minute slots and blocks both |
| Opening hours, days off, minimum notice | `.env` — closed days are greyed out in the date picker |
| Reminders | a background task (your own FastAPI app's `lifespan`) sends an approved **template** `REMINDER_HOURS` before; an atomic `reminded` flag prevents double sends, even with several workers |
| Cancellation | only the owner can cancel; the slot is freed immediately |
| Restarts | all state is in SQLite |

## Run it

```bash
cp .env.example .env
openssl genrsa -out private.pem 2048 && openssl rsa -in private.pem -pubout -out public.pem
# put private.pem in PYWA_BUSINESS_PRIVATE_KEY (quoted, newlines as \n), fill in the rest, then:
uv sync
uv run uvicorn main:app --port 8000 &          # Flows need your public https URL: ngrok / Cloudflare Tunnel
# set PUBLIC_URL, then:
uv run python setup.py                          # uploads your key, creates the Flow and the reminder template
# put the printed id in BOOKING_FLOW_ID (FLOW_MODE=DRAFT while testing), restart
```

Register `https://<your-url>/webhook` as the webhook in *App Dashboard → WhatsApp → Configuration*
(verify token = `PYWA_VERIFY_TOKEN`).

```bash
docker compose up --build        # data lives in the `booking-data` volume
uv run pytest tests              # offline: Flow handlers, races, cancellation, reminders
```

## Try it

Message `/book` → pick a service and a date → pick a time → you get a confirmation with a ❌ Cancel button.
Send `/my` to list and cancel. To see a reminder immediately, set `REMINDER_HOURS=720`.

## Make it yours

- **Several staff / chairs:** make the slot key `(resource, start)` and let the Flow ask for who.
- **Services and hours:** `SERVICES` in `config.py` and the `.env` values; the Flow picks them up automatically.
- **Deposits:** add a payment step (a `send_message` with a payment link) before `db.book`, and confirm on your payment webhook.
- **Calendar sync:** call Google Calendar from `on_times` after `db.book` succeeds.

> AI-generated and reviewed by a maintainer. Flows are validated by Meta when created: run `setup.py` against a test number first.
