# 📥 Media Inbox Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** [`pywa.types`](https://pywa.readthedocs.io/en/latest/content/types/media/) media objects —
downloading inbound images/video/audio/documents to disk, and sending outbound media straight from
a remote URL.

## What it demonstrates

- **One handler for every media type** with `filters.media` and `msg.media` (stickers get a 👀)
- `media.download(path=..., filename=...)` into a **per-user folder** under a name we choose (a hash
  prefix plus a sanitized original name), never a raw user-supplied path
- **De-duplication** by `media.sha256`, and a **size limit** (`MAX_FILE_MB`) enforced after download
- `media.extension` to pick a sensible file extension from the MIME type
- `wa.upload_media(...)` + `msg.reply_document(document=<media id>)`: upload once, **cache and reuse the media ID**
- Sending outbound media straight from a URL (`msg.reply_image(image=<url>)`)
- Download/upload failures reported to the user instead of silence

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added

## Setup

```bash
cd examples/11-media-inbox-bot
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env with your credentials
```

## Run

```bash
pywa dev
```

## Try it

Send the bot a photo, video, document or voice note — it saves each under `DOWNLOADS_DIR` (default: a
`pywa-media-inbox` folder in the system temp dir). Send the same file twice to see de-duplication.
`/inbox` lists what you sent, `/get 1` sends item #1 back (the second `/get` reuses the cached upload),
and `/cat` sends a remote image.

## Notes

For large files, prefer streaming (`media.stream()`) over `download()`/`get_media_bytes()` so you
don't have to hold the whole file in memory. Downloaded files are named `<media_id><ext>` for
deterministic, collision-free filenames — swap `DOWNLOADS_DIR` for real object storage (S3, GCS,
etc.) in production.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 11-media-inbox-bot --async` to
fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`) version
instead.
