[//]: # (Logo design by @nyatitilkesh https://github.com/nyatitilkesh | Telegram: @nyatitilkesh)
<p align="center">
  <a href="https://github.com/david-lev/pywa">
    <img src="https://pywa.readthedocs.io/en/latest/_static/pywa-logo.png" width="180" height="180" alt="Pywa Logo"/>
  </a>
</p>

<h1 align="center">Pywa</h1>

<p align="center">
  <strong>The Python framework for building WhatsApp bots.</strong><br>
  <sub>Fast. Typed. Production-ready. From prototype to production in minutes.</sub>
</p>

<p align="center">
  <a href="https://pypi.org/project/pywa/"><img src="https://img.shields.io/pypi/v/pywa?color=%2334D058&label=pypi" alt="PyPI Version"/></a>
  <a href="https://pepy.tech/project/pywa"><img src="https://static.pepy.tech/badge/pywa" alt="Downloads"/></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.10%2B-3776ab?color=%2334D058" alt="Python Versions"/></a>
  <a href="https://github.com/david-lev/pywa/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/david-lev/pywa/tests.yml?label=tests" alt="Tests"/></a>
  <a href="https://pywa.readthedocs.io"><img src="https://readthedocs.org/projects/pywa/badge/?version=latest&" alt="Docs"/></a>
  <a href="https://github.com/david-lev/pywa/blob/master/LICENSE"><img src="https://img.shields.io/github/license/david-lev/pywa?color=%2334D058" alt="License"/></a>
  <a href="https://t.me/py_wa"><img src="https://badges.aleen42.com/src/telegram.svg"  alt="Updates"/></a></p>

<p align="center">
  <a href="https://pywa.cloud/r/pywa-readme">
    <img src="https://pywa.cloud/assets/readme-banner.png" alt="Pywa Cloud — ship a WhatsApp bot without shipping a server. Join the waitlist at pywa.cloud" width="820">
  </a>
</p>

**Pywa** is a comprehensive, fully-typed Python framework for
the [WhatsApp Cloud API](https://developers.facebook.com/docs/whatsapp/cloud-api).
It handles everything — sending messages, receiving webhooks, building interactive flows, managing templates,
handling calls — so you can focus on building your bot, not wrestling with the API.

```bash
pip install -U "pywa[server]"    # Python 3.10+, includes the webhook server and the CLI
```

<p align="center">
  <a href="https://pywa.readthedocs.io">Docs</a> ·
  <a href="https://pywa.readthedocs.io/en/latest/content/getting-started/">Get started</a> ·
  <a href="https://github.com/david-lev/pywa/tree/master/examples">Examples</a> ·
  <a href="https://t.me/pywachat">Community</a>
</p>

<details>
<summary>Other install options, and using a coding agent</summary>

<br>

```bash
pip install -U pywa                      # core only: send messages, no webhook server
pip install -U "pywa[cryptography]"      # adds Flow encryption
pip install -U "pywa[server,cryptography]"
```

<p>Building with a coding agent? Give it the pywa skill (Claude Code: <code>/plugin marketplace add david-lev/pywa</code>, then <code>/plugin install pywa@pywa</code>; other agents: copy <a href="https://github.com/david-lev/pywa/tree/master/plugins/pywa/skills/pywa"><code>plugins/pywa/skills/pywa</code></a> into their skills folder). <code>pywa new</code> also writes an <code>AGENTS.md</code> into every new project.</p>

</details>

---

## Why Pywa?

- **Everything in one package.** Messages, media, buttons, templates, Flows, calls, and webhooks, with no raw API calls.
- **Fully typed.** Autocomplete and static analysis on every update, filter, and response.
- **Handlers, filters, and listeners.** Route updates with composable filters, and wait for a user's reply inline.
- **Sync or async.** Same API, pick `pywa` or `pywa_async`.
- **Bring your own server, or none.** A built-in webhook server, or plug into FastAPI / Flask.
- **A CLI that gets you moving.** `pywa new` scaffolds a project, `pywa dev` runs it with hot reload, `pywa send` messages from the terminal.

---

## 🚀 Quick Start

### 1. Your first bot

Put your credentials in a `.env` file (`pywa new` generates this for you; get the values from your Meta app under
**WhatsApp > API Setup** and **App Settings > Basic**):

```bash
# .env  (never commit this file)
PYWA_PHONE_ID=1234567890
PYWA_TOKEN=EAA...
PYWA_APP_SECRET=...
PYWA_VERIFY_TOKEN=any-string-you-choose
```

```python
# main.py
import os

import dotenv  # pip install python-dotenv
from pywa import WhatsApp, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ["PYWA_VERIFY_TOKEN"],
)


@wa.on_message(filters.text)
def echo(_: WhatsApp, msg: types.Message):
    msg.reply(f"You said: {msg.text}")
```

Run it:

```bash
pywa dev    # development, with hot reload
pywa run    # production
```

Then point your Meta app's webhook (**WhatsApp > Configuration**) at your server's public https URL, using the same
verify token. Meta only delivers webhooks to a public https URL; the next section is the quickest way to get one on
your laptop.

<details>
<summary><strong>Developing locally? Expose your machine with ngrok and let Pywa register the webhook for you</strong></summary>

<br>

<p>Install <a href="https://pypi.org/project/ngrok/">ngrok</a> (<code>pip install ngrok</code>), add <code>NGROK_AUTH_TOKEN</code> to your <code>.env</code> (<a href="https://dashboard.ngrok.com/get-started/your-authtoken">get a token</a>), and pass the tunnel's URL as <code>callback_url</code>. Pywa registers the webhook on startup, so there is nothing to configure in the Meta dashboard. This needs <code>app_id</code> too:</p>

```python
import os

import dotenv
from pywa import WhatsApp, filters, types, utils

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ["PYWA_APP_ID"],
    app_secret=os.environ["PYWA_APP_SECRET"],
    verify_token=os.environ["PYWA_VERIFY_TOKEN"],
    callback_url=utils.start_ngrok_tunnel(auth_token=os.environ["NGROK_AUTH_TOKEN"]),
)


@wa.on_message(filters.text)
def echo(_: WhatsApp, msg: types.Message):
    msg.reply(f"You said: {msg.text}")
```

<p>Then run <code>pywa dev</code>. With a free <a href="https://dashboard.ngrok.com/domains">static ngrok domain</a> (<code>utils.start_ngrok_tunnel(domain="your-name.ngrok-free.app", ...)</code>), the URL stays the same between restarts, so you can remove <code>callback_url</code> after the first successful registration. Cloudflare Tunnel works too.</p>

</details>

Don't want to start from scratch? `pywa new` scaffolds a working project, and `pywa new examples` lets you
browse and download a full, ready-to-run project: production-style **starters** (an AI assistant, a support desk with
human handoff, appointment booking with Flows, a notification service, broadcast campaigns) and small **recipes** for
single features (filters, listeners, OTP templates, calls, groups, and more —
see the [CLI guide](https://pywa.readthedocs.io/en/latest/content/cli/#browsing-and-downloading-example-bots) for the full list):

```bash
pywa new                            # Generate a basic echo-bot template
pywa new examples                   # List the official example bots
pywa new examples ai-assistant      # Download one — a starter with tests, Dockerfile and SQLite
```

---

## A quick tour

In every snippet, `WhatsApp(...)` stands for the client from the first example.

### Rich messages: buttons, media & more

```python
from pywa import WhatsApp, types

wa = WhatsApp(...)

# Text with interactive buttons
wa.send_message(
    to="9876543210",
    text="How can I help you today?",
    buttons=[
        types.Button(title="📋 Menu", callback_data="menu"),
        types.Button(title="💬 Support", callback_data="help"),
    ],
)

# Images, documents, audio — one-liners
wa.send_image(
    to="9876543210", image="https://example.com/photo.jpg", caption="Check this out!"
)
wa.send_document(to="9876543210", document="report.pdf")
```

### Conversations with listeners

Handlers define entry points. Listeners let you continue the conversation naturally:

```python
@wa.on_message(filters.command("start"))
def start(_: WhatsApp, msg: types.Message):
    name = msg.reply("What's your name?").wait_for_reply(filters=filters.text).text
    msg.reply(f"Nice to meet you, {name}!")
```

### Plug into your own server

```python
from fastapi import FastAPI
from pywa import WhatsApp, filters, types

app = FastAPI()
wa = WhatsApp(..., server=app, webhook_endpoint="/webhook")


@wa.on_message(filters.text)
def echo(_: WhatsApp, msg: types.Message):
    msg.reply(msg.text)


@app.get("/")
def health():
    return {"status": "ok"}
```

### Async

Same API. Just swap the import and add `await`:

```python
from pywa_async import WhatsApp, filters, types

wa = WhatsApp(...)


@wa.on_message(filters.text)
async def hello(_: WhatsApp, msg: types.Message):
    await msg.react("👋")
    await msg.reply("Hello from async Pywa!")
```

### Templates

Create and send [WhatsApp message templates](https://pywa.readthedocs.io/en/latest/content/templates/) with
full parameter support:

```python
from pywa import WhatsApp
from pywa.types.templates import *

wa = WhatsApp(..., waba_id=123456)

wa.create_template(
    template=Template(
        name="order_update",
        category=TemplateCategory.MARKETING,
        language=TemplateLanguage.ENGLISH_US,
        parameter_format=ParamFormat.NAMED,
        components=[
            ht := HeaderText("Your order #{{order_id}} has shipped!", order_id="12345"),
            bt := BodyText("Track it with code {{code}}.", code="ABC123"),
            FooterText(text="Powered by Pywa"),
            Buttons(
                buttons=[
                    url := URLButton(
                        text="Track Order",
                        url="https://example.com/track/{{1}}",
                        example="12345",
                    ),
                    QuickReplyButton(text="Unsubscribe"),
                ]
            ),
        ],
    ),
)

# Send it
wa.send_template(
    to="9876543210",
    name="order_update",
    language=TemplateLanguage.ENGLISH_US,
    params=[
        ht.params(order_id="67890"),
        bt.params(code="XYZ789"),
        url.params(url_variable="67890", index=0),
    ],
)
```

### Interactive Flows

Build [WhatsApp Flows](https://pywa.readthedocs.io/en/latest/content/flows/) — multi-screen interactive
experiences — entirely in Python:

```python
from pywa import WhatsApp, types
from pywa.types.flows import *

wa = WhatsApp(..., waba_id=123456)

my_flow = FlowJSON(
    screens=[
        Screen(
            id="SIGNUP",
            title="Join Our Newsletter",
            layout=Layout(
                children=[
                    TextHeading(text="Subscribe for updates"),
                    name := TextInput(
                        name="name", label="Name", input_type=InputType.TEXT
                    ),
                    email := TextInput(
                        name="email",
                        label="Email",
                        input_type=InputType.EMAIL,
                        required=True,
                    ),
                    Footer(
                        label="Subscribe",
                        on_click_action=CompleteAction(
                            payload={"name": name.ref, "email": email.ref}
                        ),
                    ),
                ]
            ),
        )
    ]
)

wa.create_flow(
    name="newsletter_signup",
    categories=[FlowCategory.SIGN_UP],
    flow_json=my_flow,
    publish=True,
)


@wa.on_flow_completion
def on_signup(_: WhatsApp, flow: types.FlowCompletion):
    flow.reply(
        text=f"Welcome, {flow.response['name']}! You're subscribed at {flow.response['email']}."
    )
```

<details>
<summary><strong>Account & resource management</strong></summary>


<p>Beyond messaging, Pywa gives you full control over your WhatsApp Business resources:</p>

```python
from pywa import WhatsApp

wa = WhatsApp(..., waba_id=123456)

# Business profile
profile = wa.get_business_profile()
wa.update_business_profile(
    about="Powered by Pywa", description="We build bots!", profile_picture="profile.jpg"
)

# Media management
media = wa.upload_media(media="photo.jpg")
media.stream(), media.download(), media.reupload(), media.delete()

# QR codes
qr = wa.create_qr_code(prefilled_message="Hi! I saw your QR code")
qr.qr_image_url, qr.code, qr.update(prefilled_message="Hello"), qr.delete()

# Usernames
wa.get_reserved_usernames()
wa.set_username(username="mybusiness")
wa.get_current_username()

# Groups
wa.create_group(subject="VIP Customers")
wa.get_groups()
wa.get_group_join_requests()

# Commerce
wa.get_commerce_settings()
wa.update_commerce_settings(is_catalog_visible=True, is_cart_enabled=True)
# User management
wa.block_users(users=["9876543210"])
blocked = wa.get_blocked_users()
```

<blockquote>See the <a href="https://pywa.readthedocs.io/en/latest/content/client/">Client guide</a> for the full resource management API — templates, flows, media, QR codes, commerce, groups, calls, and more.</blockquote>

</details>

<details>
<summary><strong>Partners & Tech Providers</strong></summary>


<p>Building a platform on top of WhatsApp? Pywa supports multi-WABA management, phone number provisioning, and callback routing for <a href="https://developers.facebook.com/docs/whatsapp/solution-partners">Solution Partners</a> and Tech Providers:</p>

```python
from pywa import WhatsApp, types, filters

wa = WhatsApp(..., waba_id=123456)


@wa.on_message(filters.sent_to(phone_number_id=...))
def handle_message_for_specific_phone_number(wa: WhatsApp, msg: types.Message): ...


@wa.on_account_update(filters.account_restriction)
def handle_account_restriction(wa: WhatsApp, update: types.AccountUpdate): ...


@wa.on_message(filters.account_deleted)
def handle_account_deletion(wa: WhatsApp, update: types.AccountUpdate): ...


# Get all WABAs you manage
shared_wabas = wa.get_shared_business_accounts()
owned_wabas = wa.get_owned_business_accounts()

# Provision phone numbers on a WABA
phone = wa.create_phone_number(
    country_calling_code="1", phone_number="5551234567", verified_name="John Doe"
)
wa.request_verification_code(phone_id=phone.id, code_method="SMS")
wa.verify_phone_number(code="123456", phone_id=phone.id)
wa.register_phone_number(phone_id=phone.id)

# Route webhooks per-WABA or per-phone
wa.override_waba_callback_url(callback_url="https://your-platform.com/waba/123")
wa.override_phone_callback_url(callback_url="https://your-platform.com/phone/456")

# Migrate templates & flows between WABAs
wa.migrate_templates(source_waba_id=111111, destination_waba_id=222222)
wa.migrate_flows(
    source_waba_id=111111, destination_waba_id=222222, source_flow_names=["flow_1"]
)
```

</details>

---

## 📚 Documentation

Full documentation is available at **[pywa.readthedocs.io](https://pywa.readthedocs.io)**.

| Topic                                                                                 | Description                                     |
|:--------------------------------------------------------------------------------------|:------------------------------------------------|
| [Getting Started](https://pywa.readthedocs.io/en/latest/content/getting-started/) | Setup, first bot, and key concepts              |
| [Client](https://pywa.readthedocs.io/en/latest/content/client/)          | Sending messages, media, and managing resources |
| [Handlers](https://pywa.readthedocs.io/en/latest/content/handlers/)      | Decorators, filters, and webhook routing        |
| [Listeners](https://pywa.readthedocs.io/en/latest/content/listeners/)    | Conversational flows and inline waiting         |
| [Updates](https://pywa.readthedocs.io/en/latest/content/updates/)        | Message, callback, status, and system updates   |
| [Filters](https://pywa.readthedocs.io/en/latest/content/filters/)        | Composable, reusable update filtering           |
| [Templates](https://pywa.readthedocs.io/en/latest/content/templates/)    | Create, send, and manage message templates      |
| [Flows](https://pywa.readthedocs.io/en/latest/content/flows/)            | Build interactive multi-screen flows            |
| [Calls](https://pywa.readthedocs.io/en/latest/content/calls/)            | Handle voice call events                        |
| [CLI](https://pywa.readthedocs.io/en/latest/content/cli/)                         | Run, scaffold, download examples, send from the terminal |

---

## 🤝 Contributing

Contributions are welcome! Check out
the [Contributing Guide](https://github.com/david-lev/pywa/blob/master/CONTRIBUTING.md) to get started.

## 💬 Community

Questions? Ideas? Join the conversation:

- 💬 [Telegram Chat](https://t.me/pywachat) — Community discussions & support
- 📢 [Telegram Channel](https://t.me/py_wa) — Announcements & updates

## ⚖️ License

Pywa is open-source software licensed under the [MIT License](https://github.com/david-lev/pywa/blob/master/LICENSE).
