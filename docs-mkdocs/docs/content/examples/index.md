---
description: "Pywa starters and recipes: an AI assistant, a support desk, appointment booking, a notification service and campaigns, plus code recipes for messages, templates and Flows."
---

# 💡 Examples

Welcome to the examples gallery! Start from a project that already handles the real-life details, or learn one feature at a time.

## Starters

Production-style projects you can configure and run for real: SQLite persistence, tests, a `Dockerfile` and `compose.yml`, input validation and failure handling. They use `pywa_async`.

| Starter | What it is |
|---|---|
| 🤖 [AI Assistant](ai-assistant.md) | A customer-support assistant on any OpenAI-compatible LLM: SQLite memory, tool calling scoped to the customer, rate limiting, failure fallbacks and human handoff. |
| 🎧 [Support Desk](support-desk.md) | A shared WhatsApp inbox: customers write to one number, agents answer from their own WhatsApp. Race-free claiming, reply routing, media relay, 24h window and CSAT. |
| 📅 [Appointment Booking](appointment-booking.md) | Book, remind and cancel appointments in WhatsApp: a dynamic Flow with real availability, double-booking prevented by the database, template reminders. |
| 🔔 [Notification Service](notification-service.md) | A small HTTP API any backend can call to send approved templates: idempotency keys, an outbox, retries with backoff, delivery tracking and opt-out. |
| 📣 [Campaigns](campaigns.md) | Responsible WhatsApp broadcasts: consent-only imports, frozen audiences, paced and resumable sends, delivery reports and every opt-out honored. |

## Recipes

Twelve small bots, each built around **one** feature. They keep state in memory, so they are for learning. See them all on the [recipes page](recipes.md).

| Recipe | Feature |
|---|---|
| 🧭 [Smart Support Router Bot](recipes.md#smart-support-router-bot) | `filters` |
| 🍕 [Quick-Serve Restaurant Ordering Bot](recipes.md#quick-serve-restaurant-ordering-bot) | `types` |
| 📬 [Delivery Status Notifier Bot](recipes.md#delivery-status-notifier-bot) | `updates` |
| 🔐 [Account Verification (OTP) Bot](recipes.md#account-verification-otp-bot) | `templates` |
| 🏦 [Loan Application Flow Bot](recipes.md#loan-application-flow-bot) | `flows` |
| 🧑‍🚀 [New Customer Onboarding Survey Bot](recipes.md#new-customer-onboarding-survey-bot) | `listeners` |
| 🎫 [Multi-Channel Helpdesk Ticket Bot](recipes.md#multi-channel-helpdesk-ticket-bot) | `handlers` |
| 🛠️ [WhatsApp-Native Admin Console Bot](recipes.md#whatsapp-native-admin-console-bot) | `client` |
| 📞 [Voice Call-Back Bot](recipes.md#voice-call-back-bot) | `calls` |
| 👥 [Community Group Concierge Bot](recipes.md#community-group-concierge-bot) | `groups` |
| 📥 [Media Inbox Bot](recipes.md#media-inbox-bot) | `types (media)` |
| 🧩 [Existing FastAPI App Integration](recipes.md#existing-fastapi-app-integration) | `client (server=)` |

## Download one

Browse and download any of them straight from the CLI, no cloning required:

```bash
pywa new                            # Generate a basic echo-bot template
pywa new examples                   # List the official starters and recipes
pywa new examples ai-assistant      # Download a starter, with tests, Dockerfile and SQLite included
```

See the [CLI guide](../cli.md#browsing-and-downloading-example-bots) for all the options (`--async`, `--out`, `--ref`). Everything lives in the [examples](https://github.com/david-lev/pywa/tree/master/examples) directory of the repository.

---

## 📝 Code Snippets

The pages below contain smaller code snippets showcasing individual Pywa features.


!!! note

    Some of these examples use older patterns. For the latest recommended design patterns and best practices, please refer to the main guides (like [Get Started](../getting-started.md) and [Handlers](../handlers/index.md)).

- [Template Examples](template.md)
- [Flows Examples](flows.md)
- [🤖 Demo Bots](demo-bots.md)
- [Sending Messages](message.md)
- [📲 Sending Interactive Messages](interactive.md)
- [Sending Media Messages](media.md)
- [Sign Up Flow](sign_up_flow.md)
