"""One-time: create every template of the catalog on WhatsApp (they must be approved before they can be sent).

uv run python setup_templates.py
"""

import asyncio
import os

import dotenv
from catalog import CATALOG

from pywa_async import WhatsApp
from pywa_async.types.templates import BodyText, Template, TemplateLanguage

dotenv.load_dotenv()


async def main() -> None:
    wa = WhatsApp(token=os.environ["PYWA_TOKEN"], waba_id=os.environ["PYWA_WABA_ID"])
    for spec in CATALOG.values():
        template = Template(
            name=spec.name,
            language=TemplateLanguage.ENGLISH_US,
            category=spec.category,
            components=[BodyText(spec.body, **spec.examples)],
        )
        created = await wa.create_template(template)
        print(f"{spec.name}: id={created.id} status={created.status}")


if __name__ == "__main__":
    asyncio.run(main())
