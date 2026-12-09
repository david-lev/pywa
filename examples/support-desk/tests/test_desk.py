from conftest import AGENT_A, AGENT_B, claim_data, texts, to

CUSTOMER = "972987654321"
CUSTOMER_ID, AGENT_A_ID = "US.321", "US.111"  # sends to a known user go out by BSUID


def start(desk, text="my package never arrived"):
    calls = desk.say(text, CUSTOMER)
    return calls


def test_new_conversation_notifies_every_agent_and_acks_the_customer(desk):
    calls = start(desk)
    assert any("shortly" in t for t in texts(calls))
    assert {to(c) for c in calls if c.get("type") == "interactive"} == {
        AGENT_A,
        AGENT_B,
    }
    assert "my package never arrived" in str(calls)


def test_only_the_first_claim_wins(desk):
    calls = start(desk)
    a = desk.tap(claim_data(calls, AGENT_A), AGENT_A)
    assert any("You have" in t for t in texts(a)) and any(
        "support is here" in t for t in texts(a)
    )
    b = desk.tap(claim_data(calls, AGENT_B), AGENT_B)
    assert any("already taken" in t for t in texts(b))


def test_customer_messages_reach_the_agent_and_replies_route_back(desk):
    calls = start(desk)
    desk.tap(claim_data(calls, AGENT_A), AGENT_A)

    relayed = desk.say("it was supposed to come monday", CUSTOMER)
    assert (
        to(relayed[0]) == AGENT_A_ID and "it was supposed" in relayed[0]["text"]["body"]
    )
    relay_id = (
        f"wamid.out{len(desk.sent)}"  # id of the message the bot just sent to the agent
    )

    back = desk.say("Sorry about that, checking now", AGENT_A, reply_to=relay_id)
    assert to(back[0]) == CUSTOMER_ID and back[0]["text"]["body"].startswith(
        "Sorry about that"
    )
    assert back[1]["type"] == "reaction"  # ✅ delivered


def test_agent_with_one_conversation_does_not_need_to_reply_to(desk):
    calls = start(desk)
    desk.tap(claim_data(calls, AGENT_A), AGENT_A)
    back = desk.say("on it", AGENT_A)
    assert to(back[0]) == CUSTOMER_ID


def test_two_conversations_require_a_reply_target(desk):
    other = "972555000333"
    for who in (CUSTOMER, other):
        calls = desk.say("help", who)
        desk.tap(claim_data(calls, AGENT_A), AGENT_A)
    assert "Reply to one of their messages" in texts(desk.say("hello?", AGENT_A))[0]


def test_media_is_copied_to_the_agent(desk):
    calls = start(desk)
    desk.tap(claim_data(calls, AGENT_A), AGENT_A)
    photo = {
        "type": "image",
        "image": {
            "id": "1234567890123",
            "mime_type": "image/jpeg",
            "sha256": "x",
            "caption": "damaged box",
        },
    }
    out = desk.feed(photo, CUSTOMER)
    assert to(out[0]) == AGENT_A_ID and out[0]["type"] == "image"
    assert "damaged box" in out[0]["image"]["caption"]


def test_close_asks_for_a_rating_and_a_new_message_opens_a_new_conversation(desk):
    calls = start(desk)
    desk.tap(claim_data(calls, AGENT_A), AGENT_A)
    closed = desk.say("/close", AGENT_A)
    rating = [c for c in closed if to(c) == CUSTOMER_ID]
    assert rating and len(rating[0]["interactive"]["action"]["buttons"]) == 3
    desk.tap(rating[0]["interactive"]["action"]["buttons"][0]["reply"]["id"], CUSTOMER)
    assert desk.main.db.get(1)["rating"] == 3
    assert any("shortly" in t for t in texts(start(desk, "another problem")))


def test_a_closed_24h_window_blocks_free_text_and_points_to_reopen(desk):
    calls = start(desk)
    desk.tap(claim_data(calls, AGENT_A), AGENT_A)
    desk.main.db._db.execute(
        "UPDATE conversations SET last_customer_at = last_customer_at - 90000"
    )
    out = desk.say("hi, any news?", AGENT_A)
    assert "/reopen #1" in texts(out)[0] and all(to(c) == AGENT_A_ID for c in out)
    sent_template = desk.say("/reopen", AGENT_A)
    assert (
        sent_template[0]["type"] == "template" and to(sent_template[0]) == CUSTOMER_ID
    )


def test_outside_business_hours_the_customer_is_told(desk, monkeypatch):
    monkeypatch.setattr(
        desk.main.settings.__class__, "is_open", lambda self, now=None: False
    )
    assert any("closed right now" in t for t in texts(desk.say("hi", CUSTOMER)))


def test_queue_command(desk):
    start(desk)
    assert "#1 Dana" in texts(desk.say("/queue", AGENT_A))[0]
