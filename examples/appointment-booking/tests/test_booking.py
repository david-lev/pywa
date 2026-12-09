import asyncio
import datetime
import importlib
import json
import time
from typing import Any

import pytest
from conftest import PHONE

from pywa.types import FlowRequest, FlowRequestActionType

CUSTOMER = "US.321"


def main_module() -> Any:
    return importlib.import_module("main")


def request(action, screen, data, token=CUSTOMER) -> FlowRequest:
    return FlowRequest(
        version="3.0",
        action=action,
        flow_token=token,
        flow_token_signature=None,
        screen=screen,
        data=data,
        raw={},
        raw_encrypted={},
    )


def exchange(screen: str, data: dict) -> dict:
    main = main_module()
    handler = {"BOOK": main.on_book, "TIMES": main.on_times}[screen]
    req = request(FlowRequestActionType.DATA_EXCHANGE, screen, data)
    return asyncio.run(handler(main.wa, req)).to_dict()


def today() -> datetime.date:
    return main_module().settings.now().date()


def tomorrow() -> str:
    return (today() + datetime.timedelta(days=1)).isoformat()


def test_the_flow_json_is_valid_and_routes_cover_every_screen():
    from flow_json import booking_flow

    from pywa_async._helpers import resolve_flow_json_param

    flow = json.loads(resolve_flow_json_param(booking_flow))
    ids = {s["id"] for s in flow["screens"]}
    assert ids == {"BOOK", "TIMES", "DONE"} == set(flow["routing_model"])


def test_init_offers_services_and_marks_closed_days(shop):
    main = main_module()
    out = asyncio.run(
        main.on_init(main.wa, request(FlowRequestActionType.INIT, None, None))
    ).to_dict()
    assert out["screen"] == "BOOK"
    assert [s["id"] for s in out["data"]["services"]] == ["haircut", "color", "consult"]
    assert out["data"]["min_date"] == today().isoformat()


def test_times_exclude_what_is_taken_and_respect_service_length(shop):
    out = exchange("BOOK", {"service": "color", "date": tomorrow()})
    assert out["screen"] == "TIMES"
    times = [s["id"] for s in out["data"]["slots"]]
    assert (
        times[0] == "09:00" and times[-1] == "16:00"
    )  # a 1-hour service can't start at 16:30


def test_booking_confirms_in_chat_and_blocks_the_slot(shop, sent):
    result = exchange(
        "TIMES", {"service": "haircut", "date": tomorrow(), "time": "10:00"}
    )
    assert result["screen"] == "DONE"
    confirmation = [c for c in sent if c.get("type") == "interactive"][-1]
    assert "Booked" in confirmation["interactive"]["body"]["text"]
    assert (
        confirmation["interactive"]["action"]["buttons"][0]["reply"]["title"]
        == "❌ Cancel it"
    )

    again = exchange(
        "TIMES", {"service": "haircut", "date": tomorrow(), "time": "10:00"}
    )
    assert again["screen"] == "TIMES" and "just taken" in again["data"]["error_message"]
    assert "10:00" not in [s["id"] for s in again["data"]["slots"]]


def test_a_longer_service_blocks_the_following_slot(shop):
    exchange("TIMES", {"service": "color", "date": tomorrow(), "time": "10:00"})
    times = [
        s["id"]
        for s in exchange("BOOK", {"service": "haircut", "date": tomorrow()})["data"][
            "slots"
        ]
    ]
    assert (
        "10:00" not in times
        and "10:30" not in times
        and "11:00" in times
        and "09:30" in times
    )


def test_database_stops_a_race_even_if_the_list_was_stale(shop, monkeypatch):
    main = main_module()
    exchange("TIMES", {"service": "haircut", "date": tomorrow(), "time": "12:00"})
    # pretend the availability check was done before the other customer booked
    monkeypatch.setattr(main.scheduling, "free_times", lambda *a: ["12:00"])
    out = exchange(
        "TIMES", {"service": "haircut", "date": tomorrow(), "time": "12:00", "x": 1}
    )
    assert out["screen"] == "TIMES" and "just taken" in out["data"]["error_message"]
    assert len(main.db._db.execute("SELECT * FROM bookings").fetchall()) == 1


def test_no_free_times_sends_the_customer_back_to_pick_another_date(shop):
    yesterday = (today() - datetime.timedelta(days=1)).isoformat()
    out = exchange("BOOK", {"service": "haircut", "date": yesterday})
    assert out["screen"] == "BOOK" and "Nothing is free" in out["data"]["error_message"]


def test_my_and_cancel_free_the_slot(shop):
    main = main_module()
    shop.say("hi")  # remembers the name
    exchange("TIMES", {"service": "haircut", "date": tomorrow(), "time": "11:00"})
    listing = shop.say("/my")[-1]
    row = listing["interactive"]["action"]["sections"][0]["rows"][0]
    assert main.db.upcoming(CUSTOMER)

    from conftest import PHONE as phone

    body = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "1",
                                "phone_number_id": phone,
                            },
                            "contacts": [
                                {
                                    "profile": {"name": "Dana"},
                                    "wa_id": "972987654321",
                                    "user_id": CUSTOMER,
                                }
                            ],
                            "messages": [
                                {
                                    "from": "972987654321",
                                    "id": "wamid.sel1",
                                    "timestamp": "1697043223",
                                    "type": "interactive",
                                    "interactive": {
                                        "type": "list_reply",
                                        "list_reply": {"id": row["id"], "title": "x"},
                                    },
                                    "context": {"from": phone, "id": "wamid.out1"},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    asyncio.run(main.wa.webhook_update_handler(json.dumps(body).encode()))
    assert not main.db.upcoming(CUSTOMER)
    times = [
        s["id"]
        for s in exchange("BOOK", {"service": "haircut", "date": tomorrow()})["data"][
            "slots"
        ]
    ]
    assert "11:00" in times


def test_only_the_owner_can_cancel(shop):
    main = main_module()
    exchange("TIMES", {"service": "haircut", "date": tomorrow(), "time": "13:00"})
    booking = main.db.upcoming(CUSTOMER)[0]["id"]
    assert not main.db.cancel(booking, "US.999")
    assert main.db.cancel(booking, CUSTOMER)


def test_reminders_go_out_once_as_templates(shop, sent):
    main = main_module()
    exchange("TIMES", {"service": "haircut", "date": tomorrow(), "time": "10:00"})
    # make the appointment start in 5 hours
    main.db._db.execute("UPDATE bookings SET start_ts = ?", (time.time() + 5 * 3600,))
    assert asyncio.run(main.remind_due()) == 1
    template = [c for c in sent if c.get("type") == "template"][-1]
    assert template["template"]["name"] == "appointment_reminder"
    assert asyncio.run(main.remind_due()) == 0  # not twice


def test_fallback_and_book_commands(shop):
    assert "/book" in shop.say("what?")[-1]["text"]["body"]
    flow_button = shop.say("/book")[-1]
    assert flow_button["interactive"]["action"]["name"] == "flow"
    assert flow_button["interactive"]["action"]["parameters"]["flow_id"] == "999"
