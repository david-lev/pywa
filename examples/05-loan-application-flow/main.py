"""
Loan Application Flow Bot
===========================
Feature focus: WhatsApp Flows (`pywa.types.flows`) — a rich, multi-screen form collected entirely
inside WhatsApp, with the server validating each step and computing a result before submission.

Why the *dynamic* (endpoint) kind of Flow: the server sits in the middle of every screen change. Here it
rejects bad input with an inline error, applies a business rule (income-based limit), and computes a
real amortized quote that is shown on the review screen — none of which a static Flow can do.

Run `setup_flow.py` once before starting this bot (see README.md).
"""

import dataclasses
import os
import re

import dotenv
from flow_json import loan_details_screen, personal_info_screen, review_screen

from pywa_async import WhatsApp, filters, types
from pywa_async.types import (
    FlowActionType,
    FlowButton,
    FlowCompletion,
    FlowRequest,
    FlowResponse,
    FlowStatus,
)

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
    waba_id=os.environ["PYWA_WABA_ID"],
    # The contents of private.pem (the PEM text itself, not a path).
    business_private_key=os.environ["PYWA_BUSINESS_PRIVATE_KEY"],
    business_private_key_password=os.getenv("PYWA_BUSINESS_PRIVATE_KEY_PASSWORD"),
)

LOAN_FLOW_ID = os.environ["LOAN_FLOW_ID"]
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

# Business rules — replace with your real underwriting.
MAX_AMOUNT = 100_000
MAX_AMOUNT_UNEMPLOYED = 5_000
APR_BY_PURPOSE = {
    "home": 5.5,
    "car": 6.5,
    "education": 5.0,
    "business": 8.5,
    "other": 11.0,
}


@dataclasses.dataclass
class Application:
    """What we've collected so far for one flow session, keyed by `flow_token`."""

    full_name: str = ""
    email: str = ""
    employment_status: str = ""
    amount: float = 0.0
    purpose: str = ""
    term_months: int = 0

    @property
    def apr(self) -> float:
        return APR_BY_PURPOSE.get(self.purpose, 11.0)

    @property
    def monthly_payment(self) -> float:
        """Standard amortization: P * r / (1 - (1 + r)^-n), with r the monthly rate."""
        r = self.apr / 100 / 12
        return (
            self.amount / self.term_months
            if not r
            else self.amount * r / (1 - (1 + r) ** -self.term_months)
        )


APPLICATIONS: dict[
    str, Application
] = {}  # flow_token -> application. Swap for a real DB.


@wa.on_message(filters.command("apply", ignore_case=True))
async def start_application(_: WhatsApp, msg: types.Message):
    await msg.reply(
        text="Ready to apply for a loan? Tap below to get started.",
        buttons=FlowButton(
            title="Start Application",
            flow_id=LOAN_FLOW_ID,
            flow_token=msg.from_user.bsuid,
            # The flow starts in DRAFT mode so you can test it immediately after setup_flow.py.
            # Switch to FlowStatus.PUBLISHED once you've published the flow in WhatsApp Manager.
            mode=FlowStatus.DRAFT,
            flow_action_type=FlowActionType.NAVIGATE,
            flow_action_screen="PERSONAL_INFO",
        ),
    )


@wa.on_flow_request(endpoint="/flows/loan-application")
def handle_loan_flow(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    raise NotImplementedError(req)


@handle_loan_flow.on_init
def on_init(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    APPLICATIONS[req.flow_token] = Application()
    return req.respond(screen=personal_info_screen)


@handle_loan_flow.on_data_exchange(screen=personal_info_screen)
def on_personal_info(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    data = req.data or {}
    full_name, email = (
        str(data.get("full_name", "")).strip(),
        str(data.get("email", "")).strip(),
    )
    if len(full_name.split()) < 2:
        return req.respond(
            screen=personal_info_screen,
            error_message="Please enter your first and last name.",
        )
    if not EMAIL_RE.fullmatch(email):
        return req.respond(
            screen=personal_info_screen,
            error_message="Please enter a valid email address.",
        )
    app = APPLICATIONS.setdefault(req.flow_token, Application())
    app.full_name, app.email = full_name, email
    app.employment_status = str(data.get("employment_status", ""))
    return req.respond(screen=loan_details_screen)


@handle_loan_flow.on_data_exchange(screen=loan_details_screen)
def on_loan_details(_: WhatsApp, req: FlowRequest) -> FlowResponse:
    data = req.data or {}
    try:
        amount = float(data["loan_amount"])
        term = int(data["term_months"])
    except (KeyError, ValueError):
        return req.respond(
            screen=loan_details_screen, error_message="Enter a valid amount and term."
        )
    app = APPLICATIONS.setdefault(req.flow_token, Application())
    limit = (
        MAX_AMOUNT_UNEMPLOYED if app.employment_status == "unemployed" else MAX_AMOUNT
    )
    if not 0 < amount <= limit:
        # The error is shown inline on the same screen; the user fixes it without leaving the Flow.
        return req.respond(
            screen=loan_details_screen,
            error_message=f"Loan amount must be between $1 and ${limit:,} for your employment status.",
        )
    app.amount, app.purpose, app.term_months = (
        amount,
        str(data.get("loan_purpose", "other")),
        term,
    )
    summary = (
        f"Applicant: {app.full_name}\n"
        f"Loan amount: ${app.amount:,.2f}\n"
        f"Purpose: {app.purpose}\n"
        f"Term: {app.term_months} months\n"
        f"APR: {app.apr}%\n"
        f"Estimated monthly payment: ${app.monthly_payment:,.2f}"
    )
    return req.respond(screen=review_screen, data={"summary": summary})


@wa.on_flow_completion
async def on_flow_completion(_: WhatsApp, flow: FlowCompletion):
    app = APPLICATIONS.pop(flow.token or "", None)
    name = app.full_name.split()[0] if app and app.full_name else "there"
    # `flow.response` is the final payload the Flow sent on completion (here: the review summary).
    wa.logger.info("application submitted: %s", flow.response)
    await flow.reply(
        f"🎉 Thanks {name}! Your loan application has been submitted and a loan officer will "
        "follow up within 1-2 business days."
    )


# Run with: pywa dev
