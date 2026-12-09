import importlib
import json
from typing import Any

from conftest import PHONE

A, B, C = "972501111111", "972502222222", "972503333333"
THROTTLE = {
    "message": "Rate limit hit",
    "code": 130429,
    "type": "OAuthException",
    "fbtrace_id": "x",
}
STOPPED = {
    "message": "Stopped marketing",
    "code": 131050,
    "type": "OAuthException",
    "fbtrace_id": "x",
}
REJECTED = {
    "message": "Message undeliverable",
    "code": 131026,
    "type": "OAuthException",
    "fbtrace_id": "x",
}


def cli() -> Any:
    return importlib.import_module("campaigns")


def make(env, *phones: str, params=None) -> int:
    env.seed(*phones)
    campaign_id, _ = env.db.create_campaign(
        "Test", "weekly_deals", params or {"headline": "20% off"}
    )
    return campaign_id


def test_import_needs_consent_and_never_undoes_an_opt_out(env, tmp_path):
    csv_file = tmp_path / "c.csv"
    csv_file.write_text(
        "phone,name,consent\n+972 50-111-1111,Dana,yes\n972502222222,Yossi,no\nabc,Bad,yes\n972503333333,Noa,YES\n"
    )
    assert cli().import_contacts(str(csv_file)) == {
        "added": 2,
        "updated": 0,
        "kept-opted-out": 0,
        "no-consent": 1,
        "invalid-phone": 1,
    }
    env.db.set_opt_in(C, False, "reply: STOP")
    assert cli().import_contacts(str(csv_file))["kept-opted-out"] == 1
    assert not env.db.is_opted_in(C)


def test_the_audience_is_frozen_when_the_campaign_is_created(env):
    campaign_id = make(env, A, B)
    env.seed(C)  # joins afterwards: not part of this campaign
    assert [r["phone"] for r in env.db.pending(campaign_id)] == [A, B]


def test_sends_personalized_templates_and_records_message_ids(env, graph):
    campaign_id = make(env, A, B)
    result = env.run(campaign_id)
    assert (result.sent, result.failed, result.skipped) == (2, 0, 0)
    first = graph.calls[0]["template"]
    assert first["name"] == "weekly_deals"
    texts = [p["text"] for p in first["components"][0]["parameters"]]
    assert "N11" in texts and "20% off" in texts
    assert env.db.report(campaign_id)["by_status"] == {"accepted": 2}
    assert env.db.campaign(campaign_id)["status"] == "done"


def test_running_again_never_messages_anyone_twice(env, graph):
    campaign_id = make(env, A, B)
    env.run(campaign_id)
    again = env.run(campaign_id)
    assert again.sent == 0 and len(graph.calls) == 2


def test_someone_who_opts_out_after_creation_is_skipped(env, graph):
    campaign_id = make(env, A, B)
    env.says(B, "STOP")
    result = env.run(campaign_id)
    assert graph.recipients() == [A] and result.skipped == 1
    assert env.db.report(campaign_id)["by_status"] == {"accepted": 1, "skipped": 1}


def test_whatsapp_telling_us_to_stop_opts_the_contact_out(env, graph):
    campaign_id = make(env, A, B)
    graph.errors[A] = (400, STOPPED)
    result = env.run(campaign_id)
    assert result.failed == 1 and result.sent == 1
    assert not env.db.is_opted_in(A) and env.db.is_opted_in(B)


def test_a_rejected_number_fails_alone_and_is_reported(env, graph):
    campaign_id = make(env, A, B)
    graph.errors[A] = (400, REJECTED)
    env.run(campaign_id)
    report = env.db.report(campaign_id)
    assert report["by_status"] == {"failed": 1, "accepted": 1}
    assert list(report["errors"]) == [
        "131026: " + report["errors"].popitem()[0].split(": ", 1)[1]
    ]


def test_throttling_stops_the_run_and_a_later_run_continues(env, graph):
    phones = [f"97250{i:07d}" for i in range(1, 9)]
    campaign_id = make(env, *phones)
    for p in phones:
        graph.errors[p] = (429, THROTTLE)
    result = env.run(campaign_id, concurrency=1)
    assert result.stopped and "throttling" in result.stopped and result.sent == 0
    assert env.db.campaign(campaign_id)["status"] == "ready"
    assert len(env.db.pending(campaign_id)) == len(
        phones
    )  # nobody was lost or marked failed

    graph.errors.clear()
    assert env.run(campaign_id).sent == len(phones)


def test_dry_run_sends_nothing(env, graph):
    campaign_id = make(env, A, B)
    env.db.set_opt_in(B, False, "test")
    result = env.run(campaign_id, dry_run=True)
    assert (result.sent, result.skipped) == (1, 1) and not graph.calls


def test_delivery_webhooks_move_forward_only(env):
    campaign_id = make(env, A)
    env.run(campaign_id)
    env.status(campaign_id, A, "read")
    env.status(campaign_id, A, "delivered")  # late: ignored
    assert env.db.report(campaign_id)["by_status"] == {"read": 1}


def test_a_failure_webhook_is_recorded(env):
    campaign_id = make(env, A)
    env.run(campaign_id)
    env.status(campaign_id, A, "failed", REJECTED)
    report = env.db.report(campaign_id)
    assert report["by_status"] == {"failed": 1}


def test_stop_and_start_replies(env, graph):
    env.seed(A)
    env.says(A, "stop")
    assert (
        not env.db.is_opted_in(A) and "unsubscribed" in graph.calls[-1]["text"]["body"]
    )
    env.says(A, "START")
    assert env.db.is_opted_in(A)


def test_whatsapps_own_marketing_preference(env):
    env.seed(A)
    prefs = {
        "contacts": [{"profile": {"name": "X"}, "wa_id": A, "user_id": "US.111"}],
        "user_preferences": [
            {
                "wa_id": A,
                "detail": "User requested to stop marketing messages",
                "category": "marketing_messages",
                "value": "stop",
                "timestamp": 1731705721,
            }
        ],
    }
    env.webhook("user_preferences", prefs)
    assert not env.db.is_opted_in(A)
    prefs["user_preferences"][0]["value"] = "resume"
    env.webhook("user_preferences", prefs)
    assert env.db.is_opted_in(A)


def test_params_parsing():
    assert cli().parse_params(["headline=20% off", "x=a=b"]) == {
        "headline": "20% off",
        "x": "a=b",
    }
    assert json.dumps({}) and PHONE
