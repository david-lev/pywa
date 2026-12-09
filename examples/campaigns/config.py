import dataclasses
import os
import pathlib

import dotenv

dotenv.load_dotenv()


@dataclasses.dataclass(frozen=True, slots=True)
class Settings:
    db_path: pathlib.Path = pathlib.Path(
        os.environ.get("DB_PATH") or "data/campaigns.db"
    )
    business_name: str = os.environ.get("BUSINESS_NAME") or "Acme Store"
    default_rate: float = float(
        os.environ.get("SEND_RATE") or 20
    )  # messages per second


settings = Settings()
