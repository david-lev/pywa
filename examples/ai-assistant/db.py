"""SQLite storage: conversation history, orders and human-handoff flags.

Plain `sqlite3` on purpose: a local, indexed query takes microseconds, so calling it straight from an
async handler does not hurt the event loop, and the code stays dependency-free. Moving to Postgres?
Swap this module for an async driver (asyncpg, SQLAlchemy async) and `await` the calls; nothing else changes.
"""

import sqlite3
import threading
import time
from typing import Any

from config import settings

_lock = threading.Lock()
settings.db_path.parent.mkdir(parents=True, exist_ok=True)
_db = sqlite3.connect(settings.db_path, check_same_thread=False, isolation_level=None)
_db.row_factory = sqlite3.Row
_db.execute("PRAGMA journal_mode=WAL")  # readers don't block the writer
_db.executescript(
    """
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY, user TEXT NOT NULL, role TEXT NOT NULL,
        content TEXT NOT NULL, created REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS messages_user ON messages (user, id);
    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY, customer TEXT NOT NULL, status TEXT NOT NULL,
        eta TEXT, items TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS handoffs (
        user TEXT PRIMARY KEY, reason TEXT NOT NULL, created REAL NOT NULL);
    """
)


def _q(sql: str, *args: Any) -> list[sqlite3.Row]:
    with _lock:
        return _db.execute(sql, args).fetchall()


def add_message(user: str, role: str, content: str) -> None:
    _q(
        "INSERT INTO messages (user, role, content, created) VALUES (?, ?, ?, ?)",
        user,
        role,
        content,
        time.time(),
    )


def history(user: str, limit: int) -> list[dict[str, str]]:
    rows = _q(
        "SELECT role, content FROM messages WHERE user = ? ORDER BY id DESC LIMIT ?",
        user,
        limit,
    )
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def forget(user: str) -> None:
    _q("DELETE FROM messages WHERE user = ?", user)


def find_order(order_id: str, customer: str) -> dict[str, str] | None:
    """Only ever returns an order that belongs to `customer`: a customer must not read others' orders."""
    rows = _q(
        "SELECT * FROM orders WHERE id = ? AND customer = ?", order_id.upper(), customer
    )
    return dict(rows[0]) if rows else None


def seed_demo_orders(customer: str) -> None:
    for order_id, status, eta, items in (
        ("A1001", "shipped", "tomorrow", "2x Blue Mug"),
        ("A1002", "processing", "in 3-4 days", "1x Standing Desk"),
    ):
        _q(
            "INSERT OR REPLACE INTO orders VALUES (?, ?, ?, ?, ?)",
            order_id,
            customer,
            status,
            eta,
            items,
        )


def hand_off(user: str, reason: str) -> None:
    _q("INSERT OR REPLACE INTO handoffs VALUES (?, ?, ?)", user, reason, time.time())


def resume(user: str) -> bool:
    with _lock:
        return _db.execute("DELETE FROM handoffs WHERE user = ?", (user,)).rowcount > 0


def is_handed_off(user: str) -> bool:
    return bool(_q("SELECT 1 FROM handoffs WHERE user = ?", user))
