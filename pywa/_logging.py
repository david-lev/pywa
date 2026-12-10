"""Internal logging infrastructure shared by the sync and async ``Server``/CLI implementations."""

from __future__ import annotations

import contextlib
import contextvars
import dataclasses
import datetime
import enum
import hashlib
import json
import logging
import os
import re
import sys
import time
import warnings
from collections.abc import Generator
from typing import TYPE_CHECKING, TextIO, cast

from .errors import ThrottlingError

if TYPE_CHECKING:
    import httpx

TRACE = 5
logging.addLevelName(TRACE, "TRACE")

ENV_LOG_LEVEL = "PYWA_LOG_LEVEL"
"""
Environment variable used to pass the resolved log level across a process boundary
- e.g. to a uvicorn ``--reload``/multi-worker subprocess that re-imports the app fresh
and would otherwise never see the level chosen in the parent process.
"""

ENV_ACCESS_LOG = "PYWA_ACCESS_LOG"
"""Same as :data:`ENV_LOG_LEVEL`, for the ``--access-log`` flag (``"1"``/``"0"``)."""

ENV_LOG_FORMAT = "PYWA_LOG_FORMAT"
"""Same as :data:`ENV_LOG_LEVEL`, for the ``--log-format`` flag."""

ENV_LOG_PID = "PYWA_LOG_PID"
"""Same as :data:`ENV_LOG_LEVEL`: ``"1"`` to show the process id in log lines (multiple workers)."""

LOG_FORMATS = ("text", "json")

access_logger = logging.getLogger("pywa.access")
"""
pywa's access log: one INFO line per handled update or Flow request. Silence it with
``logging.getLogger("pywa.access").setLevel(logging.WARNING)``.
"""

_LEVEL_NAMES: dict[str, int] = {
    "critical": logging.CRITICAL,
    "error": logging.ERROR,
    "warning": logging.WARNING,
    "info": logging.INFO,
    "debug": logging.DEBUG,
    "trace": TRACE,
}

_LEVEL_COLORS: dict[int, str] = {
    TRACE: "\x1b[2;37m",  # dim white
    logging.DEBUG: "\x1b[36m",  # cyan
    logging.INFO: "\x1b[32m",  # green
    logging.WARNING: "\x1b[33m",  # yellow
    logging.ERROR: "\x1b[31m",  # red
    logging.CRITICAL: "\x1b[1;41m",  # bold on red
}
_CTX_COLOR = "\x1b[35m"  # magenta, for the [hash] [endpoint] prefix
_RESET = "\x1b[0m"
_DIM = "\x1b[2m"

_CONSOLE_HANDLER_ATTR = "_pywa_console_handler"


def get_update_hash(update_bytes: bytes | bytearray) -> str:
    """Return a short, stable hash for an incoming raw webhook update body."""
    return hashlib.blake2s(update_bytes, digest_size=16).hexdigest()


def display_update_hash(update_hash: str) -> str:
    """Truncate a full update hash to a short, human-friendly form for logs."""
    return update_hash[:8]


def _context_prefix(update_hash: str | None, endpoint: str | None) -> str:
    """Build the ``"[hash] [endpoint] "`` text prefix, or ``""`` if there's no hash."""
    if not update_hash:
        return ""
    tag = f"[{display_update_hash(update_hash)}]"
    if endpoint and endpoint != "/":
        tag = f"{tag} [{endpoint}]"
    return f"{tag} "


def _tag(msg, kwargs, update_hash: str | None, endpoint: str | None):
    extra = kwargs.setdefault("extra", {})
    extra.setdefault("update_hash", update_hash)
    extra.setdefault("endpoint", endpoint)
    return f"{_context_prefix(update_hash, endpoint)}{msg}", kwargs


class _UpdateLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        extra = self.extra or {}
        return _tag(
            msg,
            kwargs,
            cast("str | None", extra.get("update_hash")),
            cast("str | None", extra.get("endpoint")),
        )


def bind_update_logger(
    logger: logging.Logger, update_hash: str | None, endpoint: str | None
) -> logging.LoggerAdapter:
    return _UpdateLoggerAdapter(
        logger, {"update_hash": update_hash, "endpoint": endpoint}
    )


_current_update: contextvars.ContextVar[tuple[str, str | None] | None] = (
    contextvars.ContextVar("pywa_current_update", default=None)
)


@contextlib.contextmanager
def update_context(update_hash: str, endpoint: str | None) -> Generator[None]:
    """Tag the lines of :func:`get_context_logger` loggers with this update while inside (per thread/task)."""
    token = _current_update.set((update_hash, endpoint))
    try:
        yield
    finally:
        _current_update.reset(token)


class _ContextLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        current = _current_update.get()
        if current is None:
            return msg, kwargs
        return _tag(msg, kwargs, *current)


def get_context_logger(name: str) -> logging.LoggerAdapter:
    """A logger that tags its lines with the update being handled, if any."""
    return _ContextLoggerAdapter(logging.getLogger(name), {})


def access_log_from_env() -> bool | None:
    """The ``--access-log`` flag passed through :data:`ENV_ACCESS_LOG` (``None`` if it wasn't given)."""
    value = os.environ.get(ENV_ACCESS_LOG)
    return None if value is None else value != "0"


def _set_env(name: str, value: str | None) -> None:
    if value is None:
        os.environ.pop(name, None)
    else:
        os.environ[name] = value


def export_logging_env(
    *,
    level: str | int | None = None,
    access_log: bool | None = None,
    log_format: str | None = None,
    show_pid: bool = False,
) -> None:
    """Pass the chosen logging options to the processes that serve the app (options not chosen are unset)."""
    _set_env(ENV_LOG_LEVEL, None if level is None else str(level))
    _set_env(
        ENV_ACCESS_LOG, None if access_log is None else ("1" if access_log else "0")
    )
    _set_env(ENV_LOG_FORMAT, log_format)
    _set_env(ENV_LOG_PID, "1" if show_pid else None)


def setup_console_logging_from_env() -> None:
    """:func:`setup_console_logging` with the options from :func:`export_logging_env`."""
    setup_console_logging(
        os.environ.get(ENV_LOG_LEVEL),
        access_log=access_log_from_env(),
        log_format=os.environ.get(ENV_LOG_FORMAT),
        show_pid=os.environ.get(ENV_LOG_PID) == "1",
    )


def current_log_summary() -> tuple[str, bool]:
    """The pywa log level name and whether the access log is on, as currently in effect."""
    level = logging.getLogger("pywa").getEffectiveLevel()
    return logging.getLevelName(level).lower(), access_logger.isEnabledFor(logging.INFO)


def describe_raw_update(raw: dict) -> str:
    """Short, PII-free description of a raw webhook payload; never raises on odd shapes."""
    try:
        change = raw["entry"][0]["changes"][0]
        return f"field={change['field']} waba={raw['entry'][0]['id']}"
    except (KeyError, IndexError, TypeError):
        return "field=<unknown>"


def describe_update(update: object) -> str:
    """
    A PII-free one-liner for a constructed update, e.g. ``Message(text) wamid.…a1b2c3d4``.

    Only the class name, the update's own ``_log_label`` (an enum value, if any) and the
    tail of the message id are used - never user names, phone numbers or message content.
    """
    name = type(update).__name__
    label = getattr(update, "_log_label", None)
    if label:
        name = f"{name}({label})"
    ident = getattr(update, "id", None)
    if isinstance(ident, str) and ident.startswith("wamid."):
        # the start of a real `wamid` is base64 of the user's phone number or BSUID: keep only the tail
        body = ident.removeprefix("wamid.")
        return f"{name} wamid.{body if len(body) <= 8 else '…' + body[-8:]}"
    return name


def _is_empty(value: object) -> bool:
    return value is None or value in ("", b"", (), [], {})


def compact_repr(obj: object) -> str:
    """
    ``repr`` that drops ``None``/empty fields (``False`` is kept: it is a real value), so a
    dataclass with 30 optional fields prints only what is actually set.
    """
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        parts = [
            f"{f.name}={compact_repr(value)}"
            for f in dataclasses.fields(obj)
            if f.repr and not _is_empty(value := getattr(obj, f.name, None))
        ]
        return f"{type(obj).__name__}({', '.join(parts)})"
    if isinstance(obj, (list, tuple)):
        inner = ", ".join(compact_repr(v) for v in obj)
        return f"[{inner}]" if isinstance(obj, list) else f"({inner})"
    if isinstance(obj, datetime.datetime):
        return obj.isoformat()
    return repr(obj)


def _truncate(text: str, limit: int) -> str:
    return (
        text if len(text) <= limit else f"{text[:limit]}...(+{len(text) - limit} chars)"
    )


def describe_request(method: str, endpoint: str) -> str:
    """``"POST /123/messages"``, with any query string dropped (it may hold tokens)."""
    return f"{method.upper()} {str(endpoint).split('?', 1)[0]}"


_SECRET_KEYS = frozenset(
    {
        "client_secret",
        "app_secret",
        "access_token",
        "business_token",
        "verify_token",
        "token",
        "password",
        "authorization",
        "private_key",
    }
)
# `pin` and `code` are only secrets in requests: in a response, `code` is an error code
_REQUEST_SECRET_KEYS = _SECRET_KEYS | {"pin", "code", "fb_exchange_token"}


def _redact_secrets(obj: object, keys: frozenset[str] = _SECRET_KEYS) -> object:
    """Copy of ``obj`` with the values of secret-looking keys (tokens, secrets, passwords) masked."""
    if isinstance(obj, dict):
        return {
            k: "***"
            if isinstance(k, str) and k.lower() in keys
            else _redact_secrets(v, keys)
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return type(obj)(_redact_secrets(v, keys) for v in obj)
    return obj


def describe_request_kwargs(kwargs: dict, *, limit: int = 1000) -> str:
    """Compact, truncated view of the ``httpx`` request kwargs (uploads shown as ``<files>``, secrets masked)."""
    shown = {
        k: "<files>" if k == "files" else _redact_secrets(v, _REQUEST_SECRET_KEYS)
        for k, v in kwargs.items()
        if v not in (None, {}, [])
    }
    return _truncate(str(shown), limit)


def redact_response_text(text: str) -> str:
    """Mask the values of secret keys in a JSON response body (e.g. the tokens of an OAuth response)."""
    if not any(f'"{key}"' in text for key in _SECRET_KEYS):
        return text
    try:
        data = json.loads(text)
    except ValueError:
        return text
    return json.dumps(_redact_secrets(data), separators=(",", ":"), ensure_ascii=False)


_URL_SECRET_RE = re.compile(
    r"([?&](?:client_secret|app_secret|access_token|business_token|verify_token|fb_exchange_token|token|code|pin)=)[^&\s\"']+",
    re.IGNORECASE,
)


class _RedactHttpxUrls(logging.Filter):
    """Mask secrets in the query string of the request URLs ``httpx`` logs at INFO."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        redacted = _URL_SECRET_RE.sub(r"\1***", message)
        if redacted != message:
            record.msg, record.args = redacted, None
        return True


logging.getLogger("httpx").addFilter(_RedactHttpxUrls())


def _is_throttling_code(code: object) -> bool:
    return any(
        code in getattr(cls, "__error_codes__", ())
        for cls in ThrottlingError.__subclasses__()
    )


_ERROR_HINTS: dict[int, str] = {
    190: "access token is invalid or expired: check `token` (system-user tokens don't expire)",
    10: "missing permission: the token needs `whatsapp_business_messaging`/`whatsapp_business_management`",
    200: "missing permission: the token needs `whatsapp_business_messaging`/`whatsapp_business_management`",
    33: "the object doesn't exist or the token can't access it: check `phone_id`/`waba_id`",
    131030: "recipient is not in the allowed list: add it in the app dashboard (test numbers only)",
    131047: "outside the 24-hour customer service window: send a template message instead",
    131026: "message undeliverable: the recipient may not be on WhatsApp or has not accepted the latest terms",
}


def _error_hint(code: object) -> str | None:
    return _ERROR_HINTS.get(code) if isinstance(code, int) else None


def log_api_response(
    logger: logging.Logger | logging.LoggerAdapter,
    method: str,
    endpoint: str,
    response: httpx.Response,
    started: float,
) -> None:
    """
    Log the outcome of a Graph API call: DEBUG for success, WARNING for an API error
    (with its code/message, but never the body), full body at DEBUG/TRACE.
    """
    elapsed = (time.perf_counter() - started) * 1000
    status = response.status_code
    if status < 400:
        if not logger.isEnabledFor(logging.DEBUG):
            return
        what = describe_request(method, endpoint)
        logger.debug("%s -> %d (%.0fms)", what, status, elapsed)
    else:
        what = describe_request(method, endpoint)
        err_code = None
        try:
            err = response.json()["error"]
            err_code = err.get("code")
            detail = f"code={err.get('code')} {err.get('message')!r}"
            trace_id = err.get("fbtrace_id")
            if trace_id:
                detail += f" fbtrace_id={trace_id}"
        except (ValueError, KeyError, TypeError, AttributeError):
            detail = "non-standard error body"
        if status == 429 or _is_throttling_code(err_code):
            detail += " [rate limit hit: slow down and retry later]"
        elif hint := _error_hint(err_code):
            detail += f" [{hint}]"
        logger.warning("%s -> %d (%.0fms) %s", what, status, elapsed, detail)
    if logger.isEnabledFor(logging.DEBUG):
        logger.debug(
            "%s response: %s", what, _truncate(redact_response_text(response.text), 500)
        )
    if logger.isEnabledFor(TRACE):
        logger.log(
            TRACE, "%s full response: %s", what, redact_response_text(response.text)
        )


_logged_once: set[tuple[str, str]] = set()


def log_once(
    logger: logging.Logger | logging.LoggerAdapter,
    level: int,
    key: str,
    msg: str,
    *args: object,
) -> None:
    """Log ``msg`` only the first time ``key`` is seen for this logger in this process."""
    name = getattr(logger, "name", None) or getattr(
        getattr(logger, "logger", None), "name", ""
    )
    marker = (name, key)
    if marker in _logged_once:
        return
    _logged_once.add(marker)
    logger.log(level, msg, *args)


def url_host(url: str) -> str:
    """The host of ``url`` (signed media URLs carry tokens in the path/query, so never log them whole)."""
    from urllib.parse import urlsplit

    try:
        return urlsplit(url).hostname or "<unknown host>"
    except ValueError:
        return "<invalid url>"


def unreachable_url_hint(url: str) -> str | None:
    """A hint for URLs Meta cannot call (localhost, private addresses, plain http), or ``None`` for a public https URL."""
    import ipaddress
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return None
    local = host == "localhost" or host.endswith((".localhost", ".local", ".internal"))
    if not local:
        try:
            ip = ipaddress.ip_address(host)
            local = ip.is_private or ip.is_loopback or ip.is_link_local
        except ValueError:
            pass
    if not local and parts.scheme == "https":
        return None
    return (
        "Meta can only call a public https URL, and this one is "
        f"{'a local address' if local else 'not https'}. While developing, expose the server through a tunnel "
        "(`pywa.utils.start_ngrok_tunnel`, Cloudflare Tunnel, ...); in production, use a host with an https URL."
    )


def format_banner(lines: list[str]) -> str:
    """Format the startup banner shared by the CLI and ``Server.run``: a title, then indented detail lines."""
    return "\n".join([lines[0], "", *(f"  {line}" for line in lines[1:])])


def emit_banner(lines: list[str], *, stream: TextIO | None = None) -> None:
    """
    Print the startup banner plainly to stderr (no timestamp/level/logger prefix): it is
    UI, not a log event, and it should show regardless of the configured log level.
    """
    stream = stream or sys.stderr
    stream.write(f"\n{format_banner(lines)}\n\n")
    stream.flush()


def resolve_log_level(level: str | int) -> int:
    if isinstance(level, int):
        return level
    if level.strip().isdigit():  # e.g. an int that went through an environment variable
        return int(level)
    try:
        return _LEVEL_NAMES[level.lower()]
    except KeyError:
        raise ValueError(
            f"Unknown log level: {level!r}. Expected one of {tuple(_LEVEL_NAMES)} or an int."
        ) from None


def _color_enabled(stream: TextIO) -> bool:
    if os.environ.get("NO_COLOR"):  # https://no-color.org: wins over everything else
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return hasattr(stream, "isatty") and stream.isatty()


def _strip_context_prefix(record: logging.LogRecord, message: str) -> str:
    prefix = _context_prefix(
        getattr(record, "update_hash", None), getattr(record, "endpoint", None)
    )
    return message[len(prefix) :] if prefix and message.startswith(prefix) else message


class ColorFormatter(logging.Formatter):
    """
    A ``logging.Formatter`` that colors output by level (when supported) and, when
    present, re-styles the ``[hash] [endpoint]`` context prefix baked into the message
    by :func:`bind_update_logger`. With ``show_pid``, the process id follows the logger name.
    """

    def __init__(self, *, use_color: bool, show_pid: bool = False) -> None:
        super().__init__(datefmt="%Y-%m-%d %H:%M:%S")
        self.use_color = use_color
        self.show_pid = show_pid

    def format(self, record: logging.LogRecord) -> str:
        time_str = self.formatTime(record, self.datefmt)
        level_str = f"{record.levelname:<8}"
        message = record.getMessage()
        name = f"{record.name}[{record.process}]" if self.show_pid else record.name

        if self.use_color:
            color = _LEVEL_COLORS.get(record.levelno, "")
            time_str = f"{_DIM}{time_str}{_RESET}"
            level_str = f"{color}{level_str}{_RESET}"
            prefix = _context_prefix(
                getattr(record, "update_hash", None), getattr(record, "endpoint", None)
            )
            if prefix and message.startswith(prefix):
                message = (
                    f"{_CTX_COLOR}{prefix.rstrip()}{_RESET} {message[len(prefix) :]}"
                )

        line = f"{time_str} {level_str} {name}: {message}"
        if record.exc_info and not record.exc_text:
            record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            line = f"{line}\n{record.exc_text}"
        if record.stack_info:
            line = f"{line}\n{self.formatStack(record.stack_info)}"
        return line


class JsonFormatter(logging.Formatter):
    """A ``logging.Formatter`` that outputs one JSON object per line, for log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, object] = {
            "time": datetime.datetime.fromtimestamp(
                record.created, datetime.timezone.utc
            ).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "pid": record.process,
            "message": _strip_context_prefix(record, record.getMessage()),
        }
        if update_hash := getattr(record, "update_hash", None):
            data["update"] = display_update_hash(update_hash)
        if (endpoint := getattr(record, "endpoint", None)) and endpoint != "/":
            data["endpoint"] = endpoint
        if record.exc_info and not record.exc_text:
            record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            data["exc_info"] = record.exc_text
        if record.stack_info:
            data["stack_info"] = self.formatStack(record.stack_info)
        return json.dumps(data, ensure_ascii=False, default=str)


def _build_formatter(
    log_format: str, stream: TextIO, show_pid: bool
) -> logging.Formatter:
    if log_format == "json":
        return JsonFormatter()
    return ColorFormatter(use_color=_color_enabled(stream), show_pid=show_pid)


_LEVEL_ATTR = "_pywa_configured_level"
_WARNED_ATTR = "_pywa_warned_level"
_original_showwarning = warnings.showwarning


def _log_warning(
    message: Warning | str,
    category: type[Warning],
    filename: str,
    lineno: int,
    file: TextIO | None = None,
    line: str | None = None,
) -> None:
    """
    ``warnings.showwarning`` replacement that logs ``Category: message (file.py:42)``
    instead of the default ``path:42: Category: message`` + echoed source line.
    """
    if file is not None:
        _original_showwarning(message, category, filename, lineno, file, line)
        return
    logging.getLogger("py.warnings").warning(
        "%s: %s (%s:%d)", category.__name__, message, os.path.basename(filename), lineno
    )


def _apply_pywa_level(level: str | int | None, root: logging.Logger) -> None:
    pywa_logger = logging.getLogger("pywa")
    if level is not None:
        resolved = resolve_log_level(level)
    else:
        if pywa_logger.level not in (
            logging.NOTSET,
            getattr(pywa_logger, _LEVEL_ATTR, None),
        ):
            return  # the app set the level itself
        # follow the root level if the app configured it, else default to INFO
        resolved = (
            logging.NOTSET
            if root.level not in (logging.NOTSET, logging.WARNING)
            else logging.INFO
        )
    setattr(pywa_logger, _LEVEL_ATTR, resolved)
    pywa_logger.setLevel(resolved)


def setup_console_logging(
    level: str | int | None = None,
    *,
    stream: TextIO | None = None,
    access_log: bool | None = None,
    log_format: str | None = None,
    show_pid: bool = False,
) -> None:
    """
    Configure console logging for the processes that own the application (``Server.run``,
    the ``pywa`` CLI and the ASGI factory uvicorn calls in each worker).

    Args:
        level: The level of pywa's loggers. If ``None``, the level the app configured is kept, else ``INFO``.
        access_log: Turn the ``pywa.access`` logger on/off (``None`` leaves it as the app configured it).
        log_format: ``"text"`` (default) or ``"json"``.
        show_pid: Show the process id in text lines.

    Note:
        - This also routes ``warnings.warn`` calls (from pywa and other libraries)
          through the logging handler, as ``Category: message (file.py:42)``, instead
          of printing them directly to stderr.
        - If the root logger already has handlers (the host application configured
          logging itself), no handler is added - so every record isn't printed twice
          and the host's format is respected (``log_format``/``show_pid`` then have no effect).
    """
    log_format = (log_format or "text").lower()
    if log_format not in LOG_FORMATS:
        raise ValueError(
            f"Unknown log format: {log_format!r}. Expected one of {LOG_FORMATS}."
        )
    stream = stream or sys.stderr

    warnings.showwarning = _log_warning  # ty: ignore[invalid-assignment]

    root = logging.getLogger()
    handler = next(
        (h for h in root.handlers if getattr(h, _CONSOLE_HANDLER_ATTR, False)),
        None,
    )
    if handler is not None:
        handler.setFormatter(_build_formatter(log_format, stream, show_pid))
    elif not root.handlers:
        handler = logging.StreamHandler(stream)
        setattr(handler, _CONSOLE_HANDLER_ATTR, True)
        handler.setFormatter(_build_formatter(log_format, stream, show_pid))
        root.addHandler(handler)

    _apply_pywa_level(level, root)
    if access_log is not None:
        access_logger.setLevel(logging.INFO if access_log else logging.CRITICAL + 1)
    # uvicorn runs with `log_config=None`: set its levels unless the app did
    if logging.getLogger("uvicorn.error").level == logging.NOTSET:
        logging.getLogger("uvicorn.error").setLevel(logging.WARNING)
    if logging.getLogger("uvicorn.access").level == logging.NOTSET:
        logging.getLogger("uvicorn.access").setLevel(logging.INFO)

    pywa_logger = logging.getLogger("pywa")
    effective = pywa_logger.getEffectiveLevel()
    if (
        effective <= logging.DEBUG
        and getattr(pywa_logger, _WARNED_ATTR, None) != effective
    ):
        setattr(pywa_logger, _WARNED_ATTR, effective)
        pywa_logger.warning(
            "Log level is set to %s: logs may include your users' personal data (phone numbers, "
            "names, message content). Don't use it in production or ship these logs elsewhere unredacted.",
            logging.getLevelName(effective),
        )
