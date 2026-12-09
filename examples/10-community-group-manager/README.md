# 👥 Community Group Concierge Bot

> 🤖 **AI-generated example.** This bot and its README were written by an AI coding assistant
> for pywa's example gallery. It's meant as a learning reference, not vetted
> production code — please read through it before running it.

**Feature focus:** the [WhatsApp Groups API](https://pywa.readthedocs.io/en/latest/content/groups/)
(`pywa.types.groups`) — creating and managing WhatsApp groups, generating invite links, and
approving/rejecting join requests, all via chat commands.

## What it demonstrates

- `wa.create_group(subject=..., join_approval_mode=GroupJoinApprovalMode.APPROVAL_REQUIRED)`,
  `wa.get_groups()` / `wa.get_group(group_id)`, `group.get_invite_link()`
- **Stateless join-request buttons**: typed `CallbackData` carries `(group_id, request_id)`, and the
  handler calls `wa.approve_group_join_requests(...)` — no in-memory cache to lose on restart
- **Bulk actions** with `GroupJoinRequestsResult.approve_all()` / `reject_all()`
- **Confirmation** before `wa.remove_group_participants(...)` / `wa.delete_group(...)`
- **Two audiences**: admin commands only in a private chat (`filters.private & is_admin`), while any
  member can use `/rules` inside a group (`filters.group`), or `/rules_dm` for a private reply
  (`msg.reply(..., private=True)`)
- Access control that fails closed: an empty `ADMIN_NUMBERS` means nobody is an admin

## Prerequisites

- Python 3.10+
- A Meta App with the WhatsApp product added, with the **Groups** feature enabled

## Setup

```bash
cd examples/10-community-group-manager
uv sync && source .venv/bin/activate
cp .env.example .env
# edit .env — set ADMIN_NUMBERS to your own WhatsApp ID!
```

## Run

```bash
pywa dev
```

## Try it

From an `ADMIN_NUMBERS` number, in a private chat with the bot, send `/help`, then:

1. `/create_group Book Club` → creates a new group (creation is asynchronous on WhatsApp's side).
2. `/groups` → lists your groups and their IDs.
3. `/invite <group_id>` → get an invite link to share with people you want to join.
4. Once people request to join, `/requests <group_id>` shows each pending request with
   "Approve"/"Reject" buttons, plus "Approve all"/"Reject all" when there are several.
5. `/remove <group_id> <participant_id>` / `/delete_group <group_id>` ask for confirmation first.

Inside a group the bot is in, anyone can send `/rules` (or `/rules_dm`).

## Notes

The bot keeps no state of its own: every button carries what it needs, so restarting never breaks an
open request list. Set `GROUP_RULES` to change the text `/rules` sends.

## Async / sync

This example is written with `pywa_async`. Run `pywa new examples 10-community-group-manager --async`
to fetch it as-is, or omit `--async` to get an automatically generated synchronous (`pywa`)
version instead.
