"""Handlers for customers: open tickets, chat with the agent, rate the service."""

import config
from store import Action, Rating, TicketAction, tickets

from pywa_async import WhatsApp, filters, types

# `shared_data["ticket"]` is filled in by `handlers/audit.py`, which runs before everything else.
has_active_ticket = filters.new(
    lambda _, msg: msg.shared_data.get("ticket") is not None, name="has_active_ticket"
)


@WhatsApp.on_message(
    ~config.is_staff & filters.command("ticket", ignore_case=True), priority=10
)
async def open_ticket(wa: WhatsApp, msg: types.Message):
    description = (msg.text or "").partition(" ")[2].strip()
    if not description:
        await msg.reply("Usage: /ticket <describe your problem>")
        return
    if (existing := msg.shared_data["ticket"]) is not None:
        await msg.reply(f"You already have an open ticket: *{existing.id}*.")
        return
    ticket = tickets.create(
        msg.from_user.bsuid, msg.from_user.name or "Customer", description
    )
    await msg.reply(
        f"🎫 Ticket *{ticket.id}* opened. An agent will pick it up shortly."
    )
    for staff_id in config.STAFF_IDS:
        await wa.send_message(
            staff_id,
            f"🆕 *{ticket.id}* from {ticket.customer_name}:\n{description}",
            buttons=[
                types.Button(
                    "🙋 Claim", callback_data=TicketAction(ticket.id, Action.CLAIM)
                ),
                types.Button(
                    "✅ Close", callback_data=TicketAction(ticket.id, Action.CLOSE)
                ),
            ],
        )


@WhatsApp.on_message(~config.is_staff & has_active_ticket & filters.text, priority=5)
async def relay_to_agent(wa: WhatsApp, msg: types.Message):
    """Any other text from a customer with an open ticket is added to it and forwarded to its agent."""
    ticket = msg.shared_data["ticket"]
    ticket.messages.append(msg.text or "")
    if ticket.agent:
        await wa.send_message(
            ticket.agent, f"💬 *{ticket.id}* {ticket.customer_name}: {msg.text}"
        )
    await msg.react("📨")


@WhatsApp.on_callback_selection(factory=Rating)
async def rated(wa: WhatsApp, sel: types.CallbackSelection[Rating]):
    wa.logger.info("ticket %s rated %s/5", sel.data.ticket_id, sel.data.score)
    await sel.reply("Thanks for the feedback! 💚")


@WhatsApp.on_message(filters.text)  # lowest priority: nothing else matched
async def fallback(wa: WhatsApp, msg: types.Message):
    await msg.reply("Send /ticket <description> to open a support ticket.")
