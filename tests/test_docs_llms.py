"""Tests for `docs-mkdocs/tools/llms.py`, the post-build step that writes `llms.txt` and Markdown copies of the docs."""

import importlib.util
import pathlib

import pytest

ROOT = pathlib.Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location(
    "llms_tool", ROOT / "docs-mkdocs" / "tools" / "llms.py"
)
llms = importlib.util.module_from_spec(spec)
spec.loader.exec_module(llms)

URL = "https://example.com/en/latest/content/page/"


def convert(article: str) -> str:
    parser = llms.ToMarkdown(URL)
    parser.feed(
        f'<html><body><article class="md-content__inner">{article}</article></body></html>'
    )
    return parser.result()


def test_headings_paragraphs_inline_and_links():
    md = convert(
        '<h1 id="a">Title<a class="headerlink" href="#a">¶</a></h1>'
        '<p>Use <code>wa.run()</code> and <strong>bold</strong> or <a href="../other/">other</a>.</p>'
    )
    assert md.startswith("# Title\n")
    assert (
        "Use `wa.run()` and **bold** or [other](https://example.com/en/latest/content/other/)."
        in md
    )
    assert "¶" not in md


def test_bold_paragraph_is_not_treated_as_admonition_title():
    md = convert("<p><strong>Pywa</strong> is great.</p>")
    assert md.strip() == "**Pywa** is great."


def test_code_block_language_from_highlight_class_and_guess():
    md = convert(
        '<div class="language-python highlight"><pre><code>x = 1\n</code></pre></div>'
        '<div class="highlight"><pre><code>pywa dev\n</code></pre></div>'
    )
    assert "```python\nx = 1\n```" in md
    assert "```bash\npywa dev\n```" in md


def test_links_inside_code_and_image_only_links_are_dropped():
    md = convert(
        '<p><code><a href="https://x.test/str">str</a></code> <a href="https://x.test"><img src="b.png"></a></p>'
    )
    assert "`str`" in md
    assert "](" not in md


def test_tables_lists_and_admonitions():
    md = convert(
        "<table><tr><th>Name</th><th>Type</th></tr><tr><td><code>to</code></td><td>str | int</td></tr></table>"
        "<ul><li>one</li><li>two</li></ul>"
        '<div class="admonition tip"><p class="admonition-title">Tip</p><p>Be nice.</p></div>'
    )
    assert "| Name | Type |" in md and "| `to` | str \\| int |" in md
    assert "- one\n- two" in md
    assert "> **Tip**" in md and "> Be nice." in md


def test_list_item_wrapped_in_paragraph_stays_on_one_line():
    md = convert(
        "<ul><li><p>First <strong>item</strong></p></li><li><p>Second</p></li></ul>"
    )
    assert md.strip() == "- First **item**\n- Second"


def test_skips_navigation_noise():
    md = convert(
        "<button>Copy</button><svg><path/></svg><p>Hello</p><script>alert(1)</script>"
    )
    assert md.strip() == "Hello"


def test_branding_is_normalized():
    assert convert("<p>PyWa rocks</p>").strip() == "Pywa rocks"


def test_parse_config_reads_nav_sections():
    url, desc, sections = llms.parse_config(ROOT / "mkdocs.yml")
    assert url == "https://pywa.readthedocs.io/en/latest/"
    assert desc
    titles = [title for title, _ in sections]
    assert any("Handlers" in t for t in titles)
    handlers = next(items for title, items in sections if "Handlers" in title)
    assert ("Handler Decorators", "content/handlers/handler_decorators.md") in handlers


@pytest.mark.parametrize(
    ("md_path", "expected"),
    [
        ("index.md", ("", "index")),
        ("content/client/index.md", ("content/client/", "content/client/index")),
        ("content/cli.md", ("content/cli/", "content/cli/index")),
    ],
)
def test_page_paths(md_path, expected):
    assert llms.page_paths(md_path) == expected


def test_join_blocks_keeps_lists_and_quotes_together():
    assert (
        llms.join_blocks(["- a\n", "- b\n", "text\n", "> q1\n", "> q2\n"])
        == "- a\n- b\n\ntext\n\n> q1\n>\n> q2\n"
    )
