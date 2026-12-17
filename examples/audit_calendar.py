"""Compare an approved CSV with a redacted Postiz list supplied on stdin."""

import csv
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "check-campaign-links" / "scripts"))
import campaign_cli as cli
import check


REQUIRED = {"id", "account", "provider", "at", "text"}
OPTIONAL = {"url", "group"}


def approvals(raw):
    # Preserve embedded line breaks and significant whitespace, including in URLs.
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, [])
    check.require(len(header) == len(set(header)))
    check.require(REQUIRED <= set(header) <= REQUIRED | OPTIONAL)
    result = []
    for values in reader:
        check.require(len(values) == len(header))
        row = {name: cell for name, cell in zip(header, values) if cell or name in REQUIRED}
        # The normal queue check validates every other field and rejects duplicate IDs.
        check.opaque(row["id"])
        result.append(row)
        check.require(len(result) <= 5000)
    return check.array(result)


def saved_rows(raw):
    response = json.loads(raw, object_pairs_hook=check.unique, parse_constant=check.invalid)
    check.exact(response, "posts")
    rows = []
    for item in check.array(response["posts"], low=0, high=15000):
        check.exact(item, "id integration content publishDate state", "settings error note releaseURL")
        # A provider note or existing publication needs a different review. Do not drop it silently.
        check.require(all(item.get(k) in (None, "") for k in ("error", "note", "releaseURL")))
        channel = item["integration"]
        check.exact(channel, "id providerIdentifier", "name picture")
        rows.append({
            "id": item["id"],
            "integration": {"id": channel["id"], "providerIdentifier": channel["providerIdentifier"]},
            "state": item["state"],
            "publishDate": item["publishDate"],
            "content": item["content"],
        })
    return {"posts": rows}


def arguments(argv):
    parser = cli.Options(
        prog="audit_calendar.py", allow_abbrev=False,
        description="Compare a UTF-8 calendar CSV to saved Postiz JSON on standard input.",
    )
    parser.add_argument("calendar", type=Path, help="CSV with verified Postiz IDs")
    parser.add_argument("--as-of", required=True, help="Actual snapshot time with UTC offset")
    parser.add_argument("--counts-only", action="store_true", help="Omit job IDs")
    parser.add_argument("--strict", action="store_true", help="Exit 1 for any discrepancy")
    parser.add_argument("--fresh-within", type=int, metavar="MINUTES", help="Check the current clock")
    args = parser.parse_args(argv)
    if args.fresh_within is not None:
        check.require(1 <= args.fresh_within <= 10080)
    args.mode = "queue"
    return args


def main():
    try:
        args = arguments(sys.argv[1:])
        check.require(args.calendar.is_file())
        with args.calendar.open("rb") as file:
            csv_data = file.read(check.LIMIT + 1)
        check.require(len(csv_data) < check.LIMIT)
        queue_data = sys.stdin.buffer.read(check.LIMIT - len(csv_data) + 1)
        check.require(len(csv_data) + len(queue_data) <= check.LIMIT)
        payload = {
            "as_of": args.as_of,
            "approved": approvals(csv_data),
            "response": saved_rows(queue_data),
        }
        result = cli.compare(args, payload, datetime.now(timezone.utc))
    except (OSError, csv.Error, ValueError, TypeError, OverflowError, RecursionError):
        print(json.dumps({
            "status": "invalid", "retry_authorized": False,
            "next": "Check the CSV header, stable IDs, timestamp and saved fields. "
                    "Review any provider error, note or release URL separately. See docs/calendar.md.",
        }))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    if result["status"] in ("unusable_time", "time_passed"):
        return 1
    return int(args.strict and result["status"] == "attention")


if __name__ == "__main__":
    raise SystemExit(main())
