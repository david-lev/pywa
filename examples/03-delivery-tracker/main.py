"""
Delivery Status Notifier Bot
=============================
Feature focus: `pywa` updates — `MessageStatus` (sent / delivered / read / failed) tied back to the
business object that caused the message, so you know exactly what happened to a notification instead
of firing it and hoping for the best.

What makes this production-shaped:

* **Typed tracker.** `tracker=OrderRef(order_id)` is attached when sending; with `factory=OrderRef`
  every status handler receives that exact object back — no message-ID → order table.
* **One status handler, forward-only.** Webhooks can arrive duplicated or out of order (a "read" before
  a "delivered"), so an order's delivery state only ever moves *forward*.
* **Typed buttons.** `CallbackData` for "Confirm receipt" / "Report an issue".
* **Failure handling in two tiers:** `filters.failed_with(...)` for the failures a human should
  act on (24 h window closed, undeliverable), and a generic `filters.failed` to log the rest.
  A send can also fail *synchronously* (`errors.WhatsAppError` is raised) — both paths are covered.
"""

import dataclasses
import datetime
import enum
import itertools
import os

import dotenv

from pywa_async import WhatsApp, errors, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

# WhatsApp number of a staff member to alert when a notification can't be delivered
STAFF_NUMBER = os.getenv("STAFF_NUMBER")


# ── Domain ────────────────────────────────────────────────────────────────────────────────────────
# In-memory on purpose. Swap `ORDERS` for your order-management system.


class Delivery(enum.IntEnum):
    """Ordered, so `new > old` means "progress"."""

    PENDING = 0
    SENT = 1
    DELIVERED = 2
    READ = 3
    FAILED = 4


DELIVERY_BY_STATUS = {
    types.MessageStatusType.SENT: Delivery.SENT,
    types.MessageStatusType.DELIVERED: Delivery.DELIVERED,
    types.MessageStatusType.READ: Delivery.READ,
    types.MessageStatusType.FAILED: Delivery.FAILED,
}
ICONS = {
    Delivery.PENDING: "⏳",
    Delivery.SENT: "✔️",
    Delivery.DELIVERED: "✔️✔️",
    Delivery.READ: "🔵",
    Delivery.FAILED: "❌",
}


@dataclasses.dataclass
class Order:
    id: str
    customer: str  # BSUID
    delivery: Delivery = Delivery.PENDING
    confirmed: bool = False
    history: list[tuple[datetime.datetime, Delivery]] = dataclasses.field(
        default_factory=list
    )

    def advance(self, new: Delivery) -> bool:
        """Move to `new` only if it's progress. Returns whether anything changed."""
        if new <= self.delivery or self.delivery is Delivery.FAILED:
            return False
        self.delivery = new
        self.history.append((datetime.datetime.now(datetime.timezone.utc), new))
        return True


ORDERS: dict[str, Order] = {}
_order_numbers = itertools.count(1001)


# ── Typed callback data ───────────────────────────────────────────────────────────────────────────


@dataclasses.dataclass(frozen=True, slots=True)
class OrderRef(types.CallbackData):
    """The tracker attached to the shipping notification; comes back on its status updates."""

    order_id: str


class Action(str, enum.Enum):  # `str` mixin: required for enums inside CallbackData
    CONFIRM = "confirm"
    ISSUE = "issue"


@dataclasses.dataclass(frozen=True, slots=True)
class OrderAction(types.CallbackData):
    order_id: str
    action: Action


# ── Sending ───────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("ship", ignore_case=True))
async def notify_shipment(_: WhatsApp, msg: types.Message):
    """
    Demo trigger: `/ship [order_id]` simulates your order-management system notifying a customer
    that their order shipped. In production this runs from your own backend (e.g. a webhook from your
    shipping provider), not from a chat command.
    """
    parts = (msg.text or "").split(maxsplit=1)
    order = Order(
        parts[1] if len(parts) > 1 else f"A{next(_order_numbers)}", msg.from_user.bsuid
    )
    ORDERS[order.id] = order
    try:
        await wa.send_message(
            to=msg.from_user.bsuid,
            text=f"📦 Order *{order.id}* has shipped! Estimated arrival: 2 days.",
            buttons=[
                types.Button(
                    "✅ Confirm receipt",
                    callback_data=OrderAction(order.id, Action.CONFIRM),
                ),
                types.Button(
                    "⚠️ Report an issue",
                    callback_data=OrderAction(order.id, Action.ISSUE),
                ),
            ],
            tracker=OrderRef(
                order.id
            ),  # comes back on every status update of *this* message
        )
    except (
        errors.WhatsAppError
    ) as e:  # rejected up front (bad number, invalid arguments, ...)
        order.advance(Delivery.FAILED)
        await msg.reply(f"❌ Couldn't send the notification: {e}")
        return
    await msg.reply(
        f"Notification sent for order {order.id}. Send /orders to follow its delivery status."
    )


@wa.on_message(filters.command("orders", ignore_case=True))
async def list_orders(_: WhatsApp, msg: types.Message):
    mine = [o for o in ORDERS.values() if o.customer == msg.from_user.bsuid]
    await msg.reply(
        "\n".join(
            f"{ICONS[o.delivery]} *{o.id}* — {o.delivery.name.lower()}"
            + (" · receipt confirmed" if o.confirmed else "")
            for o in mine
        )
        or "No orders yet — send /ship to create one."
    )


# ── Status updates ────────────────────────────────────────────────────────────────────────────────


@wa.on_message_status(filters.sent | filters.delivered | filters.read, factory=OrderRef)
async def on_progress(_: WhatsApp, status: types.MessageStatus[OrderRef]):
    # `tracker` is `None` for messages sent without one (e.g. replies), so guard before using it.
    if status.tracker is None or (order := ORDERS.get(status.tracker.order_id)) is None:
        return
    if order.advance(DELIVERY_BY_STATUS[status.status]):
        wa.logger.info("[%s] %s", order.id, order.delivery.name.lower())


@wa.on_message_status(
    filters.failed_with(errors.MessageUndeliverable, errors.ReEngagementMessage),
    factory=OrderRef,
)
async def on_undeliverable(_: WhatsApp, status: types.MessageStatus[OrderRef]):
    """
    These failures usually mean the customer's 24 h service window is closed or their number can't
    receive the message — a good moment to fall back to a human-initiated channel.
    """
    if status.tracker is None or (order := ORDERS.get(status.tracker.order_id)) is None:
        return
    order.advance(Delivery.FAILED)
    if STAFF_NUMBER and status.error:
        await wa.send_message(
            to=STAFF_NUMBER,
            text=f"⚠️ Delivery notification for order {order.id} failed "
            f"({status.error.code}: {status.error.message}). Please call the customer directly.",
        )


@wa.on_message_status(filters.failed)  # anything the handler above didn't take
async def on_other_failure(_: WhatsApp, status: types.MessageStatus):
    wa.logger.warning("[%s] failed to send: %s", status.tracker, status.error)


# ── Button taps ───────────────────────────────────────────────────────────────────────────────────


@wa.on_callback_button(factory=OrderAction)
async def on_order_action(_: WhatsApp, clb: types.CallbackButton[OrderAction]):
    order_id = clb.data.order_id
    if (order := ORDERS.get(order_id)) is None:
        await clb.reply("Sorry, I can't find that order any more.")
        return
    if clb.data.action is Action.CONFIRM:
        order.confirmed = True
        await clb.react("📬")
        await clb.reply(f"Great, thanks for confirming order {order_id}! Enjoy 🎉")
    else:
        await clb.reply("Sorry to hear that! A support agent will reach out shortly.")
        if STAFF_NUMBER:
            await wa.send_message(
                to=STAFF_NUMBER,
                text=f"🚨 {clb.from_user.name} reported an issue with order {order_id}.",
            )


# Run with: pywa dev
