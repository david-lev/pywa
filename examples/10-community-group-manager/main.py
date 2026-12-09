"""
Community Group Concierge Bot
===============================
Feature focus: the WhatsApp Groups API (`pywa.types.groups`) — creating and managing WhatsApp groups,
generating invite links, and approving/rejecting join requests, all via chat commands.

What makes this a usable concierge:

* **Stateless callbacks.** Join-request buttons carry `(group_id, request_id)` in typed `CallbackData`,
  so there is no in-memory cache to lose on restart: the handler just calls the API.
* **Bulk actions** (`approve_all`) for a long queue, and **confirmation** before anything destructive.
* **Two audiences.** Admin commands only work in a *private* chat with an admin (`filters.private &
  is_admin`), while ordinary members can use `/rules` inside a group (`filters.group`), including a
  private reply (`msg.reply(..., private=True)`) that doesn't spam the group.
* Admin access fails closed: an empty `ADMIN_NUMBERS` means nobody is an admin.
"""

import dataclasses
import os

import dotenv

from pywa_async import WhatsApp, errors, filters, types
from pywa_async.types.groups import GroupJoinApprovalMode

dotenv.load_dotenv()

wa = WhatsApp(
    phone_id=os.environ["PYWA_PHONE_ID"],
    token=os.environ["PYWA_TOKEN"],
    app_id=os.environ.get("PYWA_APP_ID"),
    app_secret=os.environ["PYWA_APP_SECRET"],
)

ADMIN_IDS = tuple(
    n.strip() for n in os.getenv("ADMIN_NUMBERS", "").split(",") if n.strip()
)
is_admin = filters.from_users(*ADMIN_IDS) if ADMIN_IDS else filters.false  # fail closed
admin_dm = (
    is_admin & filters.private
)  # admin commands: only in a private chat with an admin

RULES = os.getenv("GROUP_RULES", "1️⃣ Be kind  2️⃣ No spam  3️⃣ Stay on topic")


# ── Typed callback data ───────────────────────────────────────────────────────────────────────────


@dataclasses.dataclass(frozen=True, slots=True)
class Decide(types.CallbackData):
    """Approve or reject a single join request."""

    group_id: str
    request_id: str
    approve: bool


@dataclasses.dataclass(frozen=True, slots=True)
class Bulk(types.CallbackData):
    """Approve or reject every pending request of a group."""

    group_id: str
    approve: bool


@dataclasses.dataclass(frozen=True, slots=True)
class Confirm(types.CallbackData):
    """Second step of a destructive command."""

    action: str  # "delete" | "remove"
    group_id: str
    target: str = ""  # participant id, for "remove"


def arg(msg: types.Message, index: int = 1) -> str:
    """The `index`-th whitespace-separated word of the message ('' when missing)."""
    parts = (msg.text or "").split()
    return parts[index] if len(parts) > index else ""


# ── In groups: for everybody ──────────────────────────────────────────────────────────────────────


@wa.on_message(filters.group & filters.command("rules", ignore_case=True))
async def group_rules(_: WhatsApp, msg: types.Message):
    await msg.reply(f"📜 *Group rules*\n{RULES}")  # replies in the group


@wa.on_message(filters.group & filters.command("rules_dm", ignore_case=True))
async def group_rules_private(_: WhatsApp, msg: types.Message):
    await msg.reply(
        f"📜 *Group rules*\n{RULES}", private=True
    )  # replies in a private chat instead


@wa.on_message(filters.group)
async def ignore_other_group_chatter(_: WhatsApp, __: types.Message):
    """Stop here so group conversations never fall through to the admin handlers below."""


# ── In private: admins only ───────────────────────────────────────────────────────────────────────


@wa.on_message(~is_admin)
async def deny_non_admins(_: WhatsApp, msg: types.Message):
    await msg.reply("This number is not authorized to manage community groups.")


@wa.on_message(filters.command("help", "start", ignore_case=True) & admin_dm)
async def help_(_: WhatsApp, msg: types.Message):
    await msg.reply(
        "*Community group concierge*\n"
        "/create_group <name> — create a new group (join requests need approval)\n"
        "/groups — list your groups\n"
        "/invite <group_id> — get an invite link\n"
        "/requests <group_id> — review pending join requests\n"
        "/remove <group_id> <participant_id> — remove a participant\n"
        "/delete_group <group_id> — delete a group\n\n"
        "Members can send /rules inside a group."
    )


@wa.on_message(filters.command("create_group", ignore_case=True) & admin_dm)
async def create_group(_: WhatsApp, msg: types.Message):
    name = (msg.text or "").partition(" ")[2].strip()
    if not name:
        await msg.reply("Usage: /create_group <group name>")
        return
    try:
        op = await wa.create_group(
            subject=name,
            join_approval_mode=GroupJoinApprovalMode.APPROVAL_REQUIRED,
        )
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ Couldn't create the group: {e}")
        return
    await msg.reply(
        f"⏳ Creating group '{name}' (request: {op.request_id}). "
        "Send /groups in a few seconds to see it and grab its invite link."
    )


@wa.on_message(filters.command("groups", ignore_case=True) & admin_dm)
async def list_groups(_: WhatsApp, msg: types.Message):
    groups = list(await wa.get_groups())
    if not groups:
        await msg.reply("No groups yet — create one with /create_group <name>.")
        return
    await msg.reply(
        "*Your groups:*\n"
        + "\n".join(
            f"• {g.subject} — {g.total_participant_count} members\n  `{g.id}`"
            for g in groups
        )
    )


@wa.on_message(filters.command("invite", ignore_case=True) & admin_dm)
async def invite_link(_: WhatsApp, msg: types.Message):
    if not (group_id := arg(msg)):
        await msg.reply("Usage: /invite <group_id>")
        return
    try:
        group = await wa.get_group(group_id)
        invite = await group.get_invite_link()
    except errors.WhatsAppError as e:
        await msg.reply(f"❌ {e}")
        return
    await msg.reply(f"🔗 Invite link for '{group.subject}':\n{invite.link}")


# ── Join requests ─────────────────────────────────────────────────────────────────────────────────


@wa.on_message(filters.command("requests", ignore_case=True) & admin_dm)
async def pending_join_requests(_: WhatsApp, msg: types.Message):
    if not (group_id := arg(msg)):
        await msg.reply("Usage: /requests <group_id>")
        return
    requests = list(await wa.get_group_join_requests(group_id))
    if not requests:
        await msg.reply("No pending join requests for that group.")
        return
    if len(requests) > 1:
        await msg.reply(
            f"{len(requests)} people want to join.",
            buttons=[
                types.Button("✅ Approve all", callback_data=Bulk(group_id, True)),
                types.Button("❌ Reject all", callback_data=Bulk(group_id, False)),
            ],
        )
    for req in requests[
        :10
    ]:  # keep the chat readable; use the bulk buttons for long queues
        who = req.user.username or req.user.wa_id or req.user.bsuid
        await msg.reply(
            f"🙋 {who} wants to join.",
            buttons=[
                types.Button(
                    "✅ Approve", callback_data=Decide(group_id, req.id, True)
                ),
                types.Button(
                    "❌ Reject", callback_data=Decide(group_id, req.id, False)
                ),
            ],
        )


@wa.on_callback_button(is_admin, factory=Decide)
async def decide(_: WhatsApp, clb: types.CallbackButton[Decide]):
    ids = (clb.data.request_id,)
    try:
        if clb.data.approve:
            await wa.approve_group_join_requests(clb.data.group_id, ids)
        else:
            await wa.reject_group_join_requests(clb.data.group_id, ids)
    except errors.WhatsAppError as e:  # e.g. already handled by another admin
        await clb.reply(f"❌ Couldn't update that request: {e}")
        return
    await clb.reply("✅ Approved." if clb.data.approve else "❌ Rejected.")


@wa.on_callback_button(is_admin, factory=Bulk)
async def decide_all(_: WhatsApp, clb: types.CallbackButton[Bulk]):
    pending = await wa.get_group_join_requests(clb.data.group_id)
    try:
        if clb.data.approve:
            await pending.approve_all(
                fetch_all=True, sleep=0.2
            )  # `sleep` stays under rate limits
        else:
            await pending.reject_all(fetch_all=True, sleep=0.2)
    except errors.WhatsAppError as e:
        await clb.reply(f"❌ Couldn't update the requests: {e}")
        return
    await clb.reply(
        "✅ Approved everyone." if clb.data.approve else "❌ Rejected everyone."
    )


# ── Destructive commands: ask first ───────────────────────────────────────────────────────────────


@wa.on_message(filters.command("remove", ignore_case=True) & admin_dm)
async def remove_participant(_: WhatsApp, msg: types.Message):
    group_id, target = arg(msg, 1), arg(msg, 2)
    if not group_id or not target:
        await msg.reply("Usage: /remove <group_id> <participant_wa_id_or_bsuid>")
        return
    await msg.reply(
        f"Remove {target} from the group?",
        buttons=[
            types.Button(
                "🚫 Remove", callback_data=Confirm("remove", group_id, target)
            ),
            types.Button("Keep", callback_data=Confirm("keep", group_id)),
        ],
    )


@wa.on_message(filters.command("delete_group", ignore_case=True) & admin_dm)
async def delete_group(_: WhatsApp, msg: types.Message):
    if not (group_id := arg(msg)):
        await msg.reply("Usage: /delete_group <group_id>")
        return
    await msg.reply(
        f"Delete group {group_id}? This cannot be undone.",
        buttons=[
            types.Button("🗑️ Delete", callback_data=Confirm("delete", group_id)),
            types.Button("Keep", callback_data=Confirm("keep", group_id)),
        ],
    )


@wa.on_callback_button(is_admin, factory=Confirm)
async def confirmed(_: WhatsApp, clb: types.CallbackButton[Confirm]):
    data = clb.data
    try:
        if data.action == "remove":
            await wa.remove_group_participants(data.group_id, [data.target])
            await clb.reply(f"🚫 Removed {data.target}.")
        elif data.action == "delete":
            await wa.delete_group(data.group_id)
            await clb.reply("🗑️ Deleting the group.")
        else:
            await clb.reply("Okay, nothing was changed.")
    except errors.WhatsAppError as e:
        await clb.reply(f"❌ {e}")


# Run with: pywa dev
