"""The notifications this service can send = your approved templates. One place, used by the API for
validation and by `setup_templates.py` to create them on WhatsApp.

Business-initiated messages MUST be approved templates (outside the 24h window nothing else is delivered).
"""

import dataclasses

from pywa_async.types.templates import TemplateCategory


@dataclasses.dataclass(frozen=True, slots=True)
class Spec:
    name: str
    category: TemplateCategory
    body: str  # named parameters: {{name}}
    examples: dict[str, str]

    @property
    def params(self) -> tuple[str, ...]:
        return tuple(self.examples)


CATALOG = {
    s.name: s
    for s in (
        Spec(
            "order_shipped",
            TemplateCategory.UTILITY,
            "Hi {{name}}, your order {{order_id}} has shipped! Track it here: {{tracking_url}}",
            {
                "name": "Dana",
                "order_id": "A1001",
                "tracking_url": "https://example.com/t/A1001",
            },
        ),
        Spec(
            "payment_failed",
            TemplateCategory.UTILITY,
            "Hi {{name}}, we couldn't process the payment for order {{order_id}}. Please update your payment method: {{update_url}}",
            {
                "name": "Dana",
                "order_id": "A1001",
                "update_url": "https://example.com/pay/A1001",
            },
        ),
        Spec(
            "weekly_deals",
            TemplateCategory.MARKETING,
            "Hi {{name}}, this week: {{headline}}. Reply STOP to unsubscribe.",
            {"name": "Dana", "headline": "20% off all mugs"},
        ),
    )
}
