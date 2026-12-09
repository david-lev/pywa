"""
Existing FastAPI App Integration
===================================
Feature focus: mounting pywa onto an app you already own (`server=...`), instead of letting pywa
create and manage its own server. Useful when your WhatsApp bot is one feature of a larger API that
already has its own routes, middleware, auth, etc.

What this shows beyond "the webhook works":

* **Two-way integration.** Your own REST routes *send* WhatsApp messages (`POST /orders/{id}/ship`,
  protected by an API key), and WhatsApp *events* (button taps, commands) change the same product data.
  Both sides share one process, one data model and one `wa` client.
* **A separate webhook path** (`webhook_endpoint`) so pywa never collides with your own routes, while
  pywa still verifies the Meta signature (`app_secret`) and answers the verification handshake
  (`verify_token`) for you.
* **Typed callback data** for the confirm button, and WhatsApp errors mapped to proper HTTP statuses.
"""

import dataclasses
import hmac
import os

import dotenv
from fastapi import Depends, FastAPI, Header, HTTPException

from pywa_async import WhatsApp, errors, filters, types

dotenv.load_dotenv()

API_KEY = os.environ.get("PRODUCT_API_KEY", "")  # protects the product API's own routes

# This is *your* app — imagine it already has dozens of routes, middleware, a database connection
# pool, etc. pywa just attaches a webhook route to it; it doesn't own or replace it.
app = FastAPI(title="My Product API")


# ── Your product's data (stand-in for your database) ─────────────────────────────────────────────


@dataclasses.dataclass
class Order:
    id: str
    customer_phone: str  # international format, digits only
    status: str = "packed"


ORDERS: dict[str, Order] = {
    "1001": Order("1001", os.environ.get("DEMO_CUSTOMER_PHONE", "15551234567")),
}


@dataclasses.dataclass(frozen=True, slots=True)
class ConfirmDelivery(types.CallbackData):
    order_id: str


# ── Your own routes ──────────────────────────────────────────────────────────────────────────────


def require_api_key(x_api_key: str = Header(default="")) -> None:
    # Constant-time comparison; an unset key means the route is closed, not open.
    if not API_KEY or not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="invalid API key")


@app.get("/")
async def root():
    return {"service": "my-product-api", "status": "ok"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/orders/{order_id}", dependencies=[Depends(require_api_key)])
async def get_order(order_id: str):
    if (order := ORDERS.get(order_id)) is None:
        raise HTTPException(status_code=404, detail="no such order")
    return dataclasses.asdict(order)


@app.post("/orders/{order_id}/ship", dependencies=[Depends(require_api_key)])
async def ship_order(order_id: str):
    """Your backend marks an order shipped → the customer is notified on WhatsApp."""
    if (order := ORDERS.get(order_id)) is None:
        raise HTTPException(status_code=404, detail="no such order")
    try:
        sent = await wa.send_message(
            to=order.customer_phone,
            text=f"📦 Your order *{order.id}* has shipped!",
            buttons=[
                types.Button("✅ Got it", callback_data=ConfirmDelivery(order.id))
            ],
            tracker=ConfirmDelivery(order.id),
        )
    except (
        errors.WhatsAppError
    ) as e:  # surface WhatsApp's rejection as a gateway error, not a 500
        raise HTTPException(
            status_code=502, detail=f"WhatsApp rejected the message: {e}"
        ) from e
    order.status = "shipped"
    return {"order": order.id, "status": order.status, "message_id": sent.id}


# ── pywa, attached to the app above ──────────────────────────────────────────────────────────────

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ[
        "PYWA_APP_SECRET"
    ],  # webhook signatures are verified with this
    verify_token=os.environ[
        "PYWA_VERIFY_TOKEN"
    ],  # answers Meta's verification handshake
    server=app,  # attach to the app above instead of letting pywa create its own
    webhook_endpoint="/webhook/whatsapp",  # avoid clashing with the app's own "/" route
)


@wa.on_message(filters.command("order", ignore_case=True))
async def order_status(_: WhatsApp, msg: types.Message):
    """The bot reads the same data your REST routes use."""
    parts = (msg.text or "").split()
    order = ORDERS.get(parts[1]) if len(parts) > 1 else None
    if order is None:
        await msg.reply("Usage: /order <order number> (try 1001)")
        return
    await msg.reply(f"Order *{order.id}* is *{order.status}*.")


@wa.on_callback_button(factory=ConfirmDelivery)
async def confirm_delivery(_: WhatsApp, clb: types.CallbackButton[ConfirmDelivery]):
    """…and WhatsApp events update it."""
    if (order := ORDERS.get(clb.data.order_id)) is not None:
        order.status = "delivered"
    await clb.react("🎉")
    await clb.reply("Thanks for confirming!")


@wa.on_message(filters.text)
async def fallback(_: WhatsApp, msg: types.Message):
    await msg.reply("Send /order 1001 to check an order.")


# Run with: fastapi dev main.py  (NOT `pywa dev` — see README.md for why)
