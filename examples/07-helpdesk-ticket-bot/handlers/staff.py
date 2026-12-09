"""Handlers for support agents: claim/close tickets, list the queue, toggle maintenance mode."""

import config
from store import Action, Rating, Status, TicketAction, tickets

from pywa_async import WhatsApp, filters, types

# Module state read by the maintenance filter below.
maintenance_mode = {"on": False}


async def close(wa: WhatsApp, ticket_id: str) -> None:
    if (ticket := tickets.get(ticket_id)) is None:
        return
    ticket.status = Status.CLOSED
    await wa.send_message(
        ticket.customer,
        f"Your ticket *{ticket.id}* is resolved. How did we do?",
        buttons=types.SectionList(
            button_title="Rate us",
            sections=[
                types.Section(
                    title="Rating",
                    rows=[
                        types.SectionRow("⭐" * s, callback_data=Rating(ticket.id, s))
                        for s in range(5, 0, -1)
                    ],
                )
            ],
        ),
    )


@WhatsApp.on_callback_button(config.is_staff, factory=TicketAction)
async def ticket_button(wa: WhatsApp, clb: types.CallbackButton[TicketAction]):
    ticket = tickets.get(clb.data.ticket_id)
    if ticket is None or ticket.status is Status.CLOSED:
        await clb.reply("That ticket is already closed.")
        return
    if clb.data.action is Action.CLAIM:
        ticket.status, ticket.agent = Status.CLAIMED, clb.from_user.bsuid
        await clb.reply(
            f"You took *{ticket.id}*. Messages from {ticket.customer_name} will be forwarded to you.\n"
            f"Reply with `/say {ticket.id} <text>`.",
            buttons=[
                types.Button(
                    "✅ Close", callback_data=TicketAction(ticket.id, Action.CLOSE)
                )
            ],
        )
        await wa.send_message(
            ticket.customer, f"👩‍💻 An agent picked up your ticket *{ticket.id}*."
        )
    else:
        await close(wa, ticket.id)
        await clb.reply(f"✅ {ticket.id} closed.")


@WhatsApp.on_message(
    config.is_staff & filters.command("tickets", ignore_case=True), priority=10
)
async def list_tickets(wa: WhatsApp, msg: types.Message):
    queue = tickets.open_tickets()
    await msg.reply(
        "\n".join(
            f"*{t.id}* [{t.status.value}] {t.customer_name}: {t.description[:60]}"
            for t in queue
        )
        or "🎉 No open tickets."
    )


@WhatsApp.on_message(
    config.is_staff & filters.command("say", ignore_case=True), priority=10
)
async def say(wa: WhatsApp, msg: types.Message):
    """`/say T0001 <text>`: relay an agent's answer to the customer."""
    rest = (msg.text or "").partition(" ")[2]
    ticket_id, _sep, text = rest.partition(" ")
    if (ticket := tickets.get(ticket_id)) is None or not text.strip():
        await msg.reply("Usage: /say <ticket_id> <text>")
        return
    await wa.send_message(ticket.customer, f"👩‍💻 {text.strip()}")
    await msg.react("📨")


@WhatsApp.on_message(
    config.is_staff & filters.command("maintenance", ignore_case=True), priority=10
)
async def maintenance(wa: WhatsApp, msg: types.Message):
    """`/maintenance on|off`: flip a flag that a *filter* reads at runtime."""
    maintenance_mode["on"] = (msg.text or "").lower().endswith("on")
    await msg.reply(
        f"🛠️ Maintenance mode is {'ON' if maintenance_mode['on'] else 'OFF'}."
    )


# Registered once, always: the filter decides on every update whether it applies. Priority 50
# puts it ahead of the normal customer handlers (10 and below).
@WhatsApp.on_message(
    ~config.is_staff & filters.new(lambda _, __: maintenance_mode["on"]),
    priority=50,
)
async def maintenance_notice(wa: WhatsApp, msg: types.Message):
    await msg.reply(
        "🛠️ We're doing some maintenance and will be back shortly. Your message was not lost."
    )
    msg.stop_handling()  # customers get *only* this; the normal handlers below are skipped
