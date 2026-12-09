"""
Quick-Serve Restaurant Ordering Bot
====================================
Feature focus: `pywa.types` — interactive keyboards, typed callback data and trackers, used together
to build a browse → customize → checkout → live order tracking experience entirely inside WhatsApp.

What makes this more than a menu demo:

* `types.CallbackData` dataclasses instead of hand-parsed `"cart:add:soup"` strings. Taps arrive as
  typed objects (`clb.data.item_id`) and each handler is matched by its `factory=` — no string filters.
* Cart editing in place: +/- quantities without flooding the chat with new messages.
* `tracker=` on the order confirmation: the same typed object comes back on every `MessageStatus`
  update, so delivery receipts can be tied to an order without storing message IDs.
* Proactive "preparing → ready" updates: a kitchen `/advance <order>` command pushes them to the customer.
* `filters.failed` status handler, because some send failures only show up asynchronously.
"""

import dataclasses
import enum
import os

import dotenv

from pywa_async import WhatsApp, filters, types

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

TRACK_ORDER_URL = os.getenv("TRACK_ORDER_URL", "https://example.com/track-order")
# Comma separated IDs allowed to advance orders from the kitchen. Empty = anyone (handy for a demo).
KITCHEN_IDS = tuple(
    i.strip() for i in os.getenv("KITCHEN_IDS", "").split(",") if i.strip()
)


# ── Data ──────────────────────────────────────────────────────────────────────────────────────────
# In-memory on purpose; swap `MENU`, `CARTS` and `ORDERS` for a database in production.


@dataclasses.dataclass(frozen=True, slots=True)
class MenuItem:
    id: str
    name: str
    price: float
    desc: str
    category: str
    image: str | None = None


MENU = {
    item.id: item
    for item in (
        MenuItem(
            "bruschetta",
            "Bruschetta",
            6.5,
            "Grilled bread, tomato & basil",
            "🥗 Starters",
        ),
        MenuItem(
            "soup",
            "Soup of the Day",
            5.0,
            "Ask your server for today's flavor",
            "🥗 Starters",
        ),
        MenuItem(
            "margherita",
            "Margherita Pizza",
            12.0,
            "Tomato, mozzarella & basil",
            "🍝 Mains",
            "https://images.unsplash.com/photo-1574071318508-1cdbab80d002",
        ),
        MenuItem(
            "carbonara",
            "Spaghetti Carbonara",
            13.5,
            "Egg, pancetta & pecorino",
            "🍝 Mains",
            "https://images.unsplash.com/photo-1612874742237-6526221588e3",
        ),
        MenuItem(
            "tiramisu",
            "Tiramisu",
            6.0,
            "Coffee-soaked ladyfingers & mascarpone",
            "🍰 Desserts",
        ),
    )
}

CARTS: dict[str, dict[str, int]] = {}  # bsuid -> {item_id: quantity}
ORDERS: dict[int, "Order"] = {}  # order_id -> Order


class Stage(str, enum.Enum):  # `str` mixin: required for enums inside CallbackData
    PLACED = "placed"
    PREPARING = "preparing"
    READY = "ready"


STAGE_TEXT = {
    Stage.PLACED: "🧾 Order *#{id}* received!",
    Stage.PREPARING: "👨‍🍳 Order *#{id}* is being prepared.",
    Stage.READY: "✅ Order *#{id}* is ready for pickup!",
}


@dataclasses.dataclass
class Order:
    id: int
    customer: str
    lines: dict[str, int]
    stage: Stage = Stage.PLACED

    @property
    def total(self) -> float:
        return sum(MENU[i].price * qty for i, qty in self.lines.items())


# ── Typed callback data ───────────────────────────────────────────────────────────────────────────
# Positional dataclasses (no `kw_only`): the fields are packed into the ~200 char callback string.


@dataclasses.dataclass(frozen=True, slots=True)
class OpenItem(types.CallbackData):
    """A menu row was tapped."""

    item_id: str


@dataclasses.dataclass(frozen=True, slots=True)
class Change(types.CallbackData):
    """Add (+1) or remove (-1) one unit of an item."""

    item_id: str
    delta: int


class Op(str, enum.Enum):
    MENU = "menu"
    VIEW = "view"
    CLEAR = "clear"
    CHECKOUT = "checkout"


@dataclasses.dataclass(frozen=True, slots=True)
class CartAction(types.CallbackData):
    op: Op


@dataclasses.dataclass(frozen=True, slots=True)
class OrderRef(types.CallbackData):
    """Used as the message *tracker*: comes back on every status update of that message."""

    order_id: int
    stage: Stage


def is_op(op: Op):
    """Filters run *after* the factory converts the data, so we can match on typed fields."""
    return filters.new(lambda _, clb: clb.data.op is op, name=f"is_op({op.value})")


# ── Helpers ───────────────────────────────────────────────────────────────────────────────────────


def cart_text(cart: dict[str, int]) -> str:
    if not cart:
        return "Your cart is empty."
    lines = [
        f"• {qty}× {MENU[i].name} — ${MENU[i].price * qty:.2f}"
        for i, qty in cart.items()
    ]
    total = sum(MENU[i].price * qty for i, qty in cart.items())
    return "\n".join(lines) + f"\n\n*Total: ${total:.2f}*"


def cart_buttons() -> list[types.Button]:
    return [
        types.Button("✅ Checkout", callback_data=CartAction(Op.CHECKOUT)),
        types.Button("🗑️ Clear cart", callback_data=CartAction(Op.CLEAR)),
        types.Button("📋 Menu", callback_data=CartAction(Op.MENU)),
    ]


def menu_list() -> types.SectionList:
    sections: dict[str, list[types.SectionRow]] = {}
    for item in MENU.values():
        sections.setdefault(item.category, []).append(
            types.SectionRow(
                title=item.name,
                callback_data=OpenItem(item.id),
                description=f"${item.price:.2f} — {item.desc}",
            )
        )
    return types.SectionList(
        button_title="📋 View Menu",
        sections=[types.Section(title=c, rows=rows) for c, rows in sections.items()],
    )


# ── Browsing ──────────────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("start", "menu", "hi", ignore_case=True))
async def show_menu(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "Welcome to *Quick-Serve*! 🍽️ Pick an item from the menu to add it to your cart.\n"
        "Send /cart any time to review your order.",
        buttons=menu_list(),
    )


@wa.on_callback_button(is_op(Op.MENU), factory=CartAction)
async def menu_button(_: WhatsApp, clb: types.CallbackButton[CartAction]):
    await clb.reply("Pick an item:", buttons=menu_list())


@wa.on_callback_selection(factory=OpenItem)
async def open_item(_: WhatsApp, sel: types.CallbackSelection[OpenItem]):
    if (item := MENU.get(sel.data.item_id)) is None:
        await sel.reply(
            "That item is no longer on the menu — send /menu to see what's new."
        )
        return
    caption = f"*{item.name}* — ${item.price:.2f}\n{item.desc}"
    buttons = [
        types.Button("➕ Add to cart", callback_data=Change(item.id, +1)),
        types.Button("🛒 View cart", callback_data=CartAction(Op.VIEW)),
    ]
    if item.image:
        await sel.reply_image(image=item.image, caption=caption, buttons=buttons)
    else:
        await sel.reply(caption, buttons=buttons)


# ── Cart ──────────────────────────────────────────────────────────────────────────────────────────


@wa.on_callback_button(factory=Change)
async def change_quantity(_: WhatsApp, clb: types.CallbackButton[Change]):
    if clb.data.item_id not in MENU:
        await clb.reply(
            "That item is no longer on the menu — send /menu to see what's new."
        )
        return
    cart = CARTS.setdefault(clb.from_user.bsuid, {})
    qty = max(0, cart.get(clb.data.item_id, 0) + clb.data.delta)
    if qty:
        cart[clb.data.item_id] = qty
    else:
        cart.pop(clb.data.item_id, None)
    await clb.react("✅" if clb.data.delta > 0 else "➖")
    await clb.reply(
        f"*{MENU[clb.data.item_id].name}* × {qty}\n\n{cart_text(cart)}",
        buttons=[
            types.Button("➕ One more", callback_data=Change(clb.data.item_id, +1)),
            types.Button("➖ One less", callback_data=Change(clb.data.item_id, -1)),
            types.Button("🛒 View cart", callback_data=CartAction(Op.VIEW)),
        ],
    )


@wa.on_message(filters.command("cart", ignore_case=True))
async def cart_command(_: WhatsApp, msg: types.Message):
    await msg.reply(
        cart_text(CARTS.get(msg.from_user.bsuid, {})), buttons=cart_buttons()
    )


@wa.on_callback_button(is_op(Op.VIEW), factory=CartAction)
async def view_cart(_: WhatsApp, clb: types.CallbackButton[CartAction]):
    await clb.reply(
        cart_text(CARTS.get(clb.from_user.bsuid, {})), buttons=cart_buttons()
    )


@wa.on_callback_button(is_op(Op.CLEAR), factory=CartAction)
async def clear_cart(_: WhatsApp, clb: types.CallbackButton[CartAction]):
    CARTS.pop(clb.from_user.bsuid, None)
    await clb.reply("🗑️ Your cart has been cleared. Send /menu to start over.")


# ── Checkout and live tracking ────────────────────────────────────────────────────────────────────

_order_ids = iter(range(1001, 10_000))


@wa.on_callback_button(is_op(Op.CHECKOUT), factory=CartAction)
async def checkout(_: WhatsApp, clb: types.CallbackButton[CartAction]):
    lines = CARTS.pop(clb.from_user.bsuid, {})
    if not lines:
        await clb.reply("Your cart is empty — send /menu to start ordering.")
        return
    order = Order(next(_order_ids), clb.from_user.bsuid, lines)
    ORDERS[order.id] = order
    await clb.reply(
        f"{STAGE_TEXT[Stage.PLACED].format(id=order.id)}\n\n{cart_text(lines)}\n\nWe'll message you as it progresses.",
        buttons=types.URLButton(title="🔗 Track online", url=TRACK_ORDER_URL),
        tracker=OrderRef(order.id, Stage.PLACED),
    )


is_kitchen = filters.from_users(*KITCHEN_IDS) if KITCHEN_IDS else filters.true


@wa.on_message(is_kitchen & filters.command("advance", ignore_case=True))
async def advance_order(_: WhatsApp, msg: types.Message):
    """Kitchen display stand-in: `/advance 1001` moves an order along and notifies its customer."""
    try:
        order = ORDERS[int((msg.text or "").split()[1])]
    except (IndexError, ValueError, KeyError):
        await msg.reply("Usage: /advance <order_number>")
        return
    stages = list(Stage)
    if order.stage is stages[-1]:
        await msg.reply(f"Order #{order.id} is already ready.")
        return
    order.stage = stages[stages.index(order.stage) + 1]
    await wa.send_message(
        to=order.customer,  # a proactive message, sent outside any customer-initiated handler
        text=STAGE_TEXT[order.stage].format(id=order.id),
        tracker=OrderRef(order.id, order.stage),
    )
    await msg.reply(f"✅ #{order.id} is now {order.stage.value}.")


@wa.on_message_status(filters.delivered | filters.read, factory=OrderRef)
async def on_order_message_status(_: WhatsApp, status: types.MessageStatus[OrderRef]):
    # `status.tracker` is the exact `OrderRef` we attached when sending — no DB lookup needed.
    if (
        ref := status.tracker
    ) is not None:  # it is `None` for messages sent without a tracker
        wa.logger.info(
            "order #%s: %s message %s",
            ref.order_id,
            ref.stage.value,
            status.status.value,
        )


@wa.on_message_status(filters.failed)
async def on_failed(_: WhatsApp, status: types.MessageStatus):
    # e.g. the 24h customer-service window closed before the order was ready.
    wa.logger.error("send failed (tracker=%s): %s", status.tracker, status.error)


@wa.on_message(filters.command("status", ignore_case=True))
async def order_status(_: WhatsApp, msg: types.Message):
    mine = [o for o in ORDERS.values() if o.customer == msg.from_user.bsuid]
    if not mine:
        await msg.reply("You have no orders yet — send /menu to place one.")
        return
    await msg.reply(
        "\n".join(f"#{o.id} — {o.stage.value} — ${o.total:.2f}" for o in mine)
    )


# Run with: pywa dev
