"""SQLite: contacts (with consent), campaigns, and one delivery row per (campaign, contact).

The delivery table is what makes a broadcast safe to run, stop and run again: the audience is frozen when
the campaign is created, and every row is claimed with one atomic UPDATE before it is sent.
"""

import json
import sqlite3
import threading
import time
from typing import Any

from config import settings

RANK = {"pending": 0, "sending": 0, "accepted": 1, "sent": 2, "delivered": 3, "read": 4}

_lock = threading.Lock()
settings.db_path.parent.mkdir(parents=True, exist_ok=True)
_db = sqlite3.connect(settings.db_path, check_same_thread=False, isolation_level=None)
_db.row_factory = sqlite3.Row
_db.execute("PRAGMA journal_mode=WAL")
_db.execute(
    "PRAGMA busy_timeout=5000"
)  # the CLI and the webhook server share this file
_db.executescript(
    """
    CREATE TABLE IF NOT EXISTS contacts (
        phone TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', opted_in INTEGER NOT NULL,
        consent_source TEXT, updated REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS campaigns (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, template TEXT NOT NULL, params TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'ready', note TEXT, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS deliveries (
        campaign INTEGER NOT NULL, phone TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
        message_id TEXT, error_code INTEGER, error TEXT, updated REAL NOT NULL,
        PRIMARY KEY (campaign, phone));
    CREATE INDEX IF NOT EXISTS deliveries_status ON deliveries (campaign, status);
    """
)


def _q(sql: str, *args: Any) -> list[sqlite3.Row]:
    with _lock:
        return _db.execute(sql, args).fetchall()


# ── contacts ──────────────────────────────────────────────────────────────────────────────────────


def upsert_contact(phone: str, name: str, source: str) -> str:
    """Add a contact WITH consent. Someone who opted out stays opted out: an import must never undo that."""
    with _lock:
        row = _db.execute(
            "SELECT opted_in FROM contacts WHERE phone = ?", (phone,)
        ).fetchone()
        if row is None:
            _db.execute(
                "INSERT INTO contacts VALUES (?, ?, 1, ?, ?)",
                (phone, name, source, time.time()),
            )
            return "added"
        if not row["opted_in"]:
            return "kept-opted-out"
        _db.execute(
            "UPDATE contacts SET name = COALESCE(NULLIF(?, ''), name), updated = ? WHERE phone = ?",
            (name, time.time(), phone),
        )
        return "updated"


def set_opt_in(phone: str, opted_in: bool, source: str) -> None:
    """The customer's own choice (STOP / START / WhatsApp's marketing preference) always wins."""
    _q(
        "INSERT INTO contacts (phone, name, opted_in, consent_source, updated) VALUES (?, '', ?, ?, ?) "
        "ON CONFLICT(phone) DO UPDATE SET opted_in = excluded.opted_in, consent_source = excluded.consent_source, updated = excluded.updated",
        phone,
        int(opted_in),
        source,
        time.time(),
    )


def contact(phone: str) -> sqlite3.Row | None:
    rows = _q("SELECT * FROM contacts WHERE phone = ?", phone)
    return rows[0] if rows else None


def is_opted_in(phone: str) -> bool:
    row = contact(phone)
    return bool(row and row["opted_in"])


# ── campaigns ─────────────────────────────────────────────────────────────────────────────────────


def create_campaign(
    name: str, template: str, params: dict[str, str]
) -> tuple[int, int]:
    """Freeze the audience (everyone opted in right now) into delivery rows. Returns (campaign id, audience size)."""
    now = time.time()
    with _lock:
        _db.execute("BEGIN IMMEDIATE")
        campaign_id = _db.execute(
            "INSERT INTO campaigns (name, template, params, created) VALUES (?, ?, ?, ?)",
            (name, template, json.dumps(params), now),
        ).lastrowid
        size = _db.execute(
            "INSERT INTO deliveries (campaign, phone, updated) SELECT ?, phone, ? FROM contacts WHERE opted_in = 1",
            (campaign_id, now),
        ).rowcount
        _db.execute("COMMIT")
    return campaign_id or 0, size


def campaign(campaign_id: int) -> sqlite3.Row | None:
    rows = _q("SELECT * FROM campaigns WHERE id = ?", campaign_id)
    return rows[0] if rows else None


def campaigns() -> list[sqlite3.Row]:
    return _q("SELECT * FROM campaigns ORDER BY id DESC")


def set_campaign_status(campaign_id: int, status: str, note: str | None = None) -> None:
    _q(
        "UPDATE campaigns SET status = ?, note = ? WHERE id = ?",
        status,
        note,
        campaign_id,
    )


# ── deliveries ────────────────────────────────────────────────────────────────────────────────────


def pending(campaign_id: int) -> list[sqlite3.Row]:
    return _q(
        "SELECT d.phone, c.name FROM deliveries d JOIN contacts c ON c.phone = d.phone "
        "WHERE d.campaign = ? AND d.status = 'pending' ORDER BY d.phone",
        campaign_id,
    )


def claim(campaign_id: int, phone: str) -> bool:
    """pending -> sending in one statement: the same person is never sent twice, even by two senders."""
    with _lock:
        return (
            _db.execute(
                "UPDATE deliveries SET status = 'sending', updated = ? WHERE campaign = ? AND phone = ? AND status = 'pending'",
                (time.time(), campaign_id, phone),
            ).rowcount
            == 1
        )


def accepted(campaign_id: int, phone: str, message_id: str) -> None:
    _q(
        "UPDATE deliveries SET status = 'accepted', message_id = ?, updated = ? WHERE campaign = ? AND phone = ? AND status = 'sending'",
        message_id,
        time.time(),
        campaign_id,
        phone,
    )


def release(campaign_id: int, phone: str) -> None:
    """Put a claimed row back (a throttled send): the next run picks it up again."""
    _q(
        "UPDATE deliveries SET status = 'pending' WHERE campaign = ? AND phone = ? AND status = 'sending'",
        campaign_id,
        phone,
    )


def skip(campaign_id: int, phone: str, reason: str) -> None:
    _q(
        "UPDATE deliveries SET status = 'skipped', error = ?, updated = ? WHERE campaign = ? AND phone = ?",
        reason,
        time.time(),
        campaign_id,
        phone,
    )


def fail(campaign_id: int, phone: str, code: int | None, error: str) -> None:
    _q(
        "UPDATE deliveries SET status = 'failed', error_code = ?, error = ?, updated = ? WHERE campaign = ? AND phone = ? AND status != 'read'",
        code,
        error[:300],
        time.time(),
        campaign_id,
        phone,
    )


def advance(campaign_id: int, phone: str, status: str) -> None:
    """sent -> delivered -> read: never backwards (webhooks can arrive out of order)."""
    with _lock:
        row = _db.execute(
            "SELECT status FROM deliveries WHERE campaign = ? AND phone = ?",
            (campaign_id, phone),
        ).fetchone()
        if (
            row
            and row["status"] not in ("failed", "skipped")
            and RANK.get(row["status"], -1) < RANK[status]
        ):
            _db.execute(
                "UPDATE deliveries SET status = ?, updated = ? WHERE campaign = ? AND phone = ?",
                (status, time.time(), campaign_id, phone),
            )


def report(campaign_id: int) -> dict[str, Any]:
    by_status = {
        r["status"]: r["n"]
        for r in _q(
            "SELECT status, COUNT(*) AS n FROM deliveries WHERE campaign = ? GROUP BY status",
            campaign_id,
        )
    }
    errors = {
        f"{r['error_code']}: {r['error']}": r["n"]
        for r in _q(
            "SELECT error_code, error, COUNT(*) AS n FROM deliveries WHERE campaign = ? AND status = 'failed' GROUP BY error_code, error",
            campaign_id,
        )
    }
    return {"by_status": by_status, "errors": errors}
