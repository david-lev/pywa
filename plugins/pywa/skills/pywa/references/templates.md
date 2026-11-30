# Message templates

Templates are pre-approved messages. They are the only messages you can send outside the 24-hour customer-service
window. Creating them needs `waba_id` on the client (and `app_id` for media examples). Every snippet below was run
against pywa with a mocked API.

```python
from pywa import WhatsApp
from pywa.types.templates import *

order_confirmation = Template(
    name="order_confirmation",
    language=TemplateLanguage.ENGLISH_US,
    category=TemplateCategory.MARKETING,  # or UTILITY / AUTHENTICATION
    parameter_format=ParamFormat.NAMED,
    components=[
        HeaderText(text="Order Confirmation"),
        bdy := BodyText(
            "Hi {{name}}, your order {{order_id}} is confirmed.",
            name="John Doe",
            order_id=12345,  # examples Meta reviews
        ),
        Buttons(
            buttons=[
                qrb := QuickReplyButton(text="Contact Support"),
                urlb := URLButton(
                    text="Track Order",
                    url="https://example.com/track?order={{1}}",
                    example="12345",
                ),
            ]
        ),
        FooterText(text="Powered by Pywa"),
    ],
)

wa = WhatsApp(phone_id=..., token=..., waba_id=...)
created = wa.create_template(order_confirmation)  # CreatedTemplate(status=PENDING)
created.wait_until_approved()  # blocks; or handle @wa.on_template_status_update
```

Send it once approved. Keep the component variables (`bdy`, `qrb`, `urlb`) and build `params` from them so the values
match the definition:

```python
wa.send_template(
    to="972501234567",
    template=order_confirmation,
    params=[
        bdy.params(name="Jane Doe", order_id=67890),
        qrb.params(
            callback_data="support", index=0
        ),  # a tap arrives as CallbackButton with this data
        urlb.params(url_variable="67890", index=1),
    ],
)
```

For a template made in WhatsApp Manager (no object), pass `name=` and `language=` and use the class form:
`BodyText.params(...)`, `QuickReplyButton.params(...)`, `URLButton.params(...)`.

- Component types: headers (`HeaderText`, `HeaderImage`, `HeaderVideo`, `HeaderDocument`, `HeaderGIF`, `HeaderLocation`,
  `HeaderProduct`), `BodyText`, `FooterText`, buttons (`QuickReplyButton`, `URLButton`, `CopyCodeButton`, `FlowButton`,
  `VoiceCallButton`, `MPMButton`, `SPMButton`, ...), `Carousel`, `LimitedTimeOffer`, and authentication templates
  (`AuthenticationBody`, `OneTapOTPButton`, `ZeroTapOTPButton`, `CopyCodeOTPButton`).
- Management: `get_templates()`, `get_template()`, `update_template()`, `delete_template()`, `archive_templates()`.
- Status changes arrive as `on_template_status_update` (`update.new_status`, `update.reason`), plus category, quality and
  component updates.
- Meta decides approval, category and quality; a rejected template must be changed and resubmitted. Read the full guide
  (authentication templates, carousels, media headers, the template library) in the pywa docs under Templates.
