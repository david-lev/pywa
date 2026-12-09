# AGENTS.md

Instructions for AI coding agents working **on the pywa repository** (the library itself). If you are building a bot
*with* pywa, use the `AGENTS.md` that `pywa new` generates into your project, or the pywa skill
(`plugins/pywa/skills/pywa`).

pywa is a fully typed Python framework for the WhatsApp Cloud API: messaging, webhooks, handlers/filters/listeners,
templates, interactive Flows, calls, groups and business-account management. It ships as **two parallel packages
in one distribution**: `pywa/` (sync) and `pywa_async/` (async, same public API). Python **3.10+** (no `typing.Self`,
no 3.11-only syntax or stdlib in library code), single runtime dependency `httpx`.

## Commands

```bash
uv sync                                    # docs work: uv sync --group docs
uv run pre-commit install                 # once: runs ruff, ruff format, ty and uv-lock on every commit
uv run pytest                              # everything; add `-k name` or a file path to narrow
uv run ruff check . && uv run ruff format .
uv run ty check                            # type check (CI only, skipped on pre-commit.ci)
uv run pre-commit run --all-files
docs-mkdocs/build_zensical.sh              # build docs into site/ and verify legacy URLs
python3 -m http.server 8000 -d site        # look at the built docs
```

CI (`.github/workflows/tests.yml`) runs pytest on Python 3.10-3.15 (Linux) and 3.10/3.15 on macOS and Windows, plus
`ruff check`, `ruff format --check` and `ty check` on 3.10. Run the whole suite before you say something works.

## The central rule: sync and async mirror each other

`pywa_async` is hand-maintained, not generated. **Any behavior change in `pywa/` must be mirrored in `pywa_async/`**
and tested for both, or the packages drift. How each module relates:

- Re-exported as-is (`from pywa.X import *` plus anything genuinely async): `filters.py`, `errors.py`, `handlers.py`,
  `utils.py`. Do not add sync-only logic there that async cannot share.
- Subclassed: `client.py` (`WhatsApp`), `api.py` (`GraphAPIAsync(GraphAPI)`). Every method that touches the network is
  overridden as `async def`; non-network logic is inherited. A new `WhatsApp.send_*`/`get_*` method needs both the sync
  body and the async override, and usually a new `api.py` method in both.
- Independent implementations: `listeners.py`, `server.py`, `_helpers.py` (different control flow).
- `types/` mirrors file for file. Most dataclasses are identical, but anything that calls the API from a type
  (`Message.reply*`, `SentMessage.wait_for_*`, media `download`, template/flow helpers) differs: check before assuming
  a file is a copy.
- `ty` is told to ignore Liskov violations in `pywa_async/**` (async overrides of sync methods are intentional). Ruff
  ignores `F401`/`PLC0414` for the same reason (`from pywa.X import Y as Y` re-exports).

## Architecture

Incoming webhook -> `server.py` (verify signature, dedupe, parse JSON into `RawUpdate`) -> `handlers.py` maps the field
to a handler class and `client.py` builds the typed update (`types/`) -> listeners get the first look
(`listeners.py`) -> matching `Filter`s run -> the user callback runs with `(WhatsApp, update)`. Outgoing: `WhatsApp`
method -> `api.py` (raw Graph API call, returns unparsed JSON) -> parsed into a `types/` dataclass.

- `client.py`: `WhatsApp(Server, _HandlerDecorators, _Listeners)`. `_handlers_to_updates` maps every handler class to its
  update type. `api.py` is pure HTTP; keep parsing in the client/types.
- `handlers.py`: one `Handler` subclass per update type, the `@wa.on_*` decorators (`_HandlerDecorators`, usable on the
  class for `handlers_modules=`), and `Handler._handled_fields()` (cached; maps webhook fields to handlers).
- `types/base_update.py`: `BaseUpdate`, `BaseUserUpdate` and the shortcuts every update inherits (`reply_*`, `react`,
  `indicate_typing`, `stop_handling`, `continue_handling`, `shared_data`). `types/flows.py` and `types/templates.py`
  are the largest: builder-style classes that serialize to the Flow JSON and template component DSLs.
- `_logging.py`: all log plumbing. `cli.py`: the `pywa` console script (`dev`, `run`, `send`, `new`, `new examples`).
  `__init__.py` takes `__version__` from package metadata, `tests/test_packaging.py` checks it matches `pyproject.toml`.

Adding a new update type touches: the type in `types/` (+ `types/__init__.py` exports, both packages), a `Handler`
subclass and `on_*` decorator in `handlers.py`, the `_handlers_to_updates` entry in `client.py`, filters in
`filters.py`, fixture JSON in `tests/data/updates/`, tests, and a page in `docs-mkdocs/docs/content/updates/` + the
`mkdocs.yml` nav.

## Conventions

- Ruff is the linter/formatter of record. `T20` forbids `print()` in library code (use `logging`; `cli.py` and
  `examples/` are exempt). `E711/E712/E741` are enforced. Type annotations on every parameter and return.
- Docstrings are Google-style sections (`Args:`, `Returns:`, `Raises:`) containing Sphinx roles
  (``:class:`~pywa.types.Message` ``, ``:meth:``). Keep that style: the docs build converts it at load time
  (`docs-mkdocs/tools/pywa_griffe_ext.py`). Public methods need docstrings and an example in `>>>` form where the
  neighbors have one.
- Logging contract (`pywa/_logging.py`): INFO is one PII-free summary line per update, successful API calls are DEBUG,
  full payloads only at TRACE, **never** log phone numbers, names, message text or tokens above DEBUG, mask secrets in
  API logs, and guard expensive log arguments with `isEnabledFor`. Do not configure logging at import time or in
  `WhatsApp.__init__`; only app-owning entry points (`Server.run`, the CLI) may. Anything touching uvicorn needs a live
  smoke test (`pywa dev` / `pywa run` plus a curl of a synthetic webhook): unit tests have missed real bugs there.
- Do not add dependencies to the base install. Optional stacks live behind extras (`server`, `flask`, `fastapi`,
  `cryptography`).
- Pywa Cloud: `pywa-cloud-cli` is part of the `server` extra and of the `dev` group. `cli.py` imports it lazily (only for
  `cloud`, `login`, `logout`, `whoami`, `deploy` and `dev --tunnel`, never for other commands, to keep startup fast)
  and calls exactly four functions in it: `register`, `register_shallow`, `dispatch` and `start_dev_tunnel`. Keep the
  `pyproject.toml` floor (`pywa-cloud-cli>=...`) at the first version that has everything `cli.py` calls, and re-lock
  with `uv lock`.
- The generated-project `AGENTS.md` lives as a template in `pywa/cli.py` (`PROJECT_AGENTS_MD`), written by `pywa new`
  and `pywa new examples`. When you change a public API or default it describes, update the template and
  `plugins/pywa/skills/pywa/` too, and verify every claim against the code, not the docs.

## Tests

`tests/` mirrors the modules (`test_client.py`, `test_async.py`, `test_filters.py`, `test_handlers.py`,
`test_listeners.py`, `test_server.py`, `test_flows.py`, `test_templates.py`, `test_types.py`, `test_updates.py`,
`test_cli.py`, ...). `tests/common.py` builds a sync and an async client from the same JSON in `tests/data/updates/`,
so update parsing is exercised identically for both. New client method/option: tests in `test_client.py` **and**
`test_async.py`. New filter: `test_filters.py` (and `tests/static_typing/` if it affects typing). New type or update:
`test_types.py` / `test_updates.py` with a fixture payload. Network is always mocked (`pytest-mock`, patched
`httpx`); never call the real Graph API.

## Docs, examples, changelog

- Docs are Markdown in `docs-mkdocs/docs/`, built by Zensical + mkdocstrings from `mkdocs.yml` (the Sphinx docs are
  gone). Every old `.html` URL and `#anchor` must keep resolving (`docs-mkdocs/tools/verify.py`), so do not rename or
  delete pages without updating `tools/redirects.json`. See `docs-mkdocs/README.md`. `build_zensical.sh` also runs
  `tools/llms.py`, which writes `llms.txt`, `llms-full.txt` and a rendered Markdown copy of every page (the API
  reference only exists after the build) into `site/` for LLMs; keep that working when you touch the nav or page layout.
  Docs can lag the code: fix them when you find a mismatch.
- `examples/` are 12 complete bots written with `pywa_async`, listed in `examples/examples.json` (the manifest the CLI
  reads) and `examples/README.md`. `pywa new examples` converts them to sync with `async_code_to_sync`, so keep their
  code convertible (plain `async def` / `await` / `async with` / `async for`, no clever async constructs), read
  credentials from `PYWA_*` env vars, and keep `.env.example` and `pyproject.toml` current. Adding one means a
  manifest entry too.
- `CHANGELOG.md`: add an entry under the unreleased/next version for user-visible changes, same `[scope] description`
  style. Breaking changes also go in `MIGRATION.md`.

## Git

- Commits: `[scope] imperative description`, scope = touched module, identifiers in backticks
  (`[flows] expose `Condition` and `MathExpression``). One logical change per commit.
- PRs target **`dev`**, not `master`. Fill in `.github/PULL_REQUEST_TEMPLATE.md`.
- The working tree often holds untracked scratch files (`main.py`, `test.py`, `*.pem`, `file.txt`, `sample.mp4`,
  `document.pdf`, `htmlcov/`, ...). Never `git add .`; stage the files you changed. Never commit keys or `.env`.
