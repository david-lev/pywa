"""
New Customer Onboarding Survey Bot
====================================
Feature focus: `pywa` listeners — pausing a handler inline until the user answers, so a whole
conversation reads top-to-bottom as one function instead of a state machine spread over many handlers.

What makes this more than a linear script:

* The survey is *data*: a list of `Question`s. Adding a step is one line, not a new code path.
* Reusable `ask_*` helpers wrap `wait_for_reply` / `wait_for_selection` and re-prompt on invalid
  input (a filter that merely *rejects* an answer would leave the user waiting in silence).
* Two ways to bail out via `cancelers=`: a Cancel button *and* the `/cancel` command.
* A review step with "Edit" that jumps back to a single question — simple with listeners, painful
  with separate handlers.
* Timeouts are handled gracefully, a user can't run two surveys at once, and an abandoned survey is
  not kept in memory forever.
"""

import dataclasses
import os
import re
from collections.abc import Callable

import dotenv

from pywa_async import WhatsApp, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

TIMEOUT = (
    120  # seconds the bot waits for each answer. Always pass a timeout to listeners.
)
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

SURVEY_RESPONSES: dict[str, dict[str, str]] = {}  # bsuid -> answers. Swap for a DB/CRM.
IN_PROGRESS: set[str] = set()  # bsuids currently answering


# ── Survey definition ─────────────────────────────────────────────────────────────────────────────


@dataclasses.dataclass(frozen=True)
class Question:
    key: str
    prompt: str
    # Free-text question: `validate` returns an error message, or None when the answer is fine.
    validate: Callable[[str], str | None] | None = None
    # Multiple-choice question: (value, label) pairs shown as a list.
    choices: tuple[tuple[str, str], ...] = ()


def _name_ok(text: str) -> str | None:
    return (
        None
        if 1 < len(text.strip()) <= 60
        else "Please send a name between 2 and 60 characters."
    )


def _email_ok(text: str) -> str | None:
    return (
        None
        if EMAIL_RE.fullmatch(text.strip())
        else "That doesn't look like a valid email — try again?"
    )


QUESTIONS = (
    Question(
        "name", "👋 Welcome! Let's get you set up. What's your name?", validate=_name_ok
    ),
    Question(
        "use_case",
        "What will you use us for?",
        choices=(
            ("personal", "Personal"),
            ("business", "Business"),
            ("education", "Education"),
        ),
    ),
    Question(
        "team_size",
        "How big is your team?",
        choices=(
            ("solo", "Just me"),
            ("small", "2-10"),
            ("medium", "11-50"),
            ("large", "50+"),
        ),
    ),
    Question("email", "Last thing — what's your email address?", validate=_email_ok),
)
BY_KEY = {q.key: q for q in QUESTIONS}

# Anything the user sends that matches this ends the listener with `types.ListenerCanceled`.
CANCEL_BUTTON = types.Button("Cancel", callback_data="onboarding:cancel")
# `matches` checks a message's text *and* a callback's data, so one filter covers both the typed
# `/cancel` command and the Cancel button.
CANCELERS = filters.matches("/cancel", "onboarding:cancel", ignore_case=True)


# ── Reusable asking helpers ───────────────────────────────────────────────────────────────────────


async def ask_text(to: types.Message | types.SentMessage, q: Question) -> types.Message:
    """Ask a free-text question; keep asking until `q.validate` accepts the reply."""
    sent = await to.reply(q.prompt, buttons=[CANCEL_BUTTON])
    while True:
        # Accept any reply (so an image or sticker gets an answer instead of silence) — except a
        # cancel command: a listener checks `filters` *before* `cancelers`, so a `/cancel` text
        # would be swallowed as an "answer" unless we exclude it here.
        reply = await sent.wait_for_reply(
            filters=~CANCELERS, cancelers=CANCELERS, timeout=TIMEOUT
        )
        error = (
            "Please answer with text."
            if not reply.text
            else q.validate(reply.text)
            if q.validate
            else None
        )
        if error is None:
            return reply
        sent = await reply.reply(error, buttons=[CANCEL_BUTTON])


async def ask_choice(
    to: types.Message | types.CallbackSelection | types.SentMessage, q: Question
) -> types.CallbackSelection:
    sent = await to.reply(
        q.prompt,
        buttons=types.SectionList(
            button_title="Choose one",
            sections=[
                types.Section(
                    title="Options",
                    rows=[
                        types.SectionRow(title=label, callback_data=f"answer:{value}")
                        for value, label in q.choices
                    ],
                )
            ],
        ),
    )
    return await sent.wait_for_selection(cancelers=CANCELERS, timeout=TIMEOUT)


async def ask(prev, q: Question, answers: dict[str, str]):
    """Ask `q`, store the answer, return the update to reply to next."""
    if q.choices:
        reply = await ask_choice(prev, q)
        answers[q.key] = reply.data.removeprefix("answer:")
    else:
        reply = await ask_text(prev, q)
        answers[q.key] = (reply.text or "").strip()
    return reply


def summary(answers: dict[str, str]) -> str:
    labels = {q.key: dict(q.choices) for q in QUESTIONS}
    return "\n".join(
        f"• *{key.replace('_', ' ').title()}*: {labels[key].get(value, value)}"
        for key, value in answers.items()
    )


# ── The conversation ──────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("start", "hi", ignore_case=True))
async def start_onboarding(_: WhatsApp, msg: types.Message):
    user = msg.from_user.bsuid
    if user in IN_PROGRESS:
        # Normally unreachable: while a listener is waiting it swallows the user's other messages.
        await msg.reply(
            "We're already in the middle of your onboarding — send /cancel to stop."
        )
        return
    IN_PROGRESS.add(user)
    answers: dict[str, str] = {}
    last = msg
    try:
        for q in QUESTIONS:
            last = await ask(last, q, answers)

        while True:  # review → confirm, or edit one answer and review again
            sent = await last.reply(
                f"Here's what I have:\n\n{summary(answers)}\n\nLook right?",
                buttons=[
                    types.Button("✅ Confirm", callback_data="review:ok"),
                    types.Button("✏️ Edit", callback_data="review:edit"),
                    CANCEL_BUTTON,
                ],
            )
            click = await sent.wait_for_click(cancelers=CANCELERS, timeout=TIMEOUT)
            if click.data == "review:ok":
                last = click
                break
            sent = await click.reply(
                "Which answer do you want to change?",
                buttons=types.SectionList(
                    button_title="Pick one",
                    sections=[
                        types.Section(
                            title="Answers",
                            rows=[
                                types.SectionRow(
                                    title=q.key.replace("_", " ").title(),
                                    callback_data=f"edit:{q.key}",
                                )
                                for q in QUESTIONS
                            ],
                        )
                    ],
                ),
            )
            pick = await sent.wait_for_selection(cancelers=CANCELERS, timeout=TIMEOUT)
            last = await ask(pick, BY_KEY[pick.data.removeprefix("edit:")], answers)

    except types.ListenerCanceled:
        await msg.reply("No problem — nothing was saved. Send /start to begin again.")
        return
    except types.ListenerTimeout:
        await msg.reply(
            "⌛ You took a while to respond, so I stopped. Send /start when you're ready."
        )
        return
    finally:
        IN_PROGRESS.discard(user)

    SURVEY_RESPONSES[user] = answers
    await last.reply(
        f"All set, {answers['name']}! 🎉 We'll tailor your experience accordingly."
    )


# Run with: pywa dev
