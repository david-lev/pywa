"""The one configured client, shared by the webhook server (`main.py`) and the CLI (`campaigns.py`)."""

import os

import dotenv

from pywa_async import WhatsApp

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ.get("PYWA_VERIFY_TOKEN"),
    callback_url=os.environ.get("CALLBACK_URL"),
    app_id=os.environ.get("PYWA_APP_ID"),
)
