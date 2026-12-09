"""SQLite storage for conversations. Every state change that two people could race for is ONE atomic statement."""

import sqlite3
import threading
import time
from typing import Any

from config import settings

WINDOW_SECONDS = 24 * 3600  # WhatsApp's customer-service window

_lock = threading.Lock()
settings.db_path.parent.mkdir(parents=True, exist_ok=True)
_db = sqlite3.connect(settings.db_path, check_same_thread=False, isolation_level=None)
_db.row_factory = sqlite3.Row
_db.execute("PRAGMA journal_mode=WAL")
_db.executescript(
    """
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY, customer TEXT NOT NULL, name TEXT NOT NULL,
        status TEXT NOT NULL,            -- queued | assigned | closed
        agent TEXT, agent_name TEXT, opened REAL NOT NULL, last_customer_at REAL NOT NULL,
        closed REAL, rating INTEGER);
    CREATE INDEX IF NOT EXISTS conv_customer ON conversations (customer, status);
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY, conversation INTEGER NOT NULL, who TEXT NOT NULL,
        text TEXT NOT NULL, created REAL NOT NULL);
    -- messages WE sent to an agent: lets an agent's WhatsApp "reply" be routed to the right customer
    CREATE TABLE IF NOT EXISTS relays (wamid TEXT PRIMARY KEY, conversation INTEGER NOT NULL);
    """
)


def _q(sql: str, *args: Any) -> list[sqlite3.Row]:
    with _lock:
        return _db.execute(sql, args).fetchall()


def _one(sql: str, *args: Any) -> sqlite3.Row | None:
    rows = _q(sql, *args)
    return rows[0] if rows else None


def current(customer: str) -> sqlite3.Row | None:
    return _one(
        "SELECT * FROM conversations WHERE customer = ? AND status != 'closed' ORDER BY id DESC",
        customer,
    )


def get(conversation: int) -> sqlite3.Row | None:
    return _one("SELECT * FROM conversations WHERE id = ?", conversation)


def create(customer: str, name: str) -> int:
    now = time.time()
    with _lock:
        return (
            _db.execute(
                "INSERT INTO conversations (customer, name, status, opened, last_customer_at) VALUES (?, ?, 'queued', ?, ?)",
                (customer, name, now, now),
            ).lastrowid
            or 0
        )


def touch(conversation: int) -> None:
    _q(
        "UPDATE conversations SET last_customer_at = ? WHERE id = ?",
        time.time(),
        conversation,
    )


def claim(conversation: int, agent: str, agent_name: str) -> bool:
    """First agent wins. One UPDATE with the status in the WHERE clause: two taps at once cannot both succeed."""
    with _lock:
        return (
            _db.execute(
                "UPDATE conversations SET status = 'assigned', agent = ?, agent_name = ? "
                "WHERE id = ? AND status = 'queued'",
                (agent, agent_name, conversation),
            ).rowcount
            == 1
        )


def close(conversation: int) -> bool:
    with _lock:
        return (
            _db.execute(
                "UPDATE conversations SET status = 'closed', closed = ? WHERE id = ? AND status != 'closed'",
                (time.time(), conversation),
            ).rowcount
            == 1
        )


def rate(conversation: int, score: int) -> None:
    _q("UPDATE conversations SET rating = ? WHERE id = ?", score, conversation)


def queued() -> list[sqlite3.Row]:
    return _q("SELECT * FROM conversations WHERE status = 'queued' ORDER BY id")


def assigned_to(agent: str) -> list[sqlite3.Row]:
    return _q(
        "SELECT * FROM conversations WHERE status = 'assigned' AND agent = ? ORDER BY id",
        agent,
    )


def position(conversation: int) -> int:
    row = _one(
        "SELECT COUNT(*) AS n FROM conversations WHERE status = 'queued' AND id <= ?",
        conversation,
    )
    return row["n"] if row else 0


def log(conversation: int, who: str, text: str) -> None:
    _q(
        "INSERT INTO events (conversation, who, text, created) VALUES (?, ?, ?, ?)",
        conversation,
        who,
        text,
        time.time(),
    )


def transcript(conversation: int, limit: int = 6) -> list[sqlite3.Row]:
    return list(
        reversed(
            _q(
                "SELECT who, text FROM events WHERE conversation = ? ORDER BY id DESC LIMIT ?",
                conversation,
                limit,
            )
        )
    )


def remember_relay(wamid: str, conversation: int) -> None:
    _q("INSERT OR REPLACE INTO relays VALUES (?, ?)", wamid, conversation)


def conversation_for_relay(wamid: str) -> int | None:
    row = _one("SELECT conversation FROM relays WHERE wamid = ?", wamid)
    return row["conversation"] if row else None


def window_open(conversation: sqlite3.Row) -> bool:
    return time.time() - conversation["last_customer_at"] < WINDOW_SECONDS
