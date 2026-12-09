"""One-time setup: upload your business public key, create the booking Flow and the reminder template.

    uv run python setup.py

It prints the Flow id: put it in `.env` as BOOKING_FLOW_ID. The Flow is created as a DRAFT; test it with
FLOW_MODE=DRAFT, then publish it in WhatsApp Manager (or `wa.publish_flow`) and set FLOW_MODE=PUBLISHED.
The reminder template needs Meta's approval (usually minutes) before reminders can be delivered.
"""

import asyncio
import os
import pathlib

import dotenv
from flow_json import booking_flow

from pywa_async import WhatsApp
from pywa_async.types import FlowCategory
from pywa_async.types.templates import (
    BodyText,
    Template,
    TemplateCategory,
    TemplateLanguage,
)

dotenv.load_dotenv()

reminder = Template(
    name=os.environ.get("REMINDER_TEMPLATE") or "appointment_reminder",
    language=TemplateLanguage.ENGLISH_US,
    category=TemplateCategory.UTILITY,
    components=[
        BodyText(
            "Hi {{name}}, a reminder of your {{service}} at {{business}} on {{when}}. "
            "Need to change it? Reply /my.",
            name="Dana",
            service="Haircut",
            business="Acme Salon",
            when="Sun 10 Dec, 09:30",
        )
    ],
)


async def main() -> None:
    wa = WhatsApp(token=os.environ["PYWA_TOKEN"], waba_id=os.environ["PYWA_WABA_ID"])
    public_key = pathlib.Path(os.environ["BUSINESS_PUBLIC_KEY_PATH"]).read_text(
        encoding="utf-8"
    )
    await wa.set_business_public_key(public_key)

    flow = await wa.create_flow(
        name="Appointment booking",
        categories=[FlowCategory.APPOINTMENT_BOOKING],
        flow_json=booking_flow,
        endpoint_uri=f"{os.environ['PUBLIC_URL'].rstrip('/')}/flows/booking",
    )
    print(f"Flow created: BOOKING_FLOW_ID={flow.id}")

    created = await wa.create_template(reminder)
    print(f"Template {reminder.name!r}: id={created.id} status={created.status}")


if __name__ == "__main__":
    asyncio.run(main())
