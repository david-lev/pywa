# 🏦 Loan Application Flow Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [WhatsApp Flows](https://pywa.readthedocs.io/en/latest/content/flows/) —
rich, multi-screen forms rendered natively inside WhatsApp, with your server validating each step.

Instead of a clunky back-and-forth chat, the applicant fills out a real form: personal details →
loan amount & purpose → a server-computed review screen → submit. This is the pattern you'd use
for loan applications, job applications, sign-ups, or any structured-data collection flow.

## What it demonstrates

- Defining a `FlowJSON` with multiple screens (`flow_json.py`): `TextInput`, `RadioButtonsGroup`,
  `Dropdown`, `Footer`
- A dynamic flow: each screen's `Footer` uses `DataExchangeAction` to hand control back to your
  server via `@wa.on_flow_request(...).on_data_exchange(screen=...)`
- Server-side validation with `error_message=` (a missing last name, an invalid email, an out-of-range
  amount) without leaving the screen
- A **business rule** only the server can apply: unemployed applicants are limited to $5,000
- Computing a real **amortized quote** (APR by purpose, chosen term) and injecting it into the review
  screen with `ScreenData`
- A typed `Application` dataclass per `flow_token` instead of loose dicts
- Sending the flow with `types.FlowButton` and receiving the result with `@wa.on_flow_completion`
- End-to-end encryption setup (`business_private_key` + `set_business_public_key`), required for
  all dynamic flows

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added, and a WhatsApp Business Account (WABA) ID
- `pip install "pywa[cryptography]"` (declared in `pyproject.toml`) for flow encryption/decryption
- A **stable** public HTTPS URL — a static ngrok domain or a real deployment. Flows are registered
  against a fixed endpoint URL, so a URL that changes on every restart will break them.

## Setup

```bash
cd examples/05-loan-application-flow
uv sync && source .venv/bin/activate
cp .env.example .env
```

**Generate an encryption key pair** (required for dynamic flows):

```bash
openssl genrsa -des3 -out private.pem 2048
openssl rsa -in private.pem -outform PEM -pubout -out public.pem
```

Fill in `.env` with your credentials, plus a stable `CALLBACK_URL` (your real domain or a static
tunnel domain), and put the contents of `private.pem` in `PYWA_BUSINESS_PRIVATE_KEY`.

**One-time step — create the flow:**

```bash
python3 setup_flow.py
```

Copy the printed flow ID into `LOAN_FLOW_ID` in `.env`.

## Run

```bash
pywa dev
```

## Try it

1. Send `/apply` to the bot.
2. Tap "Start Application" → fill in your name, email and employment status.
3. Enter a loan amount, purpose and term — try an invalid amount (e.g. `0` or `999999`), or choose
   "Unemployed" earlier and ask for more than $5,000, to see the inline error.
4. Review the computed quote (APR + monthly payment), then tap "Submit Application".
5. The bot replies once it receives the flow completion.

## Notes

`APPLICATIONS` is an in-memory dict keyed by `flow_token` (the customer's WhatsApp ID here) — swap
it for a real database in production. The flow is sent with `mode=FlowStatus.DRAFT` so you can
test it right away; switch to `FlowStatus.PUBLISHED` (and publish the flow in WhatsApp Manager)
before going live.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 05-loan-application-flow --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
