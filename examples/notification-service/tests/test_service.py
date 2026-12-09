import asyncio
import time

TRANSIENT = {
    "message": "Rate limit hit",
    "code": 130429,
    "type": "OAuthException",
    "fbtrace_id": "x",
}
PERMANENT = {
    "message": "Message undeliverable",
    "code": 131026,
    "type": "OAuthException",
    "fbtrace_id": "x",
}


def test_requires_the_api_key(svc):
    assert svc.send(headers={}).status_code == 401
    assert svc.send(headers={"X-API-Key": "wrong" * 5}).status_code == 401


def test_sends_a_template_and_returns_the_notification(svc, graph):
    r = svc.send(key="order-1")
    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "accepted" and body["message_id"].startswith("wamid.")
    sent = graph.calls[0]
    assert (
        sent["to"] == "972501234567" and sent["template"]["name"] == "order_shipped"
    )  # number normalized
    assert (
        svc.request("GET", f"/notifications/{body['id']}", headers=svc.headers).json()[
            "status"
        ]
        == "accepted"
    )


def test_idempotency_key_never_sends_twice(svc, graph):
    first, second = svc.send(key="same"), svc.send(key="same")
    assert first.json()["id"] == second.json()["id"] and len(graph.calls) == 1


def test_validation(svc, graph):
    assert svc.send(template="nope").status_code == 422
    assert svc.send(params={"name": "x"}).status_code == 422
    assert svc.send(to="not-a-number").status_code == 422
    assert not graph.calls


def test_status_webhooks_only_move_forward(svc):
    notification = svc.send().json()["id"]
    tracker = svc.main.Tracker(notification).to_str()
    svc.webhook("read", tracker)
    svc.webhook("delivered", tracker)  # arrives late: must not move it back from `read`
    assert (
        svc.request(
            "GET", f"/notifications/{notification}", headers=svc.headers
        ).json()["status"]
        == "read"
    )


def test_permanent_failure_is_a_502_and_recorded(svc, graph):
    graph.fail_next = [(400, PERMANENT)]
    r = svc.send()
    assert r.status_code == 502
    detail = r.json()["detail"]
    assert (
        detail["status"] == "failed"
        and detail["error"]["code"] == 131026
        and detail["attempts"] == 1
    )


def test_failure_webhook_marks_the_notification_failed(svc):
    notification = svc.send().json()["id"]
    svc.webhook("failed", svc.main.Tracker(notification).to_str(), PERMANENT)
    row = svc.request(
        "GET", f"/notifications/{notification}", headers=svc.headers
    ).json()
    assert row["status"] == "failed" and row["error"]["code"] == 131026


def test_transient_failure_is_retried_with_backoff(svc, graph):
    graph.fail_next = [(429, TRANSIENT)]
    r = svc.send()
    assert r.status_code == 202 and r.json()["status"] == "retry"
    notification = r.json()["id"]

    assert asyncio.run(_run_due(svc)) == 0  # not due yet
    svc.main.db._db.execute(
        "UPDATE notifications SET next_attempt = ?", (time.time() - 1,)
    )
    assert asyncio.run(_run_due(svc)) == 1
    assert (
        svc.request(
            "GET", f"/notifications/{notification}", headers=svc.headers
        ).json()["status"]
        == "accepted"
    )


def test_gives_up_after_max_attempts(svc, graph):
    graph.fail_next = [(429, TRANSIENT)] * 5
    notification = svc.send().json()["id"]
    for _ in range(5):
        svc.main.db._db.execute(
            "UPDATE notifications SET next_attempt = ?", (time.time() - 1,)
        )
        asyncio.run(_run_due(svc))
    row = svc.request(
        "GET", f"/notifications/{notification}", headers=svc.headers
    ).json()
    assert (
        row["status"] == "failed"
        and row["error"]["code"] == 130429
        and row["attempts"] == 3
    )


def test_opt_out_and_back_in(svc, graph):
    svc.customer_says("STOP")
    blocked = svc.send()
    assert blocked.status_code == 409 and not [
        c for c in graph.calls if c.get("type") == "template"
    ]
    svc.customer_says("start")
    assert svc.send().status_code == 202


def test_stats(svc):
    svc.send(key="a")
    svc.send(key="b")
    assert svc.request("GET", "/stats", headers=svc.headers).json() == {"accepted": 2}


async def _run_due(svc) -> int:
    ran = 0
    for row in svc.main.db.due_retries():
        if svc.main.db.claim_retry(row["id"]):
            await svc.main.attempt(row["id"])
            ran += 1
    return ran
