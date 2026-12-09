"""One-time: create the template used by `/reopen` (a UTILITY template, usually approved within minutes).

uv run python setup_template.py
"""

import asyncio
import os

import dotenv

from pywa_async import WhatsApp
from pywa_async.types.templates import (
    BodyText,
    Template,
    TemplateCategory,
    TemplateLanguage,
)

dotenv.load_dotenv()

NAME = os.environ.get("REOPEN_TEMPLATE") or "support_followup"
template = Template(
    name=NAME,
    language=TemplateLanguage.ENGLISH_US,
    category=TemplateCategory.UTILITY,
    components=[
        BodyText(
            "Hi {{name}}, this is {{business}} support following up on your request. "
            "Reply to this message and we'll pick up where we left off.",
            name="Dana",
            business="Acme",
        )
    ],
)


async def main() -> None:
    wa = WhatsApp(token=os.environ["PYWA_TOKEN"], waba_id=os.environ["PYWA_WABA_ID"])
    created = await wa.create_template(template)
    print(f"Template {NAME!r}: id={created.id} status={created.status}")


if __name__ == "__main__":
    asyncio.run(main())
