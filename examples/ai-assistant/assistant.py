"""The agent loop: history + knowledge + tools -> reply text. No WhatsApp code in here, so it is easy to test."""

import dataclasses
import json
from collections.abc import Awaitable, Callable
from typing import Any

import db
import llm
from config import settings

SYSTEM_PROMPT = """You are the WhatsApp support assistant of {business}.
Answer ONLY from the knowledge below and from tool results. If you don't know, say so and offer to
connect the customer with a human (call `escalate_to_human`). Never invent order details, prices or policies.
Reply in the customer's language. Keep answers short: this is a chat, not an email.
Use WhatsApp formatting: *bold*, _italic_. No markdown headings, no tables.

# Knowledge
{knowledge}
"""

MAX_TOOL_ROUNDS = 4


@dataclasses.dataclass(slots=True)
class Context:
    """Who is asking. Tools receive it, so they can only touch this customer's data."""

    user: str
    name: str
    escalate: Callable[[str], Awaitable[None]]


def _tool(name: str, description: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
            },
        },
    }


TOOLS = [
    _tool(
        "lookup_order",
        "Get the status of one of the customer's orders.",
        {"order_id": {"type": "string", "description": "e.g. A1001"}},
    ),
    _tool(
        "escalate_to_human",
        "Hand the conversation to a human agent (customer asks for one, is upset, or you cannot help).",
        {"reason": {"type": "string", "description": "one short sentence"}},
    ),
]


async def run_tool(ctx: Context, name: str, arguments: dict[str, Any]) -> str:
    if name == "lookup_order":
        order = db.find_order(str(arguments.get("order_id", "")), ctx.user)
        return json.dumps(order or {"error": "no such order for this customer"})
    if name == "escalate_to_human":
        await ctx.escalate(str(arguments.get("reason", "")))
        return json.dumps(
            {"ok": True, "note": "tell the customer a human will follow up"}
        )
    return json.dumps({"error": f"unknown tool {name}"})


def knowledge() -> str:
    try:
        return settings.knowledge_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "(no knowledge file)"


async def respond(ctx: Context, text: str) -> str:
    """Answer one customer message and remember the exchange."""
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT.format(
                business=settings.business_name, knowledge=knowledge()
            ),
        },
        *db.history(ctx.user, settings.history_turns),
        {"role": "user", "content": text},
    ]
    for _ in range(MAX_TOOL_ROUNDS):
        reply = await llm.chat(messages, TOOLS)
        calls = reply.get("tool_calls")
        if not calls:
            answer = (reply.get("content") or "").strip()
            break
        messages.append(reply)
        for call in calls:
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except ValueError:
                args = {}
            result = await run_tool(ctx, call["function"]["name"], args)
            messages.append(
                {"role": "tool", "tool_call_id": call["id"], "content": result}
            )
    else:
        answer = ""
    if not answer:
        raise llm.LLMError("the model produced no answer")
    db.add_message(ctx.user, "user", text)
    db.add_message(ctx.user, "assistant", answer)
    return answer
