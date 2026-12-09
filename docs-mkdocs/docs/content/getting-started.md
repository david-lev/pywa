---
description: "Install Pywa, create a Meta app with the WhatsApp use case, get your phone number ID and access token, and send your first WhatsApp message from Python."
---

# ⚙️ Get Started

This page walks you through installing pywa, creating a WhatsApp app on Meta, and sending your first message. If you already have your **Phone ID** and **Token**, jump straight to [Send a Message](#send-a-message).

## ⬇️ Installation

- **Install using pip:**


```bash
pip3 install -U pywa
```


- **Install from source (bleeding edge):**


```bash
git clone https://github.com/david-lev/pywa.git
cd pywa && pip3 install -U .
```


- **For webhook features:**


```bash
pip3 install -U "pywa[server]"
```


- **For Flow features with default encryption/decryption:**


```bash
pip3 install -U "pywa[cryptography]"
```


----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## Create a WhatsApp Application

Already have a Meta app with the WhatsApp use case? [Jump to Setup the App →](#setup-the-app)

To use the WhatsApp Cloud API you need a Meta app. If you don't have a Meta developer account yet, [register here](https://developers.facebook.com/async/registration/).

1.  Open the [Meta App Dashboard](https://developers.facebook.com/apps) and click **Create App**.
2.  Enter the app name and your email.
3.  Select the **Connect with customers through WhatsApp** use case and click **Next**.
4.  Select an existing business portfolio or create a new one, then click **Next**.
5.  A list of publishing requirements is shown. You may not have any yet. Click **Next**.
6.  Check the details, then click **Create app**.

You are taken to **Customize use case > Connect on WhatsApp > Quickstart** in the dashboard.


---

## Setup the App

Already have your **Phone ID** and **Token**? [Jump to Send a Message →](#send-a-message)

1.  On the Quickstart page, click **Start using the API**. This opens **API Setup**.
2.  Connect your app to a Messaging account (the WhatsApp Business Account, or WABA). Pick an existing one or click **Create a WhatsApp Business account**. If you created a new business portfolio with the app, an account may already exist: check that it is selected.
3.  Click **Generate access token** and copy the **temporary access token**. It expires quickly, so you will have to generate a new one every day or so while testing.
4.  Under **From**, pick the test phone number Meta provides (or add your own) and copy its **Phone number ID**. Copy the Messaging account ID (`waba_id`) too if you plan to manage templates or flows.

!!! note

    The temporary token is only for trying things out. For a bot you keep running, create a **system user** token, which does not expire quickly:

    1.  Open [Business Settings](https://business.facebook.com/latest/settings) and go to **System users**.
    2.  Click **Add**, create a system user, then select it and click **Assign Assets**.
    3.  Give it **Full control** of your app (**Manage app**) and of your WhatsApp account.
    4.  Click **Generate token**, and add the permissions `business_management`, `whatsapp_business_management` and `whatsapp_business_messaging`.

    See Meta's [access tokens guide](https://developers.facebook.com/documentation/business-messaging/whatsapp/access-tokens#system-user-access-tokens) for details.

!!! warning

    If you haven't connected a real phone number, you can use the test number provided by Meta. To message someone from it, add their number in the **To** field of **API Setup** and verify it there.


---

## Send a Message

Now that you have your `phone_id` and `token`, you're ready to send messages:


```python
from pywa import WhatsApp

wa = WhatsApp(
    phone_id="YOUR_PHONE_ID",  # from API Setup
    token="YOUR_TOKEN",  # from API Setup
)

# Send a text message
wa.send_message(
    to="PHONE_NUMBER_TO_SEND_TO", text="Hi! This message was sent from pywa!"
)

# Send an image
wa.send_image(
    to="PHONE_NUMBER_TO_SEND_TO",
    image="https://www.rd.com/wp-content/uploads/2021/04/GettyImages-1053735888-scaled.jpg",
)
```



!!! note

    - For **Test Numbers**, add recipients to the allowed numbers list.
    - You can send free-form (non-template) messages only within 24 hours of the user's last message to your number (the [customer service window](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages#customer-service-windows)). Outside it, send a [template](templates/index.md). See also the [WhatsApp policy](https://business.whatsapp.com/policy).


----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## Quick Start

Here's a brief overview of the main pywa concepts — click any link to dive deeper:

- [WhatsApp](client/index.md): The core client. Use it to send messages, manage your business profile, and register handlers. Everything starts here.
- [Handlers](handlers/index.md): Register callbacks that fire when a user sends a message, presses a button, or triggers any other update. The backbone of every bot.
- [Listeners](listeners/index.md): Wait for a user's *next* reply inline, without registering a separate handler. Perfect for step-by-step conversations.
- [Filters](filters/index.md): Composable conditions that decide which updates a handler processes. Combine them with `&`, `|`, and `~` like Python expressions.
- [Updates](updates/index.md): All the types of incoming events — messages, button clicks, delivery statuses, flow completions, and more.
- [Flows](flows/index.md): Build rich, multi-screen interactive WhatsApp experiences entirely in Python.
- [Errors](errors/index.md): How pywa surfaces API errors and how to handle them gracefully.
- [Examples](examples/index.md): Complete, runnable bots and code snippets to get inspired.
