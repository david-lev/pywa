"""The operator's tool: import contacts, create a campaign, send it, read the report.

uv run python campaigns.py import contacts.csv
uv run python campaigns.py create --name "Black Friday" --template weekly_deals --param headline="20% off mugs"
uv run python campaigns.py send 1 --dry-run
uv run python campaigns.py send 1
uv run python campaigns.py report 1
"""

import argparse
import asyncio
import csv
import re
import sys

import db
import sender
from config import settings

YES = {"yes", "y", "true", "1", "opt-in", "optin"}


def normalize(phone: str) -> str | None:
    digits = re.sub(r"[\s\-()+.]", "", phone)
    return digits if re.fullmatch(r"\d{8,15}", digits) else None


def import_contacts(path: str) -> dict[str, int]:
    """CSV columns: phone, name, consent. Only rows with consent=yes are imported: marketing needs opt-in."""
    counts = {
        "added": 0,
        "updated": 0,
        "kept-opted-out": 0,
        "no-consent": 0,
        "invalid-phone": 0,
    }
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if (row.get("consent") or "").strip().lower() not in YES:
                counts["no-consent"] += 1
                continue
            phone = normalize(row.get("phone") or "")
            if phone is None:
                counts["invalid-phone"] += 1
                continue
            counts[
                db.upsert_contact(
                    phone, (row.get("name") or "").strip(), f"import:{path}"
                )
            ] += 1
    return counts


def parse_params(pairs: list[str]) -> dict[str, str]:
    out = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not key:
            raise SystemExit(f"--param must look like key=value, got {pair!r}")
        out[key] = value
    return out


def print_report(campaign_id: int) -> None:
    campaign = db.campaign(campaign_id)
    if campaign is None:
        raise SystemExit(f"no campaign {campaign_id}")
    report = db.report(campaign_id)
    by = report["by_status"]
    total = sum(by.values())
    reached = by.get("delivered", 0) + by.get("read", 0)
    print(
        f"Campaign #{campaign['id']} {campaign['name']!r} — {campaign['status']}"
        + (f" ({campaign['note']})" if campaign["note"] else "")
    )
    for status in (
        "pending",
        "sending",
        "accepted",
        "sent",
        "delivered",
        "read",
        "failed",
        "skipped",
    ):
        if by.get(status):
            print(f"  {status:<10} {by[status]}")
    if total:
        print(
            f"  delivered or read: {reached}/{total} ({reached / total:.0%}); read: {by.get('read', 0) / total:.0%}"
        )
    for error, n in report["errors"].items():
        print(f"  failed x{n}: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("import", help="import contacts from a CSV (phone,name,consent)")
    p.add_argument("csv")
    p = sub.add_parser(
        "create", help="create a campaign for everyone who is opted in right now"
    )
    p.add_argument("--name", required=True)
    p.add_argument("--template", required=True)
    p.add_argument(
        "--param",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="template parameter (repeatable); {{name}} is filled per contact",
    )
    p = sub.add_parser("send", help="send (or resume) a campaign")
    p.add_argument("campaign", type=int)
    p.add_argument(
        "--rate", type=float, default=settings.default_rate, help="messages per second"
    )
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("report", help="delivery report")
    p.add_argument("campaign", type=int)
    sub.add_parser("list", help="list campaigns")
    args = parser.parse_args()

    if args.cmd == "import":
        print(import_contacts(args.csv))
    elif args.cmd == "create":
        campaign_id, size = db.create_campaign(
            args.name, args.template, parse_params(args.param)
        )
        print(
            f"Campaign #{campaign_id} created for {size} opted-in contacts. Next: send {campaign_id} --dry-run"
        )
    elif args.cmd == "send":
        from client import wa  # the same configured client the webhook server uses

        result = asyncio.run(
            sender.run(wa, args.campaign, rate=args.rate, dry_run=args.dry_run)
        )
        print(("Would send" if args.dry_run else "Sent"), result)
        if not args.dry_run:
            print_report(args.campaign)
        if result.stopped:
            sys.exit(2)
    elif args.cmd == "report":
        print_report(args.campaign)
    else:
        for c in db.campaigns():
            print(
                f"#{c['id']} {c['name']!r} template={c['template']} status={c['status']}"
            )


if __name__ == "__main__":
    main()
