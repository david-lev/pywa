"""Generate ``pywa_async/_handler_decorators.py`` from the overloads in ``pywa/handlers.py``.

The decorators in ``pywa.handlers._HandlerDecorators`` (``@wa.on_message``, ``@WhatsApp.on_message``...)
are typed with the *sync* ``WhatsApp`` and update classes. A type checker rejects an async callback
(typed with ``pywa_async`` classes) against those signatures, because the async classes are narrower
subclasses. The generated class repeats every overload with the ``pywa_async`` classes, so callbacks
are checked against the right update type for both the instance and the class level forms.

Usage: ``uv run python scripts/gen_async_handler_decorators.py`` (``--check`` exits 1 when outdated).
"""

import ast
import builtins
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "pywa" / "handlers.py"
OUT = ROOT / "pywa_async" / "_handler_decorators.py"

TYPING_NAMES = {"Any", "TypeVar", "overload"}
ABC_NAMES = {"Awaitable", "Callable"}
HEADER = '''"""Typing-only overloads (imported by type checkers only, see `client.py`) of the handler decorators for the async client. GENERATED, do not edit.

Regenerate with ``uv run python scripts/gen_async_handler_decorators.py`` after changing the
overloads in ``pywa/handlers.py``. See that script for why this exists.
"""

from __future__ import annotations
'''


def overloads() -> tuple[dict[str, list[str]], dict[str, str]]:
    source = SRC.read_text()
    lines = source.splitlines()
    cls = next(
        n
        for n in ast.parse(source).body
        if isinstance(n, ast.ClassDef) and n.name == "_HandlerDecorators"
    )
    found: dict[str, list[str]] = {}
    docs: dict[str, str] = {}
    for node in cls.body:
        if isinstance(node, ast.FunctionDef) and (
            doc := ast.get_docstring(node, clean=False)
        ):
            docs[node.name] = doc
        if not isinstance(node, ast.FunctionDef) or not any(
            isinstance(d, ast.Name) and d.id == "overload" for d in node.decorator_list
        ):
            continue
        text = "\n".join(lines[node.decorator_list[0].lineno - 1 : node.end_lineno])
        found.setdefault(node.name, []).append(text)
    return found, docs


# Methods that hit the network, so the async docstring examples must `await` them.
AWAITED = ("react", "reply", "reply_text", "call")


def asyncify_doc(doc: str) -> str:
    """Turn the sync docstring examples into async ones: `pywa_async`, `async def` and `await`."""
    doc = doc.replace(">>> from pywa import ", ">>> from pywa_async import ")
    doc = re.sub(r"^(\s*\.\.\. )def ", r"\1async def ", doc, flags=re.MULTILINE)
    return re.sub(
        r"^(\s*\.\.\.\s+)(\w+\.(?:" + "|".join(AWAITED) + r")\()",
        r"\1await \2",
        doc,
        flags=re.MULTILINE,
    )


def to_async(text: str) -> str:
    def typevar(m: re.Match[str]) -> str:
        name = m.group(1)
        return m.group(0) if name == "WhatsApp" else name

    def alias(m: re.Match[str]) -> str:
        name = m.group(1)
        if name == "FlowRequest":
            return "Callable[[WhatsApp, FlowRequest], Awaitable[FlowResponse | dict | None]]"
        return f"Callable[[WhatsApp, {name}], Awaitable[Any]]"

    text = re.sub(r"\b_(\w+?)Callback\b", alias, text)
    # Sync callbacks return `Any`; async ones must return an awaitable.
    text = re.sub(r"(\]),(\s*)Any(\s*,?\s*\])", r"\1,\2Awaitable[Any]\3", text)
    text = re.sub(r"\b_(\w+?)T\b", typevar, text)
    return text


def render() -> str:
    import pywa_async.types as async_types

    names = {n for n in dir(async_types) if not n.startswith("_")}
    groups, docs = overloads()
    body: list[str] = []
    for name, blocks in groups.items():
        for block in blocks:
            body.append(to_async(block))
        # The implementation carries the docstring: IDEs show it for the whole overload set.
        body.append(
            f"    def {name}(self, *args: Any, **kwargs: Any) -> Any:\n"
            f'        """{asyncify_doc(docs[name])}"""'
        )
    code = "\n\n".join(body)

    used = {
        n.id
        for n in ast.walk(ast.parse("class _X:\n" + code))
        if isinstance(n, ast.Name)
    }
    used -= {"self", "_WhatsAppT", "WhatsApp"} | set(dir(builtins))
    # `X` -> imported from pywa_async.types when it exists there, else from pywa.handlers
    from_async = sorted(n for n in used if n in names)
    from_handlers = sorted(
        n
        for n in used - set(from_async) - TYPING_NAMES - ABC_NAMES
        if n not in ("None", "utils")
    )
    imports = [
        "from collections.abc import Awaitable, Callable",
        "from typing import Any, TypeVar, overload",
        "",
        "from pywa import utils",
        "from pywa.handlers import " + ", ".join(from_handlers),
        "from pywa_async.client import WhatsApp",
        "from pywa_async.types import " + ", ".join(from_async),
    ]
    out = HEADER + "\n".join(imports)
    out += '\n\n_WhatsAppT = TypeVar("_WhatsAppT", bound="WhatsApp")\n\n\n'
    out += "class _AsyncHandlerDecorators:\n" + code + "\n"
    return ruff(out)


def ruff(code: str) -> str:
    """Sort imports and format like the rest of the repo, so ``--check`` compares stable output."""
    base = [sys.executable, "-m", "ruff"]
    name = ["--stdin-filename", str(OUT)]
    for args in (["check", "--select", "I", "--fix-only"], ["format"]):
        code = subprocess.run(
            [*base, *args, *name, "-"],
            input=code,
            text=True,
            capture_output=True,
            check=True,
        ).stdout
    return code


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    new = render()
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text() == new else 1)
    OUT.write_text(new)
