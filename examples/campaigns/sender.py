"""Send a campaign: paced, resumable, opt-out aware, and kind to WhatsApp's limits."""

import asyncio
import dataclasses
import json
from typing import Any

import db
import httpx

from pywa_async import WhatsApp, errors
from pywa_async.types import CallbackData
from pywa_async.types.templates import BodyText, TemplateLanguage

MAX_CONSECUTIVE_THROTTLES = 5


@dataclasses.dataclass(frozen=True, slots=True)
class Ref(CallbackData):
    """Attached to every message; it comes back on the delivery status so we know whose row to update."""

    campaign: int
    phone: str


@dataclasses.dataclass(slots=True)
class Result:
    sent: int = 0
    skipped: int = 0
    failed: int = 0
    stopped: str | None = None  # why the run ended early, if it did


async def run(
    wa: WhatsApp,
    campaign_id: int,
    *,
    rate: float = 20,
    concurrency: int = 10,
    dry_run: bool = False,
    throttle_pause: float = 30,
) -> Result:
    campaign = db.campaign(campaign_id)
    if campaign is None:
        raise ValueError(f"no campaign {campaign_id}")
    static: dict[str, Any] = json.loads(campaign["params"])
    rows = db.pending(campaign_id)
    result = Result()
    if dry_run:
        result.sent = sum(1 for r in rows if db.is_opted_in(r["phone"]))
        result.skipped = len(rows) - result.sent
        return result

    db.set_campaign_status(campaign_id, "running")
    slots = asyncio.Semaphore(concurrency)
    stop = asyncio.Event()
    throttles = 0
    tasks: set[asyncio.Task] = set()

    async def one(phone: str, name: str) -> None:
        nonlocal throttles
        async with slots:
            if stop.is_set() or not db.claim(campaign_id, phone):
                return
            if not db.is_opted_in(
                phone
            ):  # they may have opted out since the campaign was created
                db.skip(campaign_id, phone, "opted out")
                result.skipped += 1
                return
            try:
                sent = await wa.send_template(
                    to=phone,
                    name=campaign["template"],
                    language=TemplateLanguage.ENGLISH_US,
                    params=[BodyText.params(**{"name": name or "there", **static})],
                    tracker=Ref(campaign_id, phone),
                )
            except errors.UserStoppedMarketingMessages as e:
                db.set_opt_in(phone, False, "whatsapp: stopped marketing")
                db.fail(campaign_id, phone, e.code, str(e))
                result.failed += 1
            except (
                errors.ThrottlingError,
                errors.ServiceUnavailable,
                httpx.TransportError,
            ) as e:
                db.release(
                    campaign_id, phone
                )  # not the customer's fault: keep it pending for the next run
                throttles += 1
                if throttles >= MAX_CONSECUTIVE_THROTTLES:
                    result.stopped = f"WhatsApp is throttling us ({e}); run `send` again later to continue"
                    stop.set()
                else:
                    await asyncio.sleep(throttle_pause)
            except errors.WhatsAppError as e:
                db.fail(campaign_id, phone, e.code, str(e))
                result.failed += 1
            else:
                throttles = 0
                db.accepted(campaign_id, phone, sent.id)
                result.sent += 1

    interval = 1 / rate
    for row in rows:
        if stop.is_set():
            break
        task = asyncio.create_task(one(row["phone"], row["name"]))
        tasks.add(task)  # keep a reference until it is done
        task.add_done_callback(tasks.discard)
        await asyncio.sleep(
            interval
        )  # the pacing: at most `rate` sends start per second
    await asyncio.gather(*tasks)

    left = len(db.pending(campaign_id))
    db.set_campaign_status(campaign_id, "ready" if left else "done", result.stopped)
    return result
