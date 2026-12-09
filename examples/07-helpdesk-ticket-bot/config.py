"""Settings and shared filters. Imported by `main.py` and by the handler modules."""

import os

import dotenv

from pywa_async import filters

dotenv.load_dotenv()

# Comma separated phone numbers / WhatsApp IDs / BSUIDs of your support agents.
STAFF_IDS = tuple(i.strip() for i in os.getenv("STAFF_IDS", "").split(",") if i.strip())

# A reusable filter: `~is_staff` means "a customer".
is_staff = filters.from_users(*STAFF_IDS)
