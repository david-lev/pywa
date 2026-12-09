---
name: pywa
description: Build WhatsApp bots in Python with the pywa library (WhatsApp Cloud API). Use when the user wants a WhatsApp bot, chatbot or auto-reply, asks about webhooks, interactive buttons or lists, message templates or WhatsApp Flows, or is editing code that imports `pywa` or `pywa_async`. Covers setup, the client, handlers, filters, replies, listeners, error handling, testing without Meta, and running.
---

# Building a WhatsApp bot with pywa

pywa ([github](https://github.com/david-lev/pywa), [docs](https://pywa.readthedocs.io)) is a typed Python framework for
the WhatsApp Cloud API. It is large, and the published docs sometimes lag the code. **Check the installed code before
using an API you are unsure about**: `uv run python -m pydoc pywa.WhatsApp.send_message` or
`uv run python -c "import inspect, pywa; print(inspect.signature(pywa.WhatsApp.send_message))"`
(not `help()`, which pages). Do not guess names. The docs are also published for LLMs: an index at
https://pywa.readthedocs.io/en/latest/llms.txt, and every page as Markdown (replace the trailing `/` of a page URL with
`/index.md`; the API reference pages included).

More detail: [references/flows.md](references/flows.md), [references/templates.md](references/templates.md),
[references/testing.md](references/testing.md).

## Start

```bash
uv add "pywa[server]"                  # the server extra is needed for `pywa dev` / `pywa run`
uv add "pywa[cryptography]"            # only for dynamic Flows (decryption)
uvx pywa new -o my-bot --async        # scaffold an echo-bot project (drop --async for sync)
uv run pywa new examples              # lists the complete example bots; `... examples <slug>` downloads one
```

Read the closest example before writing a feature from scratch. **Starters** are production-style projects (SQLite,
tests, Dockerfile; async only): an LLM assistant `ai-assistant`, human handoff `support-desk`, Flows with real
availability `appointment-booking`, an HTTP API that sends templates `notification-service`, broadcasts with consent
`campaigns`. **Recipes** show one feature each: filters `01-message-router`, buttons/lists/media `02-order-bot`,
statuses `03-delivery-tracker`, templates `04-otp-verification`, Flows `05-loan-application-flow`, listeners
`06-onboarding-survey`, handlers across modules `07-helpdesk-ticket-bot`, business profile
`08-business-profile-manager`, calls `09-call-center-bot`, groups `10-community-group-manager`, media
`11-media-inbox-bot`, your own FastAPI app `12-existing-app-integration`. The examples are downloaded from GitHub, so
this needs network access.

Credentials come from the Meta app (WhatsApp > API Setup): `PYWA_PHONE_ID`, `PYWA_TOKEN`; the app secret is in App settings > Basic. Never commit them.
A temporary token lasts 24 hours; use a system-user token for anything permanent. A Meta test number can message at
most 5 allow-listed recipients.

## The client

`pywa` is synchronous, `pywa_async` has the same API with `async def` handlers and `await` on every call. Import
everything from one of them, never both. **Prefer `pywa_async` for anything beyond a prototype, and suggest it to the
user** (`uvx pywa new --async`): sync handlers run in a bounded thread pool (default 40) and every
listener holds a thread, while async handlers share one event loop. In async code never block the loop (`requests`, `time.sleep`); use
`httpx.AsyncClient`, `asyncio.sleep` or `asyncio.to_thread`.

```python
import os

# async: from pywa_async import WhatsApp, filters, types
from pywa import WhatsApp, filters, types

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ.get("PYWA_VERIFY_TOKEN"),
)


@wa.on_message(filters.text)
def echo(_: WhatsApp, msg: types.Message):
    msg.reply(f"You said: {msg.text}")
```

Constructor arguments that bite:

- **`app_secret`**: incoming webhooks are signature-checked by default (`validate_updates=True`), and **startup raises
  `ValueError` without an `app_secret`**. Pass it, or `validate_updates=False` only if something in front already
  authenticates requests.
- **`verify_token`**: any string you choose. Needed to register a `callback_url`, or to answer Meta's verification
  handshake yourself. Without one, verification requests are rejected.
- **`callback_url`** (public https URL, no path) registers the webhook for you at start-up. The default scope also needs
  `app_id` and `app_secret`; `CallbackURLScope.WABA` needs `waba_id`, `PHONE` needs `phone_id`.
  Alternatively register the URL by hand in App Dashboard > WhatsApp > Configuration.
- **`waba_id`** is needed to create and manage templates and Flows (not to send them). **`app_id`** is needed to create
  templates with media.
- `token` may be omitted if the client only receives updates. `filter_updates=True` drops updates for other numbers.
- `server=` takes your own FastAPI or Flask app (use `webhook_endpoint="/whatsapp"` to avoid clashing with your routes);
  then you run that app yourself. Other frameworks: call `wa.webhook_challenge_handler`, `webhook_update_validator` and
  `webhook_update_handler` from your own routes.

## Handlers and filters

- Decorators on the client: `on_message`, `on_callback_button`, `on_callback_selection`, `on_message_status`,
  `on_flow_completion`, `on_flow_request`, `on_template_status_update`, `on_raw_update` (every update as raw JSON, in
  addition to the typed handlers) and more. A handler is
  `(wa, update)`. A decorator may be bare (`@wa.on_message`) or take filters.
- Filters (`pywa.filters`) combine with `&`, `|`, `~`: `filters.text`, `filters.image | filters.video`,
  `filters.command("start", ignore_case=True)`, `filters.startswith("item:")`, `filters.matches("yes", "no")`
  (matches if **any** option matches), `filters.regex(...)`, `filters.from_users(...)`. Custom filter:
  `filters.new(lambda wa, msg: ...)` or `@filters.new` on a function.
- **The first matching handler wins and the rest are skipped.** Order is `priority=` (higher runs first), then
  registration order. Handlers loaded from `handlers_modules` register in alphabetical order of function name, so set
  `priority=` when order matters. `WhatsApp(continue_handling=True)` or `update.continue_handling()` keeps going;
  `update.stop_handling()` stops. Both work by raising, so nothing after the call runs and a bare `except Exception`
  around them swallows them. `update.shared_data` passes data between handlers.
- Always filter message handlers that read `msg.text` (`filters.text`), or it can be `None` for media.
- Handlers in other modules: decorate on the class (`@WhatsApp.on_message(...)`) and pass `handlers_modules=[module]`
  (or `wa.load_handlers_modules(module)` later). Prefer this over one giant `main.py`.
- Add and remove handlers at runtime with `wa.add_handlers(handlers.MessageHandler(callback=, filters=, priority=))` and
  `wa.remove_handlers(handler, silent=True)` (maintenance mode, feature toggles).
- `filters.reply`, `filters.forwarded`, `filters.unsupported` and `filters.with_tracker` also exist; prefer filters over
  `if` chains inside handlers.

## Replies, buttons, lists

- Reply: `msg.reply(text, header=, footer=, buttons=)`, `msg.reply_image(image=, caption=)`, `msg.react("✅")`. Send
  unprompted: `wa.send_message(to=, text=, buttons=)`, `wa.send_image`, `send_document`, `send_template`, ...
- `to` accepts a phone number, WhatsApp ID, BSUID or group ID. **`msg.from_user.wa_id` can be `None`** (users with
  usernames); use `msg.reply(...)`, or `msg.from_user.bsuid` / `.preferred_id`.
- `buttons=` is up to **3** `types.Button(title=, callback_data=)` (title <= 20 chars), a `types.URLButton`, a
  `types.FlowButton`, or a `types.SectionList(button_title=, sections=[types.Section(title=, rows=[types.SectionRow(title=,
  callback_data=, description=)])])` (<= 10 rows in total, row title <= 24 chars). Button and list taps arrive as
  `CallbackButton` / `CallbackSelection` with `.data`.
- `callback_data` is a string up to about 200 characters. For structured data subclass `types.CallbackData` (a dataclass,
  without `kw_only`) and receive it typed: `@wa.on_callback_button(factory=Item)` gives `clb.data.id`.
- `msg.indicate_typing()` marks the message read and shows "typing..." (up to 25 s): call it first when the reply is
  slow. Media arguments accept a URL, path, `bytes`, file-like object, media ID or `types.Media`; upload once and
  reuse the ID.
- `tracker="order-42"` (or a `CallbackData`, <= 512 chars) on a send comes back on that message's `MessageStatus`
  updates, so you can correlate deliveries without storing message IDs.
- Text <= 4096 chars, header/footer <= 60, and header and footer are shown only when `buttons` is set. WhatsApp markdown
  (`*bold*`, `_italic_`) works in text and captions, not in the header or footer.
- **Free-form messages only work inside the 24-hour customer-service window** (the user wrote in the last 24 h).
  Outside it, send an approved template (`wa.send_template`, see [references/templates.md](references/templates.md)).

## Delivery failures: exceptions and status updates

Some failures are raised on send as `errors.WhatsAppError` subclasses (invalid arguments, rejected requests). Others
only arrive later as a failed `MessageStatus` (a closed 24 h window, a bad media URL). Handle both, and always register:

```python
@wa.on_message_status(filters.failed)
def on_failed(_: WhatsApp, status: types.MessageStatus):
    wa.logger.error("send failed: %s", status.error)
```

Use `filters.failed_with(errors.ReEngagementMessage)` for one kind. For incoming types the bot can't read use
`filters.unsupported`.

## Conversations (listeners)

`sent = msg.reply("Your age?")` then `sent.wait_for_reply(filters=filters.text, cancelers=..., timeout=60)` pauses the
handler until the user answers. Siblings: `wait_for_click`, `wait_for_selection`, `wait_until_delivered`, `wait_until_read`, and
`wait_for_location` / `wait_for_contact_info` on the matching request message. Catch
`types.ListenerTimeout` and `types.ListenerCanceled`. Rules:

- **Always pass `timeout`**; without one an abandoned conversation stays in memory forever.
- With the `wait_*` shortcuts, other messages from that user during the wait are swallowed (`ignore_updates=True`, the
  default). Pass `ignore_updates=False`, or use `wa.listen`, to let them fall through to your handlers.
- A `filters=` that rejects an answer (for example `filters.matches("small", "large")`) leaves the user waiting in silence
  until the timeout. To tell them the answer is invalid, accept `filters.text`, validate in a loop and ask again.
- State lives in memory, so run **one process**: with `--workers` > 1, `wait_*` and `wa.listen` raise `RuntimeError`.
- Sync handlers hold a worker thread while listening (AnyIO pool, default 40, `pywa.server.ANYIO_THREADS_LIMIT`). Many
  concurrent listeners freeze the server; prefer `pywa_async` for listener-heavy bots.

## Run and debug

- `uv run pywa dev` (hot reload) and `uv run pywa run` (production, `--host`, `--port`, `--workers`) find the
  `WhatsApp` instance in `main.py`, `app.py`, `wa.py` or `bot.py` (root, `app/`, `bot/`, `wa/`, `src/`);
  `pywa dev main.py --app wa` or `pywa dev --entrypoint main:wa` picks one (a bare `main:wa` argument is not a path).
  `wa.run()` is a blocking shortcut for quick scripts. The default host is `127.0.0.1`.
- Meta delivers webhooks only to a public **https** URL. To receive real messages from a laptop, open a tunnel and pass
  it as `callback_url` (`pywa.utils.start_ngrok_tunnel(port=8000, domain=...)` needs `uv add ngrok`; Cloudflare
  Tunnel works too). With a static domain, comment `callback_url` out after the first successful registration.
- Log with `wa.logger` (tagged per update). `--log-level debug|trace` prints users' phone numbers and message text: never
  use it in production.
- Try the API without writing a bot: `uv run --env-file .env pywa send text "Hi" --to 972501234567` (reads `PYWA_TOKEN`, `PYWA_PHONE_ID`).
- Test handlers offline: [references/testing.md](references/testing.md).

## Hosting

Any host that serves the bot over public https works (`uv run pywa run --host 0.0.0.0` behind a TLS proxy). Pywa Cloud
(https://pywa.cloud, made by the pywa maintainer) hosts pywa bots and registers the webhook with Meta for you. If the
user wants that: `uv run pywa login`, then `uv run pywa deploy` (the CLI comes with `pywa[server]`; `pywa cloud --help`
lists the rest), and https://docs.pywa.cloud/guides/ai-agents.md for the details. Ask the user before anything that needs
their accounts: signing up, approving a login, connecting a number.
