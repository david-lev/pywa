---
description: "Twelve small Pywa recipes, each built around one feature: filters, keyboards, delivery statuses, templates, Flows, listeners, handlers, business profile, calls, groups, media and your own FastAPI app."
---

# 📖 Recipes

Each recipe is a single readable `main.py` built around **one** pywa feature. State is kept in memory, so they reset on restart: use them to learn, then reach for a [starter](index.md#starters) when you need something you can run for real.

Download any of them (as synchronous code by default, add `--async` for `pywa_async`):

```bash
pywa new examples 01-message-router
```

!!! note

    `09-call-center-bot` only shows the shape of the Calling API: it answers calls with a placeholder SDP, so no audio flows.

<!-- fmt:off -->

## 🧭 Smart Support Router Bot

Route messages with composable filters: priority tiers, a denylist, business hours, order-number capture, per-media handling, a store finder and data-driven FAQs.

`pywa new examples 01-message-router` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/01-message-router)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/01-message-router/main.py"
    ```

## 🍕 Quick-Serve Restaurant Ordering Bot

Browse a menu, edit a cart in place and check out, using typed CallbackData, trackers, status updates and proactive order-progress messages.

`pywa new examples 02-order-bot` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/02-order-bot)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/02-order-bot/main.py"
    ```

## 📬 Delivery Status Notifier Bot

Track a notification's delivery with a typed tracker: forward-only sent/delivered/read state, two-tier failure handling and typed buttons.

`pywa new examples 03-delivery-tracker` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/03-delivery-tracker)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/03-delivery-tracker/main.py"
    ```

## 🔐 Account Verification (OTP) Bot

Send an authentication-template OTP and verify it safely: secrets + constant-time compare, expiry, max attempts, resend cooldown and a filter-gated command.

`pywa new examples 04-otp-verification` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/04-otp-verification)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/04-otp-verification/main.py"
    ```

## 🏦 Loan Application Flow Bot

A multi-screen WhatsApp Flow with server-side validation, an income-based business rule and a real amortized loan quote on the review screen.

`pywa new examples 05-loan-application-flow` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/05-loan-application-flow)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/05-loan-application-flow/main.py"
    ```

## 🧑‍🚀 New Customer Onboarding Survey Bot

A data-driven onboarding survey with reusable ask helpers, input validation, /cancel, a review-and-edit step and timeouts, built on wait_for_* listeners.

`pywa new examples 06-onboarding-survey` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/06-onboarding-survey)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/06-onboarding-survey/main.py"
    ```

## 🎫 Multi-Channel Helpdesk Ticket Bot

A modular helpdesk: middleware via priority, continue_handling and shared_data, a runtime maintenance switch read by a filter, claim/close buttons and ratings.

`pywa new examples 07-helpdesk-ticket-bot` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/07-helpdesk-ticket-bot)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/07-helpdesk-ticket-bot/main.py"
    ```

## 🛠️ WhatsApp-Native Admin Console Bot

A WhatsApp admin console: validated profile edits with a confirm step, audit trail, commerce settings, phone health and proactive account alerts.

`pywa new examples 08-business-profile-manager` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/08-business-profile-manager)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/08-business-profile-manager/main.py"
    ```

## 📞 Voice Call-Back Bot

A call-back service: permission handling, typed call trackers, opening hours, in-flight guard, retry texts and a call log.

`pywa new examples 09-call-center-bot` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/09-call-center-bot)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/09-call-center-bot/main.py"
    ```

## 👥 Community Group Concierge Bot

Manage WhatsApp groups: stateless join-request buttons, bulk approve, confirmed destructive actions and member-facing /rules in groups.

`pywa new examples 10-community-group-manager` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/10-community-group-manager)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/10-community-group-manager/main.py"
    ```

## 📥 Media Inbox Bot

A media inbox: one handler for all media, safe storage, SHA-256 de-duplication, size limits, /inbox, /get and cached media-ID reuse.

`pywa new examples 11-media-inbox-bot` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/11-media-inbox-bot)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/11-media-inbox-bot/main.py"
    ```

## 🧩 Existing FastAPI App Integration

Attach pywa to your own FastAPI app: your REST routes send WhatsApp messages and button taps update the same data, with signature checks.

`pywa new examples 12-existing-app-integration` · [README and files on GitHub](https://github.com/david-lev/pywa/tree/master/examples/12-existing-app-integration)

??? example "main.py"

    ```python linenums="1"
    --8<-- "examples/12-existing-app-integration/main.py"
    ```

<!-- fmt:on -->
