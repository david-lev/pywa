"""SQLite: the outbox (every notification and where it is in its life) and the opt-out list."""

import json
import sqlite3
import threading
import time
import uuid
from typing import Any

from config import settings

# A notification only moves forward. `failed` is final; `retry` waits for `next_attempt`.
RANK = {"queued": 0, "retry": 0, "accepted": 1, "sent": 2, "delivered": 3, "read": 4}

_lock = threading.Lock()
settings.db_path.parent.mkdir(parents=True, exist_ok=True)
_db = sqlite3.connect(settings.db_path, check_same_thread=False, isolation_level=None)
_db.row_factory = sqlite3.Row
_db.execute("PRAGMA journal_mode=WAL")
_db.executescript(
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE, template TEXT NOT NULL, recipient TEXT NOT NULL,
        params TEXT NOT NULL, status TEXT NOT NULL, message_id TEXT, attempts INTEGER NOT NULL DEFAULT 0,
        next_attempt REAL, error_code INTEGER, error TEXT, created REAL NOT NULL, updated REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS notifications_retry ON notifications (status, next_attempt);
    CREATE INDEX IF NOT EXISTS notifications_message ON notifications (message_id);
    CREATE TABLE IF NOT EXISTS optouts (recipient TEXT PRIMARY KEY, since REAL NOT NULL);
    """
)


def _q(sql: str, *args: Any) -> list[sqlite3.Row]:
    with _lock:
        return _db.execute(sql, args).fetchall()


def _one(sql: str, *args: Any) -> sqlite3.Row | None:
    rows = _q(sql, *args)
    return rows[0] if rows else None


def create(
    template: str, recipient: str, params: dict[str, str], idempotency_key: str | None
) -> tuple[str, bool]:
    """Returns (id, created). The same idempotency key returns the original notification: callers can retry safely."""
    now = time.time()
    new_id = uuid.uuid4().hex
    with _lock:
        try:
            _db.execute(
                "INSERT INTO notifications (id, idempotency_key, template, recipient, params, status, created, updated) "
                "VALUES (?, ?, ?, ?, ?, 'queued', ?, ?)",
                (
                    new_id,
                    idempotency_key,
                    template,
                    recipient,
                    json.dumps(params),
                    now,
                    now,
                ),
            )
            return new_id, True
        except sqlite3.IntegrityError:
            row = _db.execute(
                "SELECT id FROM notifications WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            return row["id"], False


def get(notification_id: str) -> sqlite3.Row | None:
    return _one("SELECT * FROM notifications WHERE id = ?", notification_id)


def mark_accepted(notification_id: str, message_id: str) -> None:
    _q(
        "UPDATE notifications SET status = 'accepted', message_id = ?, attempts = attempts + 1, "
        "error_code = NULL, error = NULL, updated = ? WHERE id = ? AND status IN ('queued', 'retry')",
        message_id,
        time.time(),
        notification_id,
    )


def advance(notification_id: str, status: str) -> bool:
    """sent -> delivered -> read, never backwards (WhatsApp can deliver status webhooks out of order)."""
    with _lock:
        row = _db.execute(
            "SELECT status FROM notifications WHERE id = ?", (notification_id,)
        ).fetchone()
        if (
            row is None
            or row["status"] == "failed"
            or RANK.get(row["status"], -1) >= RANK[status]
        ):
            return False
        _db.execute(
            "UPDATE notifications SET status = ?, updated = ? WHERE id = ?",
            (status, time.time(), notification_id),
        )
        return True


def fail(
    notification_id: str, code: int | None, error: str, attempts: int | None = None
) -> None:
    """Final failure. `attempts` is how many sends were tried (omit for failures reported by webhook)."""
    _q(
        "UPDATE notifications SET status = 'failed', error_code = ?, error = ?, updated = ?, "
        "attempts = COALESCE(?, attempts) WHERE id = ? AND status != 'read'",
        code,
        error[:300],
        time.time(),
        attempts,
        notification_id,
    )


def schedule_retry(
    notification_id: str, code: int | None, error: str, delay: float
) -> None:
    now = time.time()
    _q(
        "UPDATE notifications SET status = 'retry', attempts = attempts + 1, next_attempt = ?, error_code = ?, "
        "error = ?, updated = ? WHERE id = ?",
        now + delay,
        code,
        error[:300],
        now,
        notification_id,
    )


def due_retries() -> list[sqlite3.Row]:
    return _q(
        "SELECT * FROM notifications WHERE status = 'retry' AND next_attempt <= ? ORDER BY next_attempt LIMIT 50",
        time.time(),
    )


def claim_retry(notification_id: str) -> bool:
    """Take a retry for ourselves so two workers never send the same notification twice."""
    with _lock:
        return (
            _db.execute(
                "UPDATE notifications SET status = 'queued' WHERE id = ? AND status = 'retry'",
                (notification_id,),
            ).rowcount
            == 1
        )


def stats() -> dict[str, int]:
    return {
        r["status"]: r["n"]
        for r in _q("SELECT status, COUNT(*) AS n FROM notifications GROUP BY status")
    }


def opt_out(recipient: str) -> None:
    _q("INSERT OR IGNORE INTO optouts VALUES (?, ?)", recipient, time.time())


def opt_in(recipient: str) -> None:
    _q("DELETE FROM optouts WHERE recipient = ?", recipient)


def is_opted_out(recipient: str) -> bool:
    return _one("SELECT 1 FROM optouts WHERE recipient = ?", recipient) is not None
