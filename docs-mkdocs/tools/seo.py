"""SEO step of the docs build (Zensical ignores MkDocs hooks and the theme emits neither Open Graph nor Twitter tags).

Runs after `postbuild.py` and `llms.py` (it reads the `index.md` that `llms.py` writes next to every page) and, for every
real page of the built site:

* removes the leading emoji of `<title>` and gives the home page a descriptive one,
* gives pages that only have the site-wide description a description of their own (their first sentence),
* adds Open Graph and Twitter Card tags with the social image,
* adds the favicon set (PNG sizes, Apple touch icon, web manifest) next to the one icon the theme writes,
* adds `SoftwareApplication` structured data to the home page,
* rewrites `_static/site.webmanifest`.

usage: seo.py <site_dir> [mkdocs.yml]
"""

import html
import json
import re
import sys
from pathlib import Path

from llms import description as first_sentence
from llms import parse_config

HOME_TITLE = "Pywa: WhatsApp Cloud API framework for Python"
HOME_DESCRIPTION = (
    "Pywa is a fully typed Python framework for the WhatsApp Cloud API. Send messages, handle webhooks, "
    "build Flows and templates, and manage calls, with sync and async clients."
)
SOCIAL_IMAGE = "_static/pywa-og.png"
SOCIAL_IMAGE_ALT = "Pywa: build WhatsApp bots in Python"
THEME_COLOR = "#4caf50"

_TITLE = re.compile(r"<title>(.*?)</title>", re.DOTALL)
_DESC = re.compile(r'<meta name="description" content="([^"]*)">')
_ICON = re.compile(r'<link rel="icon" href="([^"]*)_static/favicon\.ico">')
_LEADING_JUNK = re.compile(r"^[^\w]+")


def attr(value: str) -> str:
    return html.escape(html.unescape(value), quote=True)


def clean_title(title: str) -> str:
    """``⚙️ Get Started - Pywa`` -> ``Get Started - Pywa``."""
    return _LEADING_JUNK.sub("", html.unescape(title).strip())


def is_reference(source: Path) -> bool:
    """A page whose Markdown is only `::: pywa...` API placeholders: its first sentence is some member's docstring."""
    return source.exists() and "\n::: " in "\n" + source.read_text(errors="ignore")


_FIXED = {
    "content/changelog/": "Release notes and version history of Pywa, the Python framework for the WhatsApp Cloud API.",
    "content/contributing/": "How to contribute to Pywa: set up the project, run the tests and open a pull request.",
    "content/migration/": "Migration guide for upgrading Pywa between major versions.",
}


def derive_description(page: Path, title: str) -> str:
    """The first sentence of the page's prose, or a generic line when it opens with code or a note."""
    md = page.with_name("index.md")
    if md.exists():
        text = first_sentence(md.read_text(errors="ignore").split("\n\n", 1)[-1])
        looks_like_code = "(" in text and "=" in text
        if len(text) >= 40 and not looks_like_code and not text.startswith("NOTE"):
            return text
    return f"{title} in Pywa, the Python framework for the WhatsApp Cloud API."


def structured_data(url: str, description: str) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Pywa",
        "description": description,
        "url": url,
        "applicationCategory": "DeveloperApplication",
        "operatingSystem": "Any",
        "programmingLanguage": "Python",
        "license": "https://github.com/david-lev/pywa/blob/master/LICENSE",
        "codeRepository": "https://github.com/david-lev/pywa",
        "downloadUrl": "https://pypi.org/project/pywa/",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }
    return f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def process(
    path: Path, site: Path, docs: Path, base_url: str, site_description: str
) -> bool:
    text = path.read_text(errors="ignore")
    if "Redirecting" in text[:300] or "<head" not in text:
        return False
    rel = path.relative_to(site).as_posix()
    page_dir = rel.removesuffix("index.html")
    is_home = page_dir == ""
    page_url = base_url + page_dir

    title_match = _TITLE.search(text)
    title = clean_title(title_match.group(1)) if title_match else "Pywa"
    if is_home:
        title = HOME_TITLE
    social_title = title.removesuffix(" - Pywa")

    desc_match = _DESC.search(text)
    current = html.unescape(desc_match.group(1)) if desc_match else ""
    if is_home:
        description = HOME_DESCRIPTION
    elif not current or current == site_description:
        source = docs / (page_dir[:-1] + ".md")
        if not source.exists():
            source = docs / page_dir / "index.md"
        if is_reference(source):
            description = f"{social_title}: API reference for Pywa, the Python framework for the WhatsApp Cloud API."
        else:
            description = _FIXED.get(page_dir) or derive_description(path, social_title)
    else:
        description = current

    if title_match:
        text = text.replace(title_match.group(0), f"<title>{attr(title)}</title>", 1)
    desc_tag = f'<meta name="description" content="{attr(description)}">'
    text = (
        text.replace(desc_match.group(0), desc_tag, 1)
        if desc_match
        else text.replace("</head>", f"{desc_tag}</head>", 1)
    )

    image = base_url + SOCIAL_IMAGE
    tags = [
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Pywa">',
        f'<meta property="og:title" content="{attr(social_title)}">',
        f'<meta property="og:description" content="{attr(description)}">',
        f'<meta property="og:url" content="{page_url}">',
        f'<meta property="og:image" content="{image}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{attr(SOCIAL_IMAGE_ALT)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{attr(social_title)}">',
        f'<meta name="twitter:description" content="{attr(description)}">',
        f'<meta name="twitter:image" content="{image}">',
        f'<meta name="theme-color" content="{THEME_COLOR}">',
    ]
    if is_home:
        tags.append(structured_data(page_url, description))
    text = text.replace("</head>", "".join(tags) + "</head>", 1)

    icon = _ICON.search(text)
    if icon:  # same relative prefix the theme used for the .ico
        pre = icon.group(1) + "_static/"
        extra = (
            f'<link rel="icon" type="image/png" sizes="32x32" href="{pre}favicon-32x32.png">'
            f'<link rel="icon" type="image/png" sizes="16x16" href="{pre}favicon-16x16.png">'
            f'<link rel="apple-touch-icon" sizes="180x180" href="{pre}apple-touch-icon.png">'
            f'<link rel="manifest" href="{pre}site.webmanifest">'
        )
        text = text.replace(icon.group(0), icon.group(0) + extra, 1)
    path.write_text(text)
    return True


def write_manifest(site: Path, site_description: str) -> None:
    manifest = {
        "name": "Pywa",
        "short_name": "Pywa",
        "description": site_description,
        "icons": [
            {
                "src": "android-chrome-192x192.png",
                "sizes": "192x192",
                "type": "image/png",
            },
            {
                "src": "android-chrome-512x512.png",
                "sizes": "512x512",
                "type": "image/png",
            },
        ],
        "theme_color": THEME_COLOR,
        "background_color": "#ffffff",
        "display": "standalone",
    }
    (site / "_static" / "site.webmanifest").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )


def main(site_dir: str, mkdocs_yml: str = "mkdocs.yml") -> None:
    site = Path(site_dir)
    base_url, site_description, _ = parse_config(Path(mkdocs_yml))
    base_url = base_url.rstrip("/") + "/"
    docs_dir = re.search(
        r"^docs_dir:\s*(\S+)", Path(mkdocs_yml).read_text(), re.MULTILINE
    )
    docs = Path(mkdocs_yml).parent / (docs_dir.group(1) if docs_dir else "docs")
    write_manifest(site, site_description)
    changed = sum(
        process(p, site, docs, base_url, site_description)
        for p in sorted(site.rglob("*.html"))
    )
    print(f"seo tags: {changed} pages")


if __name__ == "__main__":
    main(*sys.argv[1:])
