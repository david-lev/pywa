"""Which times can be booked? Pure logic over the business rules and what is already taken."""

import datetime

import db
from config import SERVICE_BY_ID, SLOT_MINUTES, settings


def bookable_dates() -> list[datetime.date]:
    today = settings.now().date()
    days = (today + datetime.timedelta(days=i) for i in range(settings.days_ahead + 1))
    return [d for d in days if d.weekday() in settings.work_days]


def unavailable_dates() -> list[str]:
    """For the Flow's date picker: every non-working day in the window."""
    today = settings.now().date()
    working = set(bookable_dates())
    days = (today + datetime.timedelta(days=i) for i in range(settings.days_ahead + 1))
    return [d.isoformat() for d in days if d not in working]


def free_times(day: datetime.date, service_id: str) -> list[str]:
    """Start times ("HH:MM") where the whole service fits before closing and nothing is taken."""
    service = SERVICE_BY_ID[service_id]
    if day not in set(bookable_dates()):
        return []
    tz = settings.tz
    opens = datetime.datetime.combine(day, settings.open_time, tzinfo=tz)
    closes = datetime.datetime.combine(day, settings.close_time, tzinfo=tz)
    earliest = settings.now() + datetime.timedelta(hours=settings.min_notice_hours)
    taken = db.taken_on(day)
    step = datetime.timedelta(minutes=SLOT_MINUTES)
    times: list[str] = []
    start = opens
    while start + step * service.slots <= closes:
        cells = [
            (start + step * i).strftime("%Y-%m-%dT%H:%M") for i in range(service.slots)
        ]
        if start >= earliest and not taken.intersection(cells):
            times.append(start.strftime("%H:%M"))
        start += step
    return times


def parse_start(day: str, time_: str) -> datetime.datetime:
    return datetime.datetime.combine(
        datetime.date.fromisoformat(day),
        datetime.time.fromisoformat(time_),
        tzinfo=settings.tz,
    )
