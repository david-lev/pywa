# 🧑‍🚀 New Customer Onboarding Survey Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [`pywa` listeners](https://pywa.readthedocs.io/en/latest/content/listeners/) —
pausing execution inline to wait for the user's next reply, instead of registering a separate
handler per step.

A 4-question onboarding survey (name, use case, team size, email) with a review-and-edit step,
implemented as plain top-to-bottom functions — no state machine, no separate handler per question.

## What it demonstrates

- The survey is **data** (`QUESTIONS`): adding a step is one line
- Reusable `ask_text` / `ask_choice` helpers around `wait_for_reply` / `wait_for_selection`
- `wait_for_click` for the confirm/edit review step, and jumping back to a single question to edit it
- **Re-prompting on invalid input** instead of a `filters=` that silently rejects it
- `cancelers=` with both a Cancel button *and* the `/cancel` command. Note that a listener checks
  `filters` before `cancelers`, so the free-text step passes `filters=~CANCELERS` — otherwise `/cancel`
  would be accepted as an answer
- `timeout=` on every listener, handling `ListenerCanceled` / `ListenerTimeout` once for the whole flow
- Per-user in-progress tracking so an abandoned or running survey never leaks

## ⚠️ Before you run this in production

Listeners block the current task/thread until the user replies. Read the
[Limitations and Resource Safety Warnings](https://pywa.readthedocs.io/en/latest/content/listeners/)
in the docs — in short: always set a `timeout` (done here), and prefer `pywa_async` (used here)
over the sync client if you expect concurrent conversations, since sync listeners each block a
worker thread.

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added

## Setup

```bash
cd examples/06-onboarding-survey
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env with your credentials
```

## Run

```bash
pywa dev
```

## Try it

Send `/start` and answer each prompt: name (try a 1-character name to see validation), use case and
team size (lists), email (try an invalid one). Review the summary, tap **Edit** to change one answer,
then **Confirm**. Send `/cancel` (or tap Cancel) at any point, or don't reply for 2 minutes to see the timeout.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 06-onboarding-survey --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
