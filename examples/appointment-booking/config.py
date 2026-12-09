"""Settings and the business rules (services, opening hours) in one place."""

import dataclasses
import datetime
import os
import pathlib
import zoneinfo

import dotenv

dotenv.load_dotenv()


@dataclasses.dataclass(frozen=True, slots=True)
class Service:
    id: str
    title: str  # shown in the Flow (max 30 characters)
    slots: int  # how many 30-minute slots it occupies


SERVICES = (
    Service("haircut", "Haircut (30 min)", 1),
    Service("color", "Color (1 hour)", 2),
    Service("consult", "Consultation (30 min)", 1),
)
SERVICE_BY_ID = {s.id: s for s in SERVICES}

SLOT_MINUTES = 30


@dataclasses.dataclass(frozen=True, slots=True)
class Settings:
    business_name: str = os.environ.get("BUSINESS_NAME") or "Acme Salon"
    timezone: str = os.environ.get("TIMEZONE") or "Asia/Jerusalem"
    open_time: datetime.time = dataclasses.field(
        default_factory=lambda: datetime.time.fromisoformat(
            os.environ.get("OPEN_TIME") or "09:00"
        )
    )
    close_time: datetime.time = dataclasses.field(
        default_factory=lambda: datetime.time.fromisoformat(
            os.environ.get("CLOSE_TIME") or "17:00"
        )
    )
    # 0=Monday ... 6=Sunday. Default: Sunday-Thursday.
    work_days: tuple[int, ...] = tuple(
        int(d) for d in (os.environ.get("WORK_DAYS") or "6,0,1,2,3").split(",")
    )
    days_ahead: int = int(os.environ.get("DAYS_AHEAD") or 30)
    min_notice_hours: int = int(os.environ.get("MIN_NOTICE_HOURS") or 2)
    reminder_hours: int = int(os.environ.get("REMINDER_HOURS") or 24)
    reminder_template: str = (
        os.environ.get("REMINDER_TEMPLATE") or "appointment_reminder"
    )
    flow_id: str = os.environ.get("BOOKING_FLOW_ID", "")
    db_path: pathlib.Path = pathlib.Path(os.environ.get("DB_PATH") or "data/booking.db")

    @property
    def tz(self) -> zoneinfo.ZoneInfo:
        return zoneinfo.ZoneInfo(self.timezone)

    def now(self) -> datetime.datetime:
        return datetime.datetime.now(self.tz)


settings = Settings()
