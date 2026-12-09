"""Bookings in SQLite. Double-booking is made impossible by the database, not by hoping nobody races.

Every booking occupies one or more 30-minute slots. A slot is a row in `taken` with the slot start as
PRIMARY KEY, so two people booking the same slot at the same time: one INSERT wins, the other raises
`IntegrityError` and gets a fresh list of times.
"""

import datetime
import sqlite3
import threading
import time
from typing import Any

from config import SLOT_MINUTES, settings

_lock = threading.Lock()
settings.db_path.parent.mkdir(parents=True, exist_ok=True)
_db = sqlite3.connect(settings.db_path, check_same_thread=False, isolation_level=None)
_db.row_factory = sqlite3.Row
_db.execute("PRAGMA journal_mode=WAL")
_db.executescript(
    """
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY, customer TEXT NOT NULL, name TEXT NOT NULL, service TEXT NOT NULL,
        start TEXT NOT NULL,            -- local time, ISO: 2026-12-10T09:30
        start_ts REAL NOT NULL,         -- the same instant as a UTC timestamp
        status TEXT NOT NULL DEFAULT 'confirmed',   -- confirmed | cancelled
        reminded INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
    CREATE INDEX IF NOT EXISTS bookings_customer ON bookings (customer, status, start_ts);
    CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, name TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS taken (slot TEXT PRIMARY KEY, booking INTEGER NOT NULL);
    """
)


def _q(sql: str, *args: Any) -> list[sqlite3.Row]:
    with _lock:
        return _db.execute(sql, args).fetchall()


def taken_on(day: datetime.date) -> set[str]:
    prefix = day.isoformat() + "T"
    return {
        r["slot"] for r in _q("SELECT slot FROM taken WHERE slot LIKE ?", prefix + "%")
    }


def book(
    customer: str, name: str, service: str, start: datetime.datetime, slots: int
) -> int | None:
    """Create the booking, or return None if any of its slots was taken in the meantime."""
    cells = [
        (start + datetime.timedelta(minutes=SLOT_MINUTES * i)).strftime(
            "%Y-%m-%dT%H:%M"
        )
        for i in range(slots)
    ]
    with _lock:
        _db.execute("BEGIN IMMEDIATE")
        try:
            booking_id = _db.execute(
                "INSERT INTO bookings (customer, name, service, start, start_ts, created) VALUES (?, ?, ?, ?, ?, ?)",
                (customer, name, service, cells[0], start.timestamp(), time.time()),
            ).lastrowid
            _db.executemany(
                "INSERT INTO taken (slot, booking) VALUES (?, ?)",
                [(c, booking_id) for c in cells],
            )
            _db.execute("COMMIT")
            return booking_id
        except sqlite3.IntegrityError:
            _db.execute("ROLLBACK")
            return None


def cancel(booking_id: int, customer: str) -> bool:
    """Only the customer who owns the booking can cancel it."""
    with _lock:
        _db.execute("BEGIN IMMEDIATE")
        changed = _db.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE id = ? AND customer = ? AND status = 'confirmed'",
            (booking_id, customer),
        ).rowcount
        if changed:
            _db.execute("DELETE FROM taken WHERE booking = ?", (booking_id,))
        _db.execute("COMMIT")
        return bool(changed)


def upcoming(customer: str) -> list[sqlite3.Row]:
    return _q(
        "SELECT * FROM bookings WHERE customer = ? AND status = 'confirmed' AND start_ts > ? ORDER BY start_ts",
        customer,
        time.time(),
    )


def get(booking_id: int) -> sqlite3.Row | None:
    rows = _q("SELECT * FROM bookings WHERE id = ?", booking_id)
    return rows[0] if rows else None


def due_reminders(within_seconds: float) -> list[sqlite3.Row]:
    now = time.time()
    return _q(
        "SELECT * FROM bookings WHERE status = 'confirmed' AND reminded = 0 AND start_ts > ? AND start_ts <= ?",
        now,
        now + within_seconds,
    )


def mark_reminded(booking_id: int) -> bool:
    """Atomic: if two workers race, only one gets True and sends the reminder."""
    with _lock:
        return (
            _db.execute(
                "UPDATE bookings SET reminded = 1 WHERE id = ? AND reminded = 0",
                (booking_id,),
            ).rowcount
            == 1
        )


def unmark_reminded(booking_id: int) -> None:
    _q("UPDATE bookings SET reminded = 0 WHERE id = ?", booking_id)


def remember_name(customer: str, name: str) -> None:
    _q("INSERT OR REPLACE INTO customers VALUES (?, ?)", customer, name)


def name_of(customer: str) -> str:
    rows = _q("SELECT name FROM customers WHERE id = ?", customer)
    return rows[0]["name"] if rows else "there"
