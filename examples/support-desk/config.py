"""Settings from the environment, validated once at start-up."""

import dataclasses
import datetime
import os
import pathlib
import zoneinfo

import dotenv

dotenv.load_dotenv()


def _ids(name: str) -> tuple[str, ...]:
    return tuple(i.strip() for i in os.environ.get(name, "").split(",") if i.strip())


@dataclasses.dataclass(frozen=True, slots=True)
class Settings:
    business_name: str = os.environ.get("BUSINESS_NAME") or "Acme Store"
    # Agents: WhatsApp numbers (with country code) or BSUIDs, comma separated. Required: nobody else could answer.
    agent_ids: tuple[str, ...] = _ids("AGENT_IDS")
    db_path: pathlib.Path = pathlib.Path(os.environ.get("DB_PATH") or "data/desk.db")
    # Business hours, "HH:MM-HH:MM" in TIMEZONE, Sunday-Thursday by default (WORK_DAYS: 0=Mon ... 6=Sun).
    hours: str = os.environ.get("BUSINESS_HOURS") or "09:00-18:00"
    work_days: tuple[int, ...] = tuple(
        int(d) for d in (os.environ.get("WORK_DAYS") or "6,0,1,2,3").split(",")
    )
    timezone: str = os.environ.get("TIMEZONE") or "Asia/Jerusalem"
    # Approved template used to re-open a conversation once WhatsApp's 24h window has closed.
    reopen_template: str = os.environ.get("REOPEN_TEMPLATE") or "support_followup"

    def is_open(self, now: datetime.datetime | None = None) -> bool:
        now = (
            now or datetime.datetime.now(zoneinfo.ZoneInfo(self.timezone))
        ).astimezone(zoneinfo.ZoneInfo(self.timezone))
        start, end = (datetime.time.fromisoformat(p) for p in self.hours.split("-"))
        return now.weekday() in self.work_days and start <= now.time() < end


settings = Settings()
if not settings.agent_ids:
    raise SystemExit(
        "AGENT_IDS is empty: set it to the WhatsApp numbers of the people who answer customers."
    )
