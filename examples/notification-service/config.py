"""Settings, validated at start-up: a service without an API key must not start (it would be an open relay)."""

import dataclasses
import os
import pathlib

import dotenv

dotenv.load_dotenv()


@dataclasses.dataclass(frozen=True, slots=True)
class Settings:
    api_key: str = os.environ.get("NOTIFY_API_KEY", "")
    db_path: pathlib.Path = pathlib.Path(os.environ.get("DB_PATH") or "data/notify.db")
    max_attempts: int = int(os.environ.get("MAX_ATTEMPTS") or 5)
    business_name: str = os.environ.get("BUSINESS_NAME") or "Acme Store"


settings = Settings()
if len(settings.api_key) < 16:
    raise SystemExit(
        "Set NOTIFY_API_KEY to a random string of at least 16 characters (e.g. `openssl rand -hex 24`)."
    )
