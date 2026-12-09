"""
Media Inbox Bot
=================
Feature focus: `pywa.types` media objects — downloading inbound images/video/audio/documents to disk,
and sending media back out (from a URL, or from your own storage).

What makes this a real inbox rather than a download demo:

* **One handler for every media type** via `filters.media` and `msg.media`, instead of five copies.
* **Safe storage.** Files go to a per-user folder under names *we* choose (a hash prefix plus a sanitized
  original name) — never a raw user-supplied path — and oversize files are rejected and removed.
* **De-duplication** by the media's SHA-256, so forwarding the same photo twice stores it once.
* **An index you can query:** `/inbox` lists what you've sent, `/get <n>` sends one back.
* **Upload once, reuse the ID.** The first `/get` uploads the file to WhatsApp; later ones send the
  cached media ID instead of uploading the bytes again.
* Failures (expired media, network) are reported instead of leaving the user without an answer.
"""

import dataclasses
import datetime
import os
import pathlib
import re
import tempfile

import dotenv

from pywa_async import WhatsApp, errors, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

# The code folder can be read-only (e.g. on Pywa Cloud), so default to the system temp dir.
# Set DOWNLOADS_DIR to keep files somewhere permanent.
DOWNLOADS_DIR = pathlib.Path(
    os.getenv("DOWNLOADS_DIR")
    or pathlib.Path(tempfile.gettempdir()) / "pywa-media-inbox"
)
DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
MAX_MB = float(os.getenv("MAX_FILE_MB", "16"))

CAT_IMAGE_URL = "https://cataas.com/cat"


@dataclasses.dataclass
class Item:
    number: int
    path: pathlib.Path
    mime_type: str
    sha256: str
    size: int
    caption: str | None
    received_at: datetime.datetime


INBOX: dict[
    str, list[Item]
] = {}  # bsuid -> items. Swap for a database + object storage.
UPLOADED: dict[
    str, str
] = {}  # sha256 -> WhatsApp media ID, so we upload each file only once


def safe_name(name: str | None, fallback: str) -> str:
    """A filename we're willing to put on disk: no directories, no odd characters, bounded length."""
    stem = pathlib.Path(name or "").name  # drops any "../" a sender could smuggle in
    return re.sub(r"[^A-Za-z0-9._-]", "_", stem)[-80:] or fallback


# ── Receiving ─────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.sticker)
async def on_sticker(_: WhatsApp, msg: types.Message):
    await msg.react("👀")  # not worth storing


@wa.on_message(filters.media)
async def on_media(_: WhatsApp, msg: types.Message):
    media = msg.media  # the image / video / document / audio of this message
    if media is None:
        return
    user = msg.from_user.bsuid
    items = INBOX.setdefault(user, [])

    if duplicate := next((i for i in items if i.sha256 == media.sha256), None):
        await msg.reply(f"♻️ You already sent this — it's item #{duplicate.number}.")
        return

    folder = DOWNLOADS_DIR / re.sub(r"[^A-Za-z0-9.]", "_", user)  # one folder per user
    folder.mkdir(parents=True, exist_ok=True)
    ext = media.extension or ""
    name = f"{media.sha256[:8]}-{safe_name(media.filename, 'file')}"
    if not name.endswith(ext):
        name += ext
    await msg.indicate_typing()  # downloads can take a moment
    try:
        path = await media.download(path=folder, filename=name)
    except (errors.WhatsAppError, OSError) as e:
        wa.logger.error("couldn't download %s: %s", media.id, e)
        await msg.reply("😕 I couldn't download that file. Please send it again.")
        return

    size = path.stat().st_size
    if size > MAX_MB * 1024 * 1024:
        path.unlink()
        await msg.reply(
            f"📦 That's {size / 1024 / 1024:.1f} MB; the limit is {MAX_MB:g} MB."
        )
        return

    item = Item(
        len(items) + 1,
        path,
        media.mime_type,
        media.sha256,
        size,
        msg.caption,
        datetime.datetime.now(datetime.timezone.utc),
    )
    items.append(item)
    await msg.react("✅")
    await msg.reply(
        f"📥 Saved as item #{item.number} ({size / 1024:.0f} KB). Send /inbox to see everything."
    )


# ── Browsing and sending back ─────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("inbox", ignore_case=True))
async def inbox(_: WhatsApp, msg: types.Message):
    items = INBOX.get(msg.from_user.bsuid, [])
    if not items:
        await msg.reply(
            "Your inbox is empty — send me a photo, video, document or voice note."
        )
        return
    await msg.reply(
        "*Your inbox*\n"
        + "\n".join(
            f"#{i.number} · {i.mime_type} · {i.size / 1024:.0f} KB"
            + (f" · {i.caption}" if i.caption else "")
            for i in items
        )
        + "\n\nSend /get <number> to receive one back."
    )


@wa.on_message(filters.command("get", ignore_case=True))
async def get_item(_: WhatsApp, msg: types.Message):
    items = INBOX.get(msg.from_user.bsuid, [])
    parts = (msg.text or "").split()
    if (
        len(parts) != 2
        or not parts[1].isdigit()
        or not 1 <= int(parts[1]) <= len(items)
    ):
        await msg.reply("Usage: /get <number> — see /inbox for the numbers.")
        return
    item = items[int(parts[1]) - 1]
    await msg.indicate_typing()
    try:
        if (media_id := UPLOADED.get(item.sha256)) is None:
            # First time: upload the file. WhatsApp keeps it for 30 days, so cache the ID.
            uploaded = await wa.upload_media(
                item.path, mime_type=item.mime_type, filename=item.path.name
            )
            media_id = UPLOADED[item.sha256] = uploaded.id
        await msg.reply_document(
            document=media_id, filename=item.path.name, caption=f"Item #{item.number}"
        )
    except errors.WhatsAppError as e:
        UPLOADED.pop(
            item.sha256, None
        )  # the cached ID may have expired; upload afresh next time
        await msg.reply(f"😕 I couldn't send that file: {e}")


@wa.on_message(filters.command("cat", ignore_case=True))
async def send_cat(_: WhatsApp, msg: types.Message):
    """Outbound media straight from a URL: pywa fetches and uploads it for you."""
    await msg.reply_image(image=CAT_IMAGE_URL, caption="🐈")


@wa.on_message(filters.text)
async def hint(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "Send me an image, video, document or audio note and I'll save it.\n"
        "/inbox lists your files, /get <n> sends one back, /cat is a surprise."
    )


# Run with: pywa dev
