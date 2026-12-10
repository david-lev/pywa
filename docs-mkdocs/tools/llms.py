"""Post-build step: make the built site easy for LLMs and coding agents to read.

Zensical renders every page to HTML, and the API reference only exists after the build (the Markdown sources hold
`::: pywa.client.WhatsApp.send_message` placeholders). This converts the *rendered* pages back to Markdown:

* ``<page>/index.md`` next to every ``<page>/index.html``: the page as Markdown, API reference included,
* ``llms.txt``: an index of the docs (https://llmstxt.org): a summary plus a link and description per page,
* ``llms-full.txt``: the guides in one file (the API reference pages stay out of it, they are huge: fetch them
  per page from ``llms.txt``).

Stdlib only. usage: llms.py <site_dir> [mkdocs.yml]
"""

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

VOID = {"br", "hr", "img", "input", "meta", "link", "source", "wbr"}
SKIP_TAGS = {
    "svg",
    "script",
    "style",
    "nav",
    "button",
    "noscript",
    "head",
    "form",
    "img",
}
SKIP_CLASSES = {"linenos", "headerlink", "md-content__button", "filename", "doc-source"}
BLOCK_BREAK = {
    "p",
    "div",
    "li",
    "tr",
    "table",
    "ul",
    "ol",
    "pre",
    "blockquote",
    "details",
    "summary",
}

# Pages that are API reference dumps: one Markdown file each, but kept out of `llms-full.txt`.
REFERENCE = re.compile(
    r"content/(examples/(?!index|demo-bots)|client/(client|api)_reference|listeners/reference|handlers/handler_(decorators|objects)"
    r"|updates/(?!index)|filters/(?!index)|errors/(?!index)|flows/(flow_json|flow_types)|templates/types"
    r"|types/(?!index)|groups/types|calls/types)"
)
NOT_IN_FULL = re.compile(r"content/(changelog|migration)/")


def guess_lang(code: str) -> str:
    """The built HTML has no language class on code blocks, so guess the two that matter."""
    first = code.lstrip().split("\n", 1)[0]
    if re.match(
        r"(\$ |pip |uv |uvx |pywa |python3? |npm |curl |git |cd |export |openssl )",
        first,
    ):
        return "bash"
    if code.lstrip().startswith(("{", "[")) and not re.search(
        r"^(import|from|def|class) ", code, re.MULTILINE
    ):
        return "json"
    return "python"


LIST_LINE = re.compile(r"\s*(- |\d+\. )")


def join_blocks(blocks: list[str]) -> str:
    """Join Markdown blocks with blank lines, but keep list items and quoted lines together."""
    md = ""
    for block in blocks:
        if not md:
            md = block
            continue
        last = md.rstrip("\n").rsplit("\n", 1)[-1]
        if LIST_LINE.match(last) and LIST_LINE.match(block):
            md += block
        elif last.startswith(">") and block.startswith(">"):
            md += ">\n" + block
        else:
            md += "\n" + block
    return md


class ToMarkdown(HTMLParser):
    """Converts the content of ``<article class="md-content__inner">`` to Markdown."""

    def __init__(self, page_url: str):
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.out: list[str] = []
        self.buf: list[str] = []
        self.in_article = 0
        self.skip = 0
        self.skip_stack: list[bool] = []
        self.pre = False
        self.pre_lang = ""
        self.lists: list[list] = []  # [ordered, counter]
        self.quote = 0
        self.heading = 0
        self.link: list[str | None] = []
        self.table: list[list[list[str]]] | None = None
        self.table_stack: list[bool] = []
        self.cell = False
        self.div_stack: list[bool] = []
        self.block_lang = ""
        self.code_depth = 0
        self.title_p = False

    # -- helpers ---------------------------------------------------------------------------------------------
    def text(self) -> str:
        return (
            re.sub(r"[ \t]+", " ", "".join(self.buf)).strip()
            if not self.pre
            else "".join(self.buf)
        )

    def flush(self) -> None:
        if self.pre or self.cell:
            return
        txt = self.text()
        if re.fullmatch(r"(-|\d+\.)", txt):
            return  # a list marker alone: its item content (e.g. inside a <p>) follows
        self.buf = []
        if not txt:
            return
        prefix = "> " * self.quote
        self.out.append(("\n".join(prefix + line for line in txt.split("\n"))) + "\n")

    def emit(self, block: str) -> None:
        self.out.append(block)

    # -- parser events ---------------------------------------------------------------------------------------
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = set((a.get("class") or "").split())
        if tag == "article" and "md-content__inner" in classes:
            self.in_article += 1
            return
        if not self.in_article:
            return
        skip_this = tag in SKIP_TAGS or bool(classes & SKIP_CLASSES)
        if tag == "table":
            self.table_stack.append("highlighttable" not in classes)
        if tag in VOID:
            if tag == "br" and not self.skip:
                self.buf.append("\n")
            return
        self.skip_stack.append(skip_this)
        if skip_this:
            self.skip += 1
        if self.skip:
            return

        if tag in BLOCK_BREAK and not self.cell:
            self.flush()
        lang = next(
            (c[len("language-") :] for c in classes if c.startswith("language-")), ""
        )
        if lang:
            self.block_lang = lang
        if tag == "div":
            self.div_stack.append("admonition" in classes)
            if "admonition" in classes:
                self.quote += 1
        elif tag == "p" and "admonition-title" in classes:
            self.title_p = True
            self.buf.append("**")
        elif re.fullmatch(r"h[1-6]", tag):
            self.flush()
            self.heading = int(tag[1])
        elif tag == "pre":
            self.pre, self.pre_lang, self.buf = True, self.block_lang, []
        elif tag == "code":
            lang = next(
                (c[len("language-") :] for c in classes if c.startswith("language-")),
                "",
            )
            if self.pre:
                self.pre_lang = self.pre_lang or lang
            else:
                self.code_depth += 1
                if self.code_depth == 1:
                    self.buf.append("`")
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag in ("em", "i"):
            self.buf.append("*")
        elif tag == "a":
            href = (
                None if self.pre or self.code_depth else a.get("href")
            )  # no links inside code
            self.link.append((href, len(self.buf)))
            if href:
                self.buf.append("[")
        elif tag in ("ul", "ol"):
            self.lists.append([tag == "ol", 0])
        elif tag == "li" and self.lists:
            lst = self.lists[-1]
            lst[1] += 1
            marker = f"{lst[1]}. " if lst[0] else "- "
            self.buf.append("  " * (len(self.lists) - 1) + marker)
        elif tag == "table" and self.table_stack[-1]:
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.table.append([])
        elif tag in ("td", "th") and self.table is not None:
            self.cell, self.buf = True, []

    def handle_endtag(self, tag):
        if tag == "article" and self.in_article:
            self.flush()
            self.in_article -= 1
            return
        if not self.in_article:
            return
        if tag in VOID:
            return
        skipped = self.skip_stack.pop() if self.skip_stack else False
        if skipped:
            self.skip -= 1
            if tag == "table" and self.table_stack:
                self.table_stack.pop()
            return
        if self.skip:
            return

        if tag == "div":
            self.flush()
            if self.div_stack and self.div_stack.pop():
                self.quote -= 1
        if re.fullmatch(r"h[1-6]", tag):
            title = re.sub(r"`\s*`\s*", "", self.text().replace("¶", "")).strip()
            self.buf = []
            if title:
                self.emit("#" * self.heading + " " + title + "\n")
            self.heading = 0
        elif tag == "pre":
            code = "".join(self.buf).strip("\n")
            self.buf, self.pre = [], False
            if code:
                self.emit(f"```{self.pre_lang or guess_lang(code)}\n{code}\n```\n")
            self.block_lang = ""
        elif tag == "code" and not self.pre:
            if self.code_depth == 1:
                self.buf.append("`")
            self.code_depth = max(0, self.code_depth - 1)
        elif tag in ("strong", "b"):
            self.buf.append("**")
        elif tag in ("em", "i"):
            self.buf.append("*")
        elif tag == "p" and self.title_p and not self.cell:
            self.title_p = False
            self.buf.append("**")
            self.flush()
        elif tag == "a" and self.link:
            href, start = self.link.pop()
            if href and not "".join(self.buf[start + 1 :]).strip():
                del self.buf[start:]  # an image-only link (badges): nothing to show
            elif href and not href.startswith(("javascript:", "mailto:")):
                self.buf.append(f"]({urljoin(self.page_url, href)})")
            elif href:
                self.buf.append("]")
        elif tag in ("ul", "ol") and self.lists:
            self.flush()
            self.lists.pop()
        elif tag in ("li", "p", "summary") and not self.cell:
            self.flush()
        elif tag in ("td", "th") and self.table is not None and self.cell:
            cell = self.text().replace("|", "\\|").replace("\n", " ")
            self.buf, self.cell = [], False
            self.table[-1].append(cell)
        elif (
            tag == "table"
            and self.table_stack
            and self.table_stack.pop()
            and self.table is not None
        ):
            self.emit_table()
            self.table = None

    def handle_data(self, data):
        if not self.in_article or self.skip:
            return
        if self.pre:
            self.buf.append(data)
        else:
            self.buf.append(re.sub(r"\s+", " ", data))

    # -- tables ----------------------------------------------------------------------------------------------
    def emit_table(self) -> None:
        rows = [r for r in self.table or [] if r]
        if not rows:
            return
        width = max(len(r) for r in rows)
        rows = [r + [""] * (width - len(r)) for r in rows]
        lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
        lines += ["| " + " | ".join(r) + " |" for r in rows[1:]]
        prefix = "> " * self.quote
        self.emit("\n".join(prefix + line for line in lines) + "\n")

    def result(self) -> str:
        self.flush()
        md = join_blocks(self.out)
        md = md.replace("PyWa", "Pywa")
        return re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"


# -- nav ----------------------------------------------------------------------------------------------------


def parse_config(
    mkdocs_yml: Path,
) -> tuple[str, str, list[tuple[str, list[tuple[str, str]]]]]:
    """(site_url, site_description, [(section title, [(page title, md path)])]) without a YAML dependency."""
    text = mkdocs_yml.read_text(encoding="utf-8")
    url = (
        re.search(r"^site_url:\s*(\S+)", text, re.MULTILINE).group(1).rstrip("/") + "/"
    )
    desc = re.search(r"^site_description:\s*(.+)$", text, re.MULTILINE).group(1).strip()
    nav_text = text[text.index("\nnav:") + 5 :]
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    for line in nav_text.splitlines():
        if line and not line.startswith(("-", " ")):
            break  # next top-level key
        m = re.match(r"^(\s*)- (.+?):\s*(\S+\.md)?\s*$", line)
        if not m:
            continue
        indent, title, path = len(m.group(1)), m.group(2), m.group(3)
        if indent == 0 and not path:
            sections.append((title, []))
        elif indent == 0:
            sections.append((title, [(title, path)]))
        elif path and sections:
            sections[-1][1].append((title, path))
    return url, desc, sections


def clean_title(title: str) -> str:
    return (
        re.sub(r"^[^\w]+", "", title).strip().capitalize()
        if title.islower()
        else re.sub(r"^[^\w]+", "", title).strip()
    )


def page_paths(md_path: str) -> tuple[str, str]:
    """``content/client/index.md`` -> (``content/client/``, ``content/client/index``); ``content/cli.md`` -> ``content/cli/``."""
    base = md_path[:-3]
    directory = base[: -len("index")] if base.endswith("index") else base + "/"
    return directory, directory + "index"


def description(md: str) -> str:
    for block in md.split("\n\n"):
        block = block.strip()
        if not block or block.startswith(("#", "```", "|", "-", ">", "!")):
            continue
        plain = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", block.replace("\n", " "))
        plain = re.sub(r"[*`]", "", plain)
        sentence = re.split(r"(?<=[.!?])\s", plain, maxsplit=1)[0]
        return sentence if len(sentence) <= 160 else sentence[:157].rstrip() + "..."
    return ""


def main(site_dir: str, mkdocs_yml: str = "mkdocs.yml") -> None:
    site = Path(site_dir)
    base_url, site_description, sections = parse_config(Path(mkdocs_yml))
    pages: list[tuple[str, str, str, str]] = []  # section, title, directory, markdown
    for section, items in sections:
        for title, md_path in items:
            directory, stem = page_paths(md_path)
            source = site / (stem + ".html")
            if not source.is_file():
                raise SystemExit(f"llms: missing built page {source} for {md_path}")
            parser = ToMarkdown(base_url + directory)
            parser.feed(source.read_text(encoding="utf-8"))
            md = parser.result()
            if len(md) < 40:
                raise SystemExit(f"llms: {source} converted to (almost) nothing")
            (site / (stem + ".md")).write_text(md, encoding="utf-8")
            pages.append((section, clean_title(title), directory, md))

    lines = [
        "# Pywa",
        "",
        (
            f"> {site_description}. Pywa is a fully typed Python framework for the WhatsApp Cloud API: handlers, "
            "filters, listeners, templates, interactive Flows, calls, groups and business management. It ships two "
            "packages with the same API: `pywa` (sync) and `pywa_async` (async, recommended)."
        ),
        "",
        (
            "Every page below is also available as Markdown: replace the trailing `/` of its URL with `/index.md`. "
            "`llms-full.txt` holds all the guides in one file. When these docs and the installed code disagree, trust "
            "the code (`python -m pydoc pywa.WhatsApp.send_message`)."
        ),
        "",
    ]
    optional: list[str] = []
    current = None
    for section, title, directory, md in pages:
        desc = f"Reference: {title}" if REFERENCE.search(directory) else description(md)
        entry = f"- [{title}]({base_url}{directory}index.md)" + (
            f": {desc}" if desc else ""
        )
        if REFERENCE.search(directory) or NOT_IN_FULL.search(directory):
            optional.append(entry)
            continue
        if section != current:
            lines += ["", f"## {clean_title(section)}", ""]
            current = section
        lines.append(entry)
    lines += [
        "",
        "## Optional",
        "",
        "API reference pages and code recipes (large), changelog and migration guide.",
        "",
    ] + optional
    (site / "llms.txt").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    full = [
        "# Pywa documentation (guides)",
        "",
        f"> {site_description}. Source: {base_url}",
        "",
    ]
    for section, title, directory, md in pages:
        if REFERENCE.search(directory) or NOT_IN_FULL.search(directory):
            continue
        body = re.sub(r"^# .*\n+", "", md, count=1) if md.startswith("# ") else md
        body = re.sub(
            r"^(#{1,5}) ", lambda m: "#" + m.group(1) + " ", body, flags=re.MULTILINE
        )
        full += [
            f"\n---\n\n# {clean_title(title)}\n\nURL: {base_url}{directory}\n",
            body,
        ]
    (site / "llms-full.txt").write_text(
        "\n".join(full).rstrip() + "\n", encoding="utf-8"
    )

    sizes = (site / "llms.txt").stat().st_size, (site / "llms-full.txt").stat().st_size
    print(
        f"llms: {len(pages)} pages -> .md, llms.txt ({sizes[0]} B), llms-full.txt ({sizes[1]} B)"
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
