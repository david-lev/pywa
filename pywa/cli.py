"""
Pywa CLI

A command-line interface to easily serve and develop WhatsApp applications built with Pywa.
Provides `run` (production) and `dev` (development) commands with hot-reloading support.
"""

from __future__ import annotations

import argparse
import importlib
import itertools
import logging
import os
import pathlib
import re
import sys
import time
from typing import TypedDict

import httpx

from . import __version__ as pywa_version
from ._logging import (
    LOG_FORMATS,
    current_log_summary,
    emit_banner,
    export_logging_env,
    setup_console_logging,
)
from .client import WhatsApp
from .errors import SendMessageError

GITHUB_REPO = "david-lev/pywa"
GITHUB_API_BASE = "https://api.github.com/repos"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com"


class PywaCLIException(Exception):
    """Base exception for all Pywa CLI related errors."""


def get_default_path() -> pathlib.Path:
    """
    Attempt to auto-discover the application file if none is provided.

    Returns:
        A pathlib.Path object pointing to the discovered entry point.

    Raises:
        PywaCLIException: If no standard application file could be found.
    """
    directories = ["", "app/", "bot/", "wa/", "src/"]
    filenames = ["main.py", "app.py", "wa.py", "bot.py"]

    for full_path in (f"{d}{f}" for d, f in itertools.product(directories, filenames)):
        path = pathlib.Path(full_path)
        if path.is_file():
            return path

    raise PywaCLIException(
        "Could not auto-discover a default app file (e.g., main.py, app.py). "
        "Please provide an explicit path."
    )


def resolve_module_path(path: pathlib.Path) -> tuple[str, pathlib.Path]:
    """
    Determine the Python module import string and the required sys.path addition.

    Args:
        path: The file path to the application script.

    Returns:
        A tuple containing:
        - The import string (e.g., 'src.app.main')
        - The absolute path to add to sys.path so the import works.
    """
    use_path = path.resolve()
    module_path = use_path.parent if use_path.stem == "__init__" else use_path

    module_parts = [module_path.stem]
    extra_sys_path = module_path.parent

    for parent in module_path.parents:
        if (parent / "__init__.py").is_file():
            module_parts.insert(0, parent.stem)
            extra_sys_path = parent.parent
        else:
            break

    module_str = ".".join(module_parts)
    return module_str, extra_sys_path.resolve()


def discover_app_instance(
    module_str: str, explicit_app_name: str | None = None
) -> tuple[str, WhatsApp]:
    """
    Discover the WhatsApp application instance name inside the loaded module.

    Args:
        module_str: The resolved module import string.
        explicit_app_name: An optional explicit variable name to look for.

    Returns:
        The string name of the variable holding the WhatsApp application instance.

    Raises:
        PywaCLIException: If the module cannot be imported or the app instance isn't found.
    """
    try:
        mod = importlib.import_module(module_str)
    except (ImportError, ValueError) as e:
        raise PywaCLIException(
            f"Import error: {e}\nEnsure all package directories have an __init__.py file."
        ) from e

    object_names_set = set(dir(mod))

    if explicit_app_name:
        if explicit_app_name not in object_names_set:
            raise PywaCLIException(
                f"Could not find app name '{explicit_app_name}' in '{module_str}'"
            )

        app = getattr(mod, explicit_app_name)
        if not isinstance(app, WhatsApp):
            raise PywaCLIException(
                f"The variable '{explicit_app_name}' in '{module_str}' is not a `pywa.WhatsApp` instance."
            )
        return explicit_app_name, app

    for preferred_name in ["wa", "bot", "client", "app", "main"]:
        if preferred_name in object_names_set:
            obj = getattr(mod, preferred_name)
            if isinstance(obj, WhatsApp):
                return preferred_name, obj

    for name in object_names_set:
        obj = getattr(mod, name)
        if isinstance(obj, WhatsApp):
            return name, obj

    raise PywaCLIException(
        f"Could not auto-discover a WhatsApp app instance in '{module_str}'. "
        "Use --app to specify the variable name manually."
    )


def serve_application(
    command: str,
    path: pathlib.Path | None = None,
    app: str | None = None,
    entrypoint: str | None = None,
    **uvicorn_kwargs,
) -> None:
    """
    Core function that resolves dependencies and starts the Uvicorn server.
    """
    try:
        import uvicorn
    except ImportError:
        raise PywaCLIException(
            "Could not import uvicorn. Please install it using 'pip install \"pywa[server]\"'."
        ) from None

    if entrypoint and (path or app):
        raise PywaCLIException(
            "Cannot use --entrypoint together with a path or --app arguments."
        )

    workers = uvicorn_kwargs.get("workers")

    if entrypoint:
        module_str, _, app_name = entrypoint.partition(":")
        if not module_str or not app_name:
            raise PywaCLIException("Entrypoint must be in the format 'module:app'")

        sys_path = pathlib.Path.cwd().resolve()
        sys.path.insert(0, str(sys_path))

    else:
        target_path = path or get_default_path()
        if not target_path.exists():
            raise PywaCLIException(f"Target path does not exist: {target_path}")

        module_str, sys_path = resolve_module_path(target_path)
        sys.path.insert(0, str(sys_path))
        app_name, client = discover_app_instance(module_str, app)
        if client._server is not None:
            assert client._server_type is not None
            raise PywaCLIException(
                f"The WhatsApp instance assigned to '{app_name}' in '{module_str}.py' is already configured with a {client._server_type.name} server."
            )
        client._uvicorn_workers = workers or 1

    base_import_string = f"{module_str}:{app_name}"
    uvicorn_app_string = (
        f"{base_import_string}.{WhatsApp._setup_and_get_starlette_app.__name__}"
    )

    host = uvicorn_kwargs.get("host", "127.0.0.1")
    port = uvicorn_kwargs.get("port", 8000)
    log_level = uvicorn_kwargs.pop("log_level", None)
    access_log = uvicorn_kwargs.pop("access_log", None)
    log_format = uvicorn_kwargs.pop("log_format", None)
    http_log = uvicorn_kwargs.pop("http_log", False)
    show_pid = (workers or 1) > 1

    # `--reload`/multi-worker runs spawn a subprocess that re-imports the app fresh, so
    # the env vars are what actually reach the worker; this direct call only styles the
    # parent/reloader process's own logs (e.g. its "watching for changes" messages).
    export_logging_env(
        level=log_level,
        access_log=access_log,
        log_format=log_format,
        show_pid=show_pid,
    )
    setup_console_logging(
        log_level, access_log=access_log, log_format=log_format, show_pid=show_pid
    )

    mode = "development" if command == "dev" else "production"
    level_name, access_on = current_log_summary()
    banner_lines = [
        f"Pywa · {mode} mode",
        f"App      {base_import_string}",
        f"Server   http://{host}:{port}",
        f"Path     {sys_path}",
        f"Logs     {level_name} (access log {'on' if access_on else 'off'})",
    ]
    if http_log:
        banner_lines.append("HTTP     logging on")
    if command == "dev":
        if uvicorn_kwargs.get("reload", True):
            banner_lines.append("Reload   on (use `pywa run` for production)")
        else:
            banner_lines.append("Reload   off (--no-reload)")
    if log_format == "json":
        # a plain-text banner would break the JSON lines
        logging.getLogger("pywa.cli").info(
            "Starting Pywa in %s mode: app=%s server=http://%s:%s log_level=%s access_log=%s",
            mode,
            base_import_string,
            host,
            port,
            level_name,
            "on" if access_on else "off",
        )
    else:
        emit_banner(banner_lines)

    clean_kwargs = {k: v for k, v in uvicorn_kwargs.items() if v is not None}

    clean_kwargs["app"] = uvicorn_app_string
    clean_kwargs["factory"] = True
    clean_kwargs["log_config"] = None
    clean_kwargs["access_log"] = http_log

    uvicorn.run(**clean_kwargs)


def send_messages(
    send_type: str,
    to: list[str],
    delay: float,
    reply_to_message_id: str | None,
    token: str,
    phone_id: str,
    verbose: bool = False,
    **kwargs,
):
    if not token or not phone_id:
        raise PywaCLIException(
            "WhatsApp API token and phone ID are required. Provide them via --token, --phone-id or set PYWA_TOKEN and PYWA_PHONE_ID environment variables."
        )

    if verbose:
        setup_console_logging("debug")

    wa = WhatsApp(phone_id=phone_id, token=token)
    uploaded_media = None

    for index, recipient in enumerate(to):
        if index > 0 and delay > 0:
            time.sleep(delay)

        try:
            if send_type == "text":
                sent = wa.send_message(
                    to=recipient,
                    text=kwargs["text"],
                    preview_url=kwargs.get("preview_url", False),
                    reply_to_message_id=reply_to_message_id,
                )
            elif send_type == "location":
                sent = wa.send_location(
                    to=recipient,
                    latitude=kwargs["latitude"],
                    longitude=kwargs["longitude"],
                    name=kwargs.get("name"),
                    address=kwargs.get("address"),
                    reply_to_message_id=reply_to_message_id,
                )
            else:
                send_method = getattr(wa, f"send_{send_type}")

                payload = {
                    send_type: uploaded_media or kwargs.get("media"),
                    "reply_to_message_id": reply_to_message_id,
                }

                for arg in ["caption", "mime_type", "filename", "is_voice"]:
                    if arg in kwargs and kwargs[arg] is not None:
                        payload[arg] = kwargs[arg]

                sent = send_method(to=recipient, **payload)

                if sent.uploaded_media:
                    uploaded_media = sent.uploaded_media

            print(
                f"✅ [{index + 1}/{len(to)}] Sent {send_type} to {recipient} (Msg ID: {sent.id})"
            )

        except SendMessageError as e:
            print(
                f"❌ [{index + 1}/{len(to)}] Failed to send {send_type} to {recipient}: {e}"
            )
        except Exception as e:
            raise PywaCLIException(
                f"Unexpected error while sending {send_type} to {recipient}: {e}"
            ) from e


DEFAULT_PROJECT = """import os

import dotenv
from pywa_async import WhatsApp, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    waba_id=os.environ.get("PYWA_WABA_ID"),
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ.get("PYWA_VERIFY_TOKEN"),
)


@wa.on_message(filters.text)
async def echo_handler(_: WhatsApp, message: types.Message):
    await message.reply(f"You said: {message.text}")


# Run in your terminal: pywa dev
"""


def async_code_to_sync(code: str) -> str:
    return (
        code.replace("pywa_async", "pywa")
        .replace("async def", "def")
        .replace("async with ", "with ")
        .replace("async for ", "for ")
        .replace("await ", "")
        .replace("asyncio.run(main())", "main()")
    )


PROJECT_ENV_EXAMPLE = """# Copy this file to `.env` and fill in your values.

# The ID of the WhatsApp phone number your bot sends from.
# Meta App > WhatsApp > API Setup
PYWA_PHONE_ID=

# Access token used to call the WhatsApp Cloud API.
# Meta App > WhatsApp > API Setup (temporary) or a System User token (permanent)
PYWA_TOKEN=

# ID of your WhatsApp Business Account (optional, needed for creating templates and flows).
# Meta App > WhatsApp > API Setup
PYWA_WABA_ID=

# ID of your Meta app (optional, needed for uploading media for templates).
# Meta App > App Settings > Basic
PYWA_APP_ID=

# Secret of your Meta app, used to verify that incoming webhooks really come from Meta.
# Meta App > App Settings > Basic
PYWA_APP_SECRET=

# Any string you choose. Meta sends it when you register your webhook URL,
# and pywa checks it matches. Enter the same value in Meta App > WhatsApp > Configuration.
PYWA_VERIFY_TOKEN=
"""

PROJECT_GITIGNORE = """.env
.venv/
__pycache__/
"""


PROJECT_AGENTS_MD = """# Agent instructions

A WhatsApp bot built with [pywa](https://github.com/david-lev/pywa) ([docs](https://pywa.readthedocs.io)), a typed
framework for the WhatsApp Cloud API. The docs lag behind the code in places (for example, a missing `app_secret`
is documented as a warning but raises `ValueError`): **when they disagree, trust the installed code, and do not guess
names.** Inspect an API with
`uv run python -c "import inspect, pywa; print(inspect.signature(pywa.WhatsApp.send_message))"` or
`uv run python -m pydoc pywa.WhatsApp.send_message` (not `help()`, which pages; `pywa_async` has the same API). The docs are also published for
LLMs: an index at https://pywa.readthedocs.io/en/latest/llms.txt, and every page as Markdown (replace the trailing `/`
of a page URL with `/index.md`, the API reference included).

## Start from an example

Example projects are published in the pywa repo. Before writing a feature from scratch, list them with
`uv run pywa new examples` and download the closest one from GitHub (needs network) with
`uv run pywa new examples <slug> -o /tmp/ref` (add `--async` for the async flavor). It lands in `/tmp/ref/<slug>/`; read its `main.py`.

Starters are production-style projects (SQLite, tests, Dockerfile; async only): an LLM assistant `ai-assistant`, human
handoff `support-desk`, Flows with real availability `appointment-booking`, an HTTP API that sends templates
`notification-service`, broadcasts with consent `campaigns`.

Recipes show one feature each: filters `01-message-router`, buttons/lists/media `02-order-bot`, delivery statuses
`03-delivery-tracker`, templates `04-otp-verification`, Flows `05-loan-application-flow`, listeners
`06-onboarding-survey`, handlers across modules `07-helpdesk-ticket-bot`, business profile `08-business-profile-manager`,
calls `09-call-center-bot`, groups `10-community-group-manager`, media `11-media-inbox-bot`, your own FastAPI app
`12-existing-app-integration`.

## Two packages: `pywa` (sync) and `pywa_async` (async)

The same API ships twice: `pywa` (plain `def`, no `await`) and `pywa_async` (`async def`, `await` on every call that
touches the network: `wa.send_*`, `msg.reply*`, `wait_for_*`). **Use the one `main.py` already imports and never mix
them in one app.** The snippets below are async (`from pywa_async import ...`); for a sync project drop `async` and
`await` and import from `pywa`.

- **Async is the recommended flavor.** Never block the event loop in it (`requests`, `time.sleep`, sync DB drivers): use
  `httpx.AsyncClient`, `asyncio.sleep`, async drivers or `asyncio.to_thread`. Do slow work without delaying the webhook
  response with `asyncio.create_task`, and keep a reference to the task. Thousands of concurrent conversations
  (`wait_for_reply`) cost almost nothing.
- **Sync suits a prototype.** Handlers run in a bounded worker thread pool (AnyIO, default 40 threads, `pywa.server.ANYIO_THREADS_LIMIT`) and every
  `wait_for_reply` holds a thread, so a few dozen concurrent conversations freeze the server. For anything beyond a
  prototype suggest the switch to the user: `from pywa_async import ...`, `async def` handlers, `await` on every pywa
  call, async libraries for I/O. `pywa new --async` scaffolds it.

## Run

- Setup: `uv sync && cp .env.example .env`, then fill in `.env`. Never commit `.env` or print a token.
- `uv run pywa dev` runs the bot with hot reload, `uv run pywa run` runs it for production. Both find the `WhatsApp`
  client by themselves in `main.py`, `app.py`, `wa.py` or `bot.py` (root, `app/`, `bot/`, `wa/`, `src/`);
  `pywa dev main.py --app wa` or
  `pywa dev --entrypoint main:wa` picks one (`main:wa` is not a path argument; do not combine it with a path or `--app`).
  Keep the client a module-level variable (`wa`). Neither command works with a client built with `server=`.
- Run one process (no `--workers`): `wait_for_reply` and `wa.listen` raise `RuntimeError` with `--workers > 1`, because conversation state lives in memory, and
  `pywa dev` hot reload drops it, so a conversation in progress restarts after every code change.
- Meta delivers webhooks only to a public https URL. For real messages while developing, open a tunnel and pass its URL
  as `callback_url`: `pywa.utils.start_ngrok_tunnel(port=8000, domain="x.ngrok-free.app")` (needs `uv add ngrok`;
  Cloudflare Tunnel works too). With a static domain, comment `callback_url` out after the first successful
  registration. Or register it by hand in Meta App > WhatsApp > Configuration with the same `PYWA_VERIFY_TOKEN`.
- Constructor arguments that bite:
  - `app_secret`: webhook signatures are checked (`validate_updates=True`) and **startup raises `ValueError` without
    it**. Use `validate_updates=False` only if something in front already authenticates requests.
  - `verify_token` (any string you choose) is required with `callback_url`.
  - `callback_url` registration needs `app_id` + `app_secret` (default scope), or `waba_id` (`CallbackURLScope.WABA`),
    or `phone_id` (`PHONE`).
  - `waba_id` is needed to create and manage templates and Flows (not to send them), `app_id` for template media.
  - `server=` accepts your own FastAPI or Flask app (use `webhook_endpoint="/whatsapp"`); then you run that app yourself.
    `wa.run()` is a blocking shortcut for scripts.

## Handlers

Organize handlers in modules instead of one giant `main.py`. Register on the **class** and let the client load them:

```python
# handlers/support.py
from pywa_async import WhatsApp, filters, types

@WhatsApp.on_message(filters.command("help", ignore_case=True))
async def help_command(_: WhatsApp, msg: types.Message):
    await msg.reply("How can I help?")

# main.py
from handlers import support
wa = WhatsApp(..., handlers_modules=[support])     # or wa.load_handlers_modules(support) later
```

- **The first matching handler wins.** Order is `priority=` (higher runs first), then registration order. Handlers
  loaded from `handlers_modules` register in alphabetical order of function name, so set `priority=` when order matters.
  Inside a handler, call `msg.continue_handling()` to fall through to the next matching handler or `msg.stop_handling()`
  to stop. Both work by raising, so nothing after the call runs and a bare `except Exception` around them swallows
  them. `WhatsApp(continue_handling=True)` flips the default for all handlers.
  `msg.shared_data` is a dict shared by every handler that sees the same update.
- Decorators exist for every update type: `on_message`, `on_callback_button`, `on_callback_selection`,
  `on_message_status`, `on_flow_completion`, `on_flow_request`, `on_template_status_update`, `on_call_*`,
  `on_edited_message`, `on_deleted_message`, `on_raw_update` (every update as raw JSON, in addition to the typed handlers: use it for fields pywa has no handler
  for) and more.
- Filters combine with `&`, `|`, `~`: `filters.text`, `filters.image | filters.video`, `filters.command("start")`,
  `filters.startswith("item:")`, `filters.matches("yes", "no")` (any option), `filters.regex(...)`,
  `filters.from_users(...)`, `filters.reply`, `filters.forwarded`, `filters.unsupported`. Write your own with
  `@filters.new` on a function or `filters.new(lambda wa, msg: ...)`. Prefer filters over `if` chains.
- **Always filter handlers that read `msg.text`** (`filters.text`): it is `None` for media.
- Handlers can be added and removed at runtime: `wa.add_handlers(handlers.MessageHandler(callback=..., filters=...,
  priority=100))` and `wa.remove_handlers(handler, silent=True)` (maintenance mode, feature toggles, per-user flows).
- Typed button data: subclass `types.CallbackData` as a dataclass (**without** `kw_only`, positional fields, 200 chars
  max, `str`/`int`/`bool`/`float`/str-`Enum`), send it as `callback_data=Item(id=1)` and receive it typed with
  `@wa.on_callback_button(factory=Item)` -> `clb.data.id`. The match filter is added automatically.

## Replying

- Reply to the update you got: `msg.reply(text, header=, footer=, buttons=)`, `msg.reply_image(...)`, `reply_document`,
  `reply_location`, `reply_template`, `msg.react("✅")`. Unprompted: `wa.send_message(to=, text=)`, `send_image`,
  `send_template`, ... User updates (messages, callbacks, statuses) have these shortcuts, so you rarely need `wa.send_*` inside a handler.
- Media arguments accept a URL, file path, `bytes`, a file-like object, a media ID or a `types.Media`. Upload once and
  reuse the returned media ID instead of re-uploading per user.
- `msg.indicate_typing()` marks the message as read and shows "typing..." for up to 25 s. Call it first when the reply
  takes more than a moment. `msg.mark_as_read()` does only the first part.
- **`msg.from_user.wa_id` can be `None`** (users with a username). Use `msg.reply(...)` or `msg.from_user.bsuid` /
  `.preferred_id` instead of building `to=` from a phone number.
- `buttons=` takes up to **3** `types.Button(title=, callback_data=)` (title <= 20 chars), a `types.URLButton`, a
  `types.FlowButton`, or a `types.SectionList(button_title=, sections=[types.Section(title=, rows=[
  types.SectionRow(title=, callback_data=, description=)])])` (<= 10 rows in total). Text <= 4096 chars, header and
  footer <= 60, and both are shown only when `buttons` is set. Markdown (`*bold*`, `_italic_`) works in `text` and
  captions, not in the header or footer. Also accepted: `types.VoiceCallButton`, `types.CallPermissionRequestButton`.
- `tracker="order-42"` (or a `CallbackData`, <= 512 chars) on a send comes back on the `MessageStatus` updates for that
  message, which is how you correlate deliveries without storing message IDs. `filters.with_tracker` selects them.
- **Failures arrive both ways.** Some are raised on send as `errors.WhatsAppError` subclasses (invalid arguments,
  rejected requests), others only arrive later as a failed `MessageStatus` (for example a closed 24 h window or a bad
  media URL). Handle both: register `@wa.on_message_status(filters.failed)` (log `status.error`), or
  `filters.failed_with(errors.ReEngagementMessage)` for one kind.

## Conversations (listeners)

```python
sent = await msg.reply("How old are you?", buttons=[types.Button(title="Cancel", callback_data="cancel")])
try:
    age = await sent.wait_for_reply(
        filters=filters.text & filters.new(lambda _, m: m.text.isdigit()),
        cancelers=filters.callback_button & filters.matches("cancel"),
        timeout=60,
    )
except types.ListenerTimeout: ...
except types.ListenerCanceled: ...
```

Siblings: `wait_for_click`, `wait_for_selection`, `wait_until_delivered`, `wait_until_read`, `wait_for_location`,
`wait_for_contact_info` (the last two on the matching request message); the low-level form is `wa.listen(to=..., filters=..., cancelers=..., timeout=...)`.

- **Always pass `timeout`**: an abandoned conversation otherwise stays in memory forever.
- A `filters=` that rejects an answer (for example `filters.matches("small", "large")`) makes the user wait in silence
  until the timeout. To tell them their answer is invalid, accept `filters.text`, validate inside a loop and ask again.
- With the `wait_*` shortcuts, other messages from that user during the wait are swallowed (`ignore_updates=True`, the
  default). Pass `ignore_updates=False`, or use `wa.listen`, to let them fall through to your handlers (call
  `update.stop_handling()` inside a filter or canceler to prevent that).
- Listeners are in-memory, so they need exactly one process (`--workers > 1` raises `RuntimeError`).

## WhatsApp rules that surprise people

- **Free-form messages only work inside the 24-hour customer-service window** (the user wrote to you in the last 24 h).
  Outside it only an approved template can be sent (`wa.send_template`). Meta decides approval,
  category and quality; a rejected template must be changed and resubmitted. React to
  `@wa.on_template_status_update`.
- Templates: build them with `pywa.types.templates` (`Template`, `BodyText`, `Buttons`, ...), keep the component
  variables and make `params` from them (`body.params(name="Jane")`) so values match the definition.
- Flows: build the JSON with `pywa.types.flows` (`FlowJSON`, `Screen`, ...), `wa.create_flow` + `wa.update_flow_json`
  (read `res.validation_errors`), send with `types.FlowButton`, read the answer in `@wa.on_flow_completion`.
  *Dynamic* Flows need an RSA key pair (`business_private_key=`, `uv add "pywa[cryptography]"`, upload the public key
  with `wa.set_business_public_key`) and `@wa.on_flow_request("/endpoint")` with `.on_init` / `.on_data_exchange`.
  Registering `on_flow_request` without a private key (or without the `cryptography` extra) raises `ValueError`, and the
  Flow endpoint must differ from `webhook_endpoint`. Use `05-loan-application-flow` as the reference.
- Per Meta's current docs, a test number can message at most 5 allow-listed recipients and a temporary token lasts 24 hours: use a
  system-user token for anything permanent.
- Never log or print tokens, secrets or message contents. Log with `wa.logger` (tagged per update).
  `--log-level debug|trace` logs users' phone numbers and message text: never use it in production.

## Verify changes

You cannot receive real WhatsApp messages without a tunnel, and you do not need one to test a handler: feed a webhook
payload to the client and capture what it sends.

- `main.py` must import cleanly and `uv run pywa dev` must start. Check outbound calls with
  `uv run --env-file .env pywa send text "hi" --to <number>` (put positionals before `--to`; also `image`, `document`, `location`, ...).
- Offline test: build a `messages` webhook JSON (`object`: `whatsapp_business_account`, `entry[0].changes[0]` with
  `field: messages`, `value.metadata.phone_number_id` equal to the client's `phone_id`, and `value.contacts[0]` with
  `wa_id`, `user_id` (a BSUID such as `US.123`, **required**: without it the update is dropped with "Failed to process
  update") and `profile.name`; if the client has a
  `waba_id`, `entry[0].id` must equal it too, or pass `filter_updates=False`), call
  `wa.webhook_update_handler(payload_bytes)` (skips signature validation; `await` it in async, it returns after the
  handler has finished; give the client a dummy `token`, and vary the message id or pass `skip_duplicate_updates=False`,
  since an identical payload is skipped the second time), and monkeypatch `httpx.Client.send` (`httpx.AsyncClient.send` for async) to record the Graph
  API requests. Assert on the recorded request bodies. A dropped update shows up with `--log-level debug`.
- There is no test suite yet. Add `tests/` with pytest when you add behavior.

## Deploy

Any host that serves the bot over public https works (`pywa run --host 0.0.0.0` behind a TLS proxy). To host it on
Pywa Cloud (https://pywa.cloud, docs for agents: https://docs.pywa.cloud/llms.txt):

- Once: `uv run pywa login` (the CLI comes with `pywa[server]`). Then `uv run pywa deploy` from the project root.
  Logs: `uv run pywa cloud logs`. Status: `uv run pywa cloud status`.
- Pywa Cloud sets `PYWA_TOKEN`, `PYWA_PHONE_ID` and `PYWA_WABA_ID` itself once a number is connected (and
  `PYWA_APP_ID`, `PYWA_APP_SECRET` when it has them), so do not set them. Your own secrets:
  `uv run pywa cloud env set KEY --secret`. After changing variables or the number, run `uv run pywa deploy` again.
- Signing up, approving `pywa login` and connecting the number (`uv run pywa cloud connect`) need the user. Ask them.
"""

_AGENTS_EXTRA_EXAMPLE = """
## About this example

Downloaded with `pywa new examples`. README.md in this folder is the source of truth for what the bot does and how
to run it: some examples need a one-time setup script (templates, Flows) or bring their own server instead of
`pywa run`. Treat the code as a reference to adapt, not as vetted production code.
"""


def build_agents_md(is_example: bool = False) -> str:
    """Render the AGENTS.md written into generated projects and downloaded examples."""
    if not is_example:
        return PROJECT_AGENTS_MD
    head, deploy = PROJECT_AGENTS_MD.split("## Deploy\n", 1)
    return f"{head}{_AGENTS_EXTRA_EXAMPLE.lstrip()}\n## Deploy\n{deploy}"


def write_agent_files(dest: pathlib.Path, is_example: bool) -> None:
    """Write `AGENTS.md` unless it exists (the user's own agent instructions win)."""
    agents_md = dest / "AGENTS.md"
    if not agents_md.exists():
        agents_md.write_text(build_agents_md(is_example), encoding="utf-8")


def _project_pyproject(out_path: pathlib.Path) -> str:
    name = re.sub(r"[^a-z0-9]+", "-", out_path.resolve().name.lower()).strip("-")
    return (
        "[project]\n"
        f'name = "{name or "my-bot"}"\n'
        'version = "0.1.0"\n'
        'requires-python = ">=3.10"\n'
        'dependencies = ["pywa[server]", "python-dotenv"]\n'
    )


def generate_code(target: str | None, is_async: bool, out_path: pathlib.Path) -> None:
    if target in [None, "project"]:
        code = DEFAULT_PROJECT if is_async else async_code_to_sync(DEFAULT_PROJECT)
        files = {
            "main.py": code,
            "pyproject.toml": _project_pyproject(out_path),
            ".env.example": PROJECT_ENV_EXAMPLE,
            ".gitignore": PROJECT_GITIGNORE,
        }
        existing = [out_path / name for name in files if (out_path / name).exists()]
        if existing:
            print(
                f"❌ Error: File '{existing[0]}' already exists. Aborting to prevent overwrite. Use --out to specify a different output directory or remove the existing file."
            )
            return
        out_path.mkdir(parents=True, exist_ok=True)
        for name, content in files.items():
            (out_path / name).write_text(content, encoding="utf-8")
        write_agent_files(out_path, is_example=False)
        print(f"✅ Created new Pywa project at {out_path.resolve()}")
        print(f"   cd {out_path} && uv sync && cp .env.example .env && uv run pywa dev")


def _fetch_examples_manifest(ref: str) -> list[dict]:
    """Fetch the `examples/examples.json` manifest from GitHub at the given ref (branch/tag)."""
    url = f"{GITHUB_RAW_BASE}/{GITHUB_REPO}/{ref}/examples/examples.json"
    try:
        response = httpx.get(url, timeout=15, follow_redirects=True)
        response.raise_for_status()
    except httpx.HTTPError as e:
        raise PywaCLIException(
            f"Failed to fetch the examples list from GitHub (ref={ref!r}): {e}"
        ) from e
    return response.json()


def list_examples(ref: str) -> None:
    """Print all available examples, fetched from the examples.json manifest on GitHub.

    Starters (production-style projects) come first, then recipes (one pywa feature each).
    """
    examples = _fetch_examples_manifest(ref)
    print(f"\n📚 Available pywa examples ({ref}):")
    for kind, heading in (
        ("starter", "Starters: production-style projects (async)"),
        ("recipe", "Recipes: one pywa feature each"),
    ):
        group = [e for e in examples if e.get("kind", "recipe") == kind]
        if not group:
            continue
        print(f"\n{heading}")
        print("-" * 40)
        for example in group:
            print(f"{example['emoji']}  {example['slug']} — {example['title']}")
            print(f"    feature: {example['feature']}")
            print(f"    {example['description']}")
            print()
    print("Download one with: pywa new examples <slug> [--async] [-o ./path]")


def download_example(
    name: str, is_async: bool, out_path: pathlib.Path, ref: str
) -> None:
    """
    Download a single example bot's files from GitHub into `out_path/<name>`.

    Every example ships written with `pywa_async`. When `is_async` is False (the default), each
    downloaded `.py` file is converted to synchronous `pywa` code with `async_code_to_sync`.
    """
    examples = _fetch_examples_manifest(ref)
    by_slug = {example["slug"]: example for example in examples}
    if name not in by_slug:
        raise PywaCLIException(
            f"Unknown example {name!r}. Run `pywa new examples` to see the available examples."
        )
    if by_slug[name].get("async_only") and not is_async:
        # Starters rely on async libraries and `asyncio`, which the text-based sync conversion can't translate.
        print(f"ℹ️  {name!r} is async-only: downloading the async version.")
        is_async = True

    tree_url = f"{GITHUB_API_BASE}/{GITHUB_REPO}/git/trees/{ref}?recursive=1"
    try:
        tree_response = httpx.get(tree_url, timeout=30, follow_redirects=True)
        tree_response.raise_for_status()
    except httpx.HTTPError as e:
        raise PywaCLIException(
            f"Failed to fetch the repository file tree from GitHub: {e}"
        ) from e

    prefix = f"examples/{name}/"
    paths = [
        item["path"]
        for item in tree_response.json().get("tree", [])
        if item["type"] == "blob" and item["path"].startswith(prefix)
    ]
    if not paths:
        raise PywaCLIException(f"No files found for example {name!r} at ref {ref!r}.")

    dest_dir = out_path / name
    if dest_dir.exists() and any(dest_dir.iterdir()):
        raise PywaCLIException(
            f"Directory '{dest_dir}' already exists and is not empty. "
            "Use --out to choose a different location."
        )
    dest_dir.mkdir(parents=True, exist_ok=True)

    for path in paths:
        raw_url = f"{GITHUB_RAW_BASE}/{GITHUB_REPO}/{ref}/{path}"
        try:
            file_response = httpx.get(raw_url, timeout=30, follow_redirects=True)
            file_response.raise_for_status()
        except httpx.HTTPError as e:
            raise PywaCLIException(f"Failed to download '{path}': {e}") from e

        dest_file = dest_dir / path[len(prefix) :]
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        if path.endswith(".py") and not is_async:
            dest_file.write_text(
                async_code_to_sync(file_response.text), encoding="utf-8"
            )
        else:
            dest_file.write_bytes(file_response.content)

    write_agent_files(dest_dir, is_example=True)

    print(
        f"✅ Downloaded example {name!r} ({'async' if is_async else 'sync'}) to {dest_dir.resolve()}"
    )
    print(f"   cd {dest_dir} && uv sync && cp .env.example .env")


CLOUD_COMMANDS = ("cloud", "login", "logout", "whoami", "deploy")
# Shown in `pywa --help` without importing `pywa_cloud_cli`; the real parsers replace them when one is run.
_CLOUD_HELP = {
    "cloud": "Manage your Pywa Cloud bots (see `pywa cloud --help`)",
    "login": "Log in to Pywa Cloud",
    "logout": "Forget the stored Pywa Cloud login",
    "whoami": "Show the current Pywa Cloud login",
    "deploy": "Build and deploy this folder to a Pywa Cloud bot",
}


def _import_cloud_cli():
    """Import `pywa_cloud_cli` (part of `pywa[server]`) only when a cloud command is used, to keep the CLI fast."""
    try:
        import pywa_cloud_cli
    except ModuleNotFoundError as e:
        if e.name != "pywa_cloud_cli":
            raise  # a broken install: show its real error
        raise PywaCLIException(
            "This needs the Pywa Cloud CLI: install `pywa[server]` or `pywa-cloud-cli`."
        ) from None
    return pywa_cloud_cli


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="pywa",
        description="Pywa CLI - A command-line toolkit to run, test, and manage Pywa WhatsApp applications.",
        epilog=(
            "Examples:\n"
            "  pywa dev                          # Run the app in development mode with auto-reload\n"
            "  pywa run                          # Run the app in production mode\n"
            "  pywa new --async -o ./my_bot      # Create a new async Pywa project\n"
            '  pywa send text "Hello" --to 123   # Send a text message to a user\n'
            "  pywa deploy                       # Host the bot on Pywa Cloud (see `pywa cloud --help`)"
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--version",
        "-v",
        action="version",
        version="%(prog)s " + pywa_version,
    )

    subparsers = parser.add_subparsers(
        dest="command", required=True, help="Available commands"
    )

    # ==========================================
    # SERVE PARSER (Shared logic for run/dev)
    # ==========================================
    serve_parser = argparse.ArgumentParser(add_help=False)
    serve_parser.add_argument(
        "path",
        nargs="?",
        type=str,
        help="Path to the python file containing the WhatsApp instance (e.g., 'main.py').",
    )
    serve_parser.add_argument(
        "--host",
        type=str,
        default="127.0.0.1",
        help="Bind socket to this host. Default: 127.0.0.1",
    )
    serve_parser.add_argument(
        "--port", type=int, default=8000, help="Bind socket to this port. Default: 8000"
    )
    serve_parser.add_argument(
        "--app",
        type=str,
        help="The explicit variable name of the WhatsApp instance (e.g., 'wa').",
    )
    serve_parser.add_argument(
        "--entrypoint",
        type=str,
        help="Explicit entrypoint string (e.g., 'main:wa'). Overrides `path` and `--app`.",
    )

    serve_parser.add_argument(
        "--log-level",
        type=str,
        choices=["critical", "error", "warning", "info", "debug", "trace"],
        help="Log level. Default: info, unless your app configured the `pywa` logger or the root logger itself. "
        "`debug` and `trace` may include personal data from your users.",
    )
    serve_parser.add_argument(
        "--access-log",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable/Disable pywa's access log: one line per handled update or Flow request "
        "(e.g. `Message(text) wamid.X -> callback (0.5ms)`). Default: on, unless your app configured "
        "the `pywa.access` logger itself.",
    )
    serve_parser.add_argument(
        "--log-format",
        type=str,
        choices=LOG_FORMATS,
        help="Log line format. `json` prints one JSON object per line (for log aggregators). "
        "Default: text. Ignored if your app configured logging handlers itself.",
    )
    serve_parser.add_argument(
        "--http-log",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable/Disable uvicorn's raw HTTP request log (e.g. `POST /webhook 200`), "
        "including requests that never become updates. Default: off.",
    )
    serve_parser.add_argument("--ssl-keyfile", type=str, help="SSL key file.")
    serve_parser.add_argument(
        "--ssl-certfile",
        type=str,
        help="SSL certificate file.",
    )

    # --- RUN PARSER ---
    run_parser = subparsers.add_parser(
        "run",
        parents=[serve_parser],
        help="Run the client in production mode.",
        description="Run the Pywa WhatsApp client in production mode using a high-performance ASGI server.",
        epilog=(
            "Examples:\n"
            "  pywa run\n"
            "  pywa run my_bot.py\n"
            "  pywa run my_bot.py --app wa\n"
            "  pywa run --port 8080 --host mydomain.com\n"
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    run_parser.add_argument(
        "--workers",
        type=int,
        help="Number of worker processes.",
    )
    run_parser.add_argument(
        "--proxy-headers",
        action=argparse.BooleanOptionalAction,
        help="Enable/Disable X-Forwarded-Proto, X-Forwarded-For to populate url scheme and remote address info.",
    )
    run_parser.add_argument(
        "--forwarded-allow-ips",
        type=str,
        help="Comma separated list of IPs to trust with proxy headers. The literal '*' means trust everything.",
    )
    run_parser.add_argument(
        "--timeout-keep-alive",
        type=int,
        help="Close Keep-Alive connections if no new data is received within this timeout (in seconds).",
    )

    # --- DEV PARSER ---
    dev_parser = subparsers.add_parser(
        "dev",
        parents=[serve_parser],
        help="Run the client in development mode with auto-reload enabled.",
        description="Run the Pywa WhatsApp client in development mode. Automatically reloads the server when code changes are detected.",
        epilog=(
            "Examples:\n"
            "  pywa dev\n"
            "  pywa dev my_bot.py\n"
            "  pywa dev my_bot.py --reload-dir ./src"
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    dev_parser.add_argument(
        "--reload",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable auto-reload. Default: True",
    )
    dev_parser.add_argument(
        "--reload-dir",
        action="append",
        dest="reload_dirs",
        type=str,
        help="Set reload directories explicitly, instead of using the current working directory.",
    )
    dev_parser.add_argument(
        "--reload-delay",
        type=float,
        help="Delay between previous and next check if application needs to be reloaded.",
    )
    dev_parser.add_argument(
        "--tunnel",
        action="store_true",
        help="Relay a Pywa Cloud bot's live webhooks to this machine (included in `pywa[server]`; needs a login). "
        "Starts your code with the bot's live WhatsApp credentials (PYWA_TOKEN, PYWA_PHONE_ID, ...), "
        "replacing any you have set.",
    )
    dev_parser.add_argument(
        "--bot",
        dest="tunnel_bot_id",
        default=None,
        help="With --tunnel: the Pywa Cloud bot id (defaults to the bot this folder is linked to).",
    )
    dev_parser.add_argument(
        "--cloud-env",
        dest="tunnel_inject_env",
        action="store_true",
        help="With --tunnel: also load the bot's own env vars and secrets from Pywa Cloud (variables you already set win).",
    )

    # ==========================================
    # SEND PARSER
    # ==========================================
    send_common_parser = argparse.ArgumentParser(add_help=False)
    send_common_parser.add_argument(
        "--to",
        nargs="+",
        required=True,
        help="One or multiple recipient phone numbers/IDs (space separated)",
    )
    send_common_parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Delay in seconds between sending messages (default: 0)",
    )
    send_common_parser.add_argument(
        "--reply-to", dest="reply_to_message_id", help="Message ID to reply to"
    )
    send_common_parser.add_argument(
        "--token", default=os.environ.get("PYWA_TOKEN"), help="WhatsApp Cloud API Token"
    )
    send_common_parser.add_argument(
        "--phone-id", default=os.environ.get("PYWA_PHONE_ID"), help="WhatsApp Phone ID"
    )
    send_common_parser.add_argument(
        "--verbose",
        action="store_true",
        help="Display debug logs from Pywa",
    )

    send_parser = subparsers.add_parser(
        "send",
        help="Send messages to users",
        description="Send messages directly from the command line. Useful for testing, notifications, or basic scripting.",
        epilog=(
            "Authentication Note:\n"
            "  You must provide credentials using --token and --phone-id,\n"
            "  or by setting the `PYWA_TOKEN` and `PYWA_PHONE_ID` environment variables.\n\n"
            "Examples:\n"
            '  pywa send text "Hello there" --to 1234567890\n'
            '  pywa send image --to 1234567890 ./cat.jpg --caption "Cute cat"\n'
            "  pywa send video --to 1234567890 https://example.com/video.mp4\n"
            '  pywa send document --to 1234567890 ~/Documents/passport.pdf --filename "My Passport"\n'
            '  pywa send location --to 1234567890 37.7749 -122.4194 --name "San Francisco"'
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    send_subparsers = send_parser.add_subparsers(
        dest="send_type", required=True, help="Type of message to send"
    )

    # Text
    send_text = send_subparsers.add_parser(
        "text", parents=[send_common_parser], help="Send a text message"
    )
    send_text.add_argument("text", help="The text message body")
    send_text.add_argument(
        "--preview-url",
        action="store_true",
        help="Enable URL preview if text contains links",
    )

    # Location
    send_loc = send_subparsers.add_parser(
        "location", parents=[send_common_parser], help="Send a location"
    )
    send_loc.add_argument("latitude", type=float, help="Latitude coordinate")
    send_loc.add_argument("longitude", type=float, help="Longitude coordinate")
    send_loc.add_argument("--name", help="Name of the location")
    send_loc.add_argument("--address", help="Address of the location")

    class MediaConfig(TypedDict, total=False):
        caption: bool
        aliases: list[str]
        extra: list[tuple[str, dict[str, str]]]

    media_configs: dict[str, MediaConfig] = {
        "image": {"caption": True, "aliases": ["img", "pic"]},
        "video": {"caption": True, "aliases": ["vid"]},
        "document": {
            "caption": True,
            "aliases": ["doc"],
            "extra": [("--filename", {"help": "Optional filename to display"})],
        },
        "audio": {
            "caption": False,
            "aliases": ["aud"],
            "extra": [
                ("--is-voice", {"action": "store_true", "help": "Send as a voice note"})
            ],
        },
        "voice": {
            "caption": False,
            "aliases": [],
        },
        "sticker": {"caption": False, "aliases": []},
    }

    media_common_parser = argparse.ArgumentParser(
        add_help=False, parents=[send_common_parser]
    )
    media_common_parser.add_argument("media", help="Path/URL/ID of the media to send")
    media_common_parser.add_argument("--mime-type", help="Optional MIME type")

    for m_type, config in media_configs.items():
        p = send_subparsers.add_parser(
            m_type,
            parents=[media_common_parser],
            help=f"Send a {m_type}",
            aliases=config.get("aliases", []),
        )

        if config.get("caption"):
            p.add_argument("--caption", help=f"{m_type.capitalize()} caption")

        for arg_name, arg_kwargs in config.get("extra", []):
            p.add_argument(arg_name, **arg_kwargs)  # ty:ignore[invalid-argument-type]

    # ==========================================
    # NEW PARSER
    # ==========================================
    new_common_parser = argparse.ArgumentParser(add_help=False)
    new_common_parser.add_argument(
        "--async",
        action="store_true",
        dest="is_async",
        help="Generate an asynchronous code",
    )

    new_common_parser.add_argument(
        "--out",
        "-o",
        type=pathlib.Path,
        default=pathlib.Path.cwd(),
        help="Output directory path (default: current directory '.')",
    )
    new_parser = subparsers.add_parser(
        "new",
        help="Create a new Pywa project",
        parents=[new_common_parser],
        description="Initialize a new Pywa project with ready-to-use boilerplate code.",
        epilog=(
            "Examples:\n"
            "  pywa new                            # Create a sync project in the current directory\n"
            "  pywa new --async                    # Create an async project in the current directory\n"
            "  pywa new project -o ./my_bot        # Create a sync project in a specific directory\n"
            "  pywa new examples                   # List the official example bots\n"
            "  pywa new examples 01-message-router # Download an example bot\n"
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    new_subparsers = new_parser.add_subparsers(dest="target", required=False)
    new_subparsers.add_parser(
        "project",
        parents=[new_common_parser],
        help="Create a new Pywa project (default)",
    )
    examples_parser = new_subparsers.add_parser(
        "examples",
        parents=[new_common_parser],
        help="Browse and download the official pywa starters and recipes from GitHub",
        description=(
            "List the official pywa example bots, or download one into a local directory. "
            "Every example is fetched from https://github.com/david-lev/pywa/tree/master/examples."
        ),
        epilog=(
            "Examples:\n"
            "  pywa new examples                                # List all available examples\n"
            "  pywa new examples ai-assistant                    # Download a starter (async) into ./ai-assistant\n"
            "  pywa new examples 01-message-router               # Download a recipe (sync) into ./01-message-router\n"
            "  pywa new examples 01-message-router --async       # Download the async version\n"
            "  pywa new examples 01-message-router -o ./my-bot   # Download into a specific directory\n"
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    examples_parser.add_argument(
        "name",
        nargs="?",
        help="The example slug to download (omit to list all available examples).",
    )
    examples_parser.add_argument(
        "--ref",
        default="master",
        help="Git branch/tag to fetch the example from (default: master).",
    )

    # ==========================================
    # CLOUD (provided by the `pywa-cloud-cli` package, part of `pywa[server]`)
    # Imported only when a cloud command is used: the import costs ~100-200 ms.
    # ==========================================
    cloud_cli = None
    if len(sys.argv) > 1 and sys.argv[1] in CLOUD_COMMANDS:
        try:
            cloud_cli = _import_cloud_cli()
        except PywaCLIException as e:
            print(f"❌ Error: {e}")
            sys.exit(1)
        cloud_cli.register(subparsers)
        cloud_cli.register_shallow(
            subparsers, [c for c in CLOUD_COMMANDS if c != "cloud"]
        )
    else:  # only for `pywa --help`: a cloud command being run is handled above
        for name, help_text in _CLOUD_HELP.items():
            subparsers.add_parser(name, help=help_text)

    # --- EXECUTION ---
    argv = sys.argv[1:]
    if not argv:
        # A bare `pywa` shows its help instead of "the following arguments are required: command".
        parser.print_help()
        return
    if argv == ["cloud"]:
        # Same for a bare `pywa cloud`, instead of "the following arguments are required: <command>".
        argv = ["cloud", "--help"]
    args = parser.parse_args(argv)

    if cloud_cli is not None and args.command in CLOUD_COMMANDS:
        cloud_cli.dispatch(args)
        return

    try:
        if args.command in ["run", "dev"]:
            target_path = (
                pathlib.Path(args.path) if getattr(args, "path", None) else None
            )
            app_args = {
                "command": args.command,
                "path": target_path,
                "app": getattr(args, "app", None),
                "entrypoint": getattr(args, "entrypoint", None),
            }

            tunnel_keys = {"tunnel", "tunnel_bot_id", "tunnel_inject_env"}
            exclude_keys = app_args.keys() | tunnel_keys
            uvicorn_kwargs = {
                k: v for k, v in vars(args).items() if k not in exclude_keys
            }

            if getattr(args, "tunnel", False):
                # Before the server starts: this puts the bot's real credentials into the environment,
                # which the app (and any `--reload` subprocess) inherits.
                _import_cloud_cli().start_dev_tunnel(
                    pathlib.Path.cwd(),
                    args.tunnel_bot_id,
                    uvicorn_kwargs.get("port", 8000),
                    uvicorn_kwargs.get("host", "127.0.0.1"),
                    inject_env=args.tunnel_inject_env,
                )

            if uvicorn_kwargs.get("reload_dirs"):
                uvicorn_kwargs["reload_dirs"] = [
                    str(pathlib.Path(d).resolve())
                    for d in uvicorn_kwargs["reload_dirs"]
                ]

            serve_application(**app_args, **uvicorn_kwargs)

        elif args.command == "send":
            send_messages(**vars(args))

        elif args.command == "new":
            if args.target == "examples":
                if args.name:
                    download_example(
                        name=args.name,
                        is_async=args.is_async,
                        out_path=args.out,
                        ref=args.ref,
                    )
                else:
                    list_examples(ref=args.ref)
            else:
                generate_code(
                    target=args.target, is_async=args.is_async, out_path=args.out
                )
    # top-level CLI error boundary: report and exit, don't crash
    except Exception as e:  # noqa: BLE001
        _print_error(e)
        sys.exit(1)


def _print_error(error: Exception) -> None:
    """Print the CLI error line; never crash on consoles that can't encode the emoji (e.g. cp1252)."""
    line = f"❌ Error: {error}"
    try:
        print(line)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "ascii"
        print(line.encode(encoding, errors="replace").decode(encoding))


if __name__ == "__main__":
    main()
