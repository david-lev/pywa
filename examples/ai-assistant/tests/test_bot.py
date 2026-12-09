import importlib
import json
import types
from typing import Any

import llm
import pytest
from conftest import texts


def tool_call(name, args):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "c1",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
        ],
    }


@pytest.fixture
def model(monkeypatch):
    """Script the LLM: `model.replies` is a list of assistant messages, `model.seen` records every request."""

    m = types.SimpleNamespace(replies=[], seen=[])

    async def fake_chat(messages, tools=None):
        m.seen.append(json.loads(json.dumps(messages)))
        if not m.replies:
            raise llm.LLMError("no scripted reply")
        return m.replies.pop(0)

    monkeypatch.setattr(llm, "chat", fake_chat)
    return m


def test_answers_and_remembers(bot, model):
    model.replies = [
        {"role": "assistant", "content": "We open at **09:00**."},
        {"role": "assistant", "content": "Yes."},
    ]
    assert texts(bot.say("when do you open?")) == [
        "We open at *09:00*."
    ]  # markdown -> WhatsApp
    bot.say("and on friday?")
    history = [m for m in model.seen[1] if m["role"] != "system"]
    assert [m["content"] for m in history] == [
        "when do you open?",
        "We open at **09:00**.",
        "and on friday?",
    ]
    assert (
        "Acme Store" in model.seen[0][0]["content"]
        and "Returns" in model.seen[0][0]["content"]
    )


def test_order_lookup_tool_is_scoped_to_the_customer(bot, model):
    bot.say("/demo")
    model.replies = [
        tool_call("lookup_order", {"order_id": "A1001"}),
        {"role": "assistant", "content": "It ships tomorrow."},
    ]
    assert texts(bot.say("where is A1001?")) == ["It ships tomorrow."]
    assert "shipped" in model.seen[-1][-1]["content"]

    # somebody else asking for the same order id gets nothing
    model.replies = [
        tool_call("lookup_order", {"order_id": "A1001"}),
        {"role": "assistant", "content": "I can't find it."},
    ]
    bot.say("where is A1001?", user="972555000222")
    assert "no such order" in model.seen[-1][-1]["content"]


def test_escalation_notifies_staff_and_mutes_the_bot(bot, model):
    model.replies = [
        tool_call("escalate_to_human", {"reason": "angry"}),
        {"role": "assistant", "content": "A human will follow up."},
    ]
    calls = bot.say("let me talk to a person")
    staff = [c for c in calls if c.get("to") == "972111111111"]
    assert staff and "needs a human" in staff[0]["text"]["body"]
    assert "US.321" in staff[0]["text"]["body"]

    model.seen.clear()
    calls = bot.say("hello??")  # muted: no LLM call, just a 👀 reaction
    assert not model.seen and [c["type"] for c in calls] == ["reaction"]

    calls = bot.say("/resume US.321", user="972111111111")
    assert any("back with our assistant" in t for t in texts(calls))
    model.replies = [{"role": "assistant", "content": "Hi again"}]
    assert texts(bot.say("hello")) == ["Hi again"]


def test_llm_failure_gets_a_polite_fallback(bot, model):
    assert "trouble" in texts(bot.say("hi"))[-1]


def test_rate_limit(bot, model):
    model.replies = [{"role": "assistant", "content": "ok"}] * 10
    results = [texts(bot.say(f"q{i}"))[-1] for i in range(7)]
    assert results[:5] == ["ok"] * 5 and "very fast" in results[5]


def test_voice_notes_and_reset(bot, model):
    assert "text messages" in texts(bot.say(kind="audio"))[-1]
    model.replies = [{"role": "assistant", "content": "a"}]
    bot.say("hi")
    bot.say("/reset")
    model.replies = [{"role": "assistant", "content": "b"}]
    bot.say("hi again")
    assert [m["content"] for m in model.seen[-1] if m["role"] == "user"] == ["hi again"]


def test_long_answers_are_split():
    main: Any = importlib.import_module("main")
    chunks = main.chunks
    parts = chunks(("para " * 300 + "\n\n") * 5)
    assert len(parts) > 1 and all(len(p) <= 4096 for p in parts)
