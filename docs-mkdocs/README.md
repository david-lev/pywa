# Markdown docs (Zensical)

The documentation is Markdown in `docs-mkdocs/docs/`, built with [Zensical](https://zensical.org) + mkdocstrings. Zensical reads the
`mkdocs.yml` at the repo root (nav, theme, mkdocstrings options). It replaced the Sphinx docs (reStructuredText).

## Build

```bash
pip install -r docs-mkdocs/requirements.txt .
docs-mkdocs/build_zensical.sh [copy_to_dir]   # build -> site/, restore the legacy URLs, verify them
python3 -m http.server -d site 8000            # look at it
```

## For LLMs

`tools/llms.py` runs after `postbuild.py` and turns the *rendered* pages back into Markdown (the Markdown sources only
hold `::: pywa...` placeholders for the API reference): `<page>/index.md` next to every `<page>/index.html`,
`llms.txt` (index of pages with a one-line description, following https://llmstxt.org) and `llms-full.txt` (the
guides in one file; the API reference, recipes, changelog and migration pages are listed under `## Optional` in
`llms.txt` instead, they are too large). Stdlib only; it reads the nav and `site_url` from `mkdocs.yml`, and fails the
build if a nav page is missing or converts to nothing.

## Keeping the old Sphinx URLs working

The pages live at clean URLs (`/content/client/`), but every old `.html` URL and `#anchor` still has to work.

* **Zensical ignores MkDocs hooks and its `redirects` plugin cannot write `.html` files**, so `tools/postbuild.py` does it
  after the build: it writes a redirect stub per old page (`tools/redirects.json`), `javascripts/anchor-aliases.js` (old heading ids
  and `tools/autodoc_aliases.json`, resolved by `docs/javascripts/anchor-redirect.js`) and renames `PyWa` to `Pywa`.
* `tools/verify.py` checks it: every page and `#anchor` of the Sphinx docs (`tools/legacy_anchors.json`, a snapshot made
  of the old live site) must still resolve on the built site. `build_zensical.sh` fails if one does not.
* Read the Docs' own redirects (`/en/<version>/*` -> `/en/latest/:splat`) only rewrite the prefix, so they keep working.

## Read the Docs

`docs/.readthedocs.yaml` uses `build.commands` (Read the Docs' own build step is replaced by `build_zensical.sh`).

* `tools/pywa_griffe_ext.py` rewrites Sphinx roles / `code-block` / `list-table` in docstrings to Markdown at load time.
