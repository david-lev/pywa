"""One-time: create the example marketing template (needs Meta's approval, usually minutes to a day).

uv run python setup_template.py
"""

import asyncio
import os

import dotenv

from pywa_async import WhatsApp
from pywa_async.types.templates import (
    BodyText,
    FooterText,
    Template,
    TemplateCategory,
    TemplateLanguage,
)

dotenv.load_dotenv()

template = Template(
    name="weekly_deals",
    language=TemplateLanguage.ENGLISH_US,
    category=TemplateCategory.MARKETING,
    components=[
        BodyText(
            "Hi {{name}}, this week at our store: {{headline}}.",
            name="Dana",
            headline="20% off all mugs",
        ),
        FooterText(text="Reply STOP to unsubscribe"),
    ],
)


async def main() -> None:
    wa = WhatsApp(token=os.environ["PYWA_TOKEN"], waba_id=os.environ["PYWA_WABA_ID"])
    created = await wa.create_template(template)
    print(f"weekly_deals: id={created.id} status={created.status}")


if __name__ == "__main__":
    asyncio.run(main())
