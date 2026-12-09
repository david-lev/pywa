"""Cross-cutting handlers that observe every update but never "own" it.

They run first (high `priority`), do their work, then call `continue_handling()` so the handler that
actually answers the message still runs. `continue_handling()` works by raising, so it must be the
last statement — and code after it (or a bare `except Exception` around it) never runs / swallows it.
"""

from store import tickets

from pywa_async import WhatsApp, types


@WhatsApp.on_message(priority=100)
async def audit_and_enrich(wa: WhatsApp, msg: types.Message):
    # Share data with later handlers for *this* update via `shared_data` (no globals, no re-lookups).
    msg.shared_data["ticket"] = tickets.active_for(msg.from_user.bsuid)
    wa.logger.info("[audit] %s: %r", msg.from_user.bsuid, msg.text or msg.type)
    msg.continue_handling()


@WhatsApp.on_edited_message
async def on_edit(wa: WhatsApp, edited: types.EditedMessage):
    text = edited.message.text  # the *updated* message is nested under `.message`
    wa.logger.info("[audit] %s edited a message to: %r", edited.from_user.bsuid, text)
    if text and (ticket := tickets.active_for(edited.from_user.bsuid)):
        ticket.messages.append(f"(edited) {text}")


@WhatsApp.on_deleted_message
async def on_delete(wa: WhatsApp, deleted: types.DeletedMessage):
    wa.logger.info("[audit] a message from %s was deleted", deleted.from_user.bsuid)
