"""Compare an approved CSV with a redacted Postiz list supplied on stdin."""

import csv
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "check-campaign-links" / "scripts"))
from campaign_cli import Options, compare
from check import LIMIT, array, exact, invalid, opaque, require, unique


REQUIRED = {"id", "account", "provider", "at", "text"}
OPTIONAL = {"url", "group"}


def approvals(raw):
    # Preserve embedded line breaks and significant whitespace, including in URLs.
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(reader, [])
    require(len(header) == len(set(header)))
    require(REQUIRED <= set(header) <= REQUIRED | OPTIONAL)
    result = []
    for values in reader:
        require(len(values) == len(header))
        row = {name: cell for name, cell in zip(header, values) if cell or name in REQUIRED}
        # The normal queue check validates every other field and rejects duplicate IDs.
        opaque(row["id"])
        result.append(row)
        require(len(result) <= 5000)
    return array(result)


def saved_rows(raw):
    response = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    exact(response, "posts")
    rows = []
    for item in array(response["posts"], low=0, high=15000):
        exact(item, "id integration content publishDate state", "settings error note releaseURL")
        # A provider note or existing publication needs a different review. Do not drop it silently.
        require(all(item.get(k) in (None, "") for k in ("error", "note", "releaseURL")))
        channel = item["integration"]
        exact(channel, "id providerIdentifier", "name picture")
        rows.append({
            "id": item["id"],
            "integration": {"id": channel["id"], "providerIdentifier": channel["providerIdentifier"]},
            "state": item["state"],
            "publishDate": item["publishDate"],
            "content": item["content"],
        })
    return {"posts": rows}


def arguments(argv):
    parser = Options(
        prog="audit_calendar.py", allow_abbrev=False,
        description="Compare a UTF-8 calendar CSV to saved Postiz JSON on standard input.",
    )
    parser.add_argument("calendar", type=Path, help="CSV with verified Postiz IDs")
    parser.add_argument("--as-of", required=True, help="Actual snapshot time with UTC offset")
    parser.add_argument("--previous", type=Path, help="Earlier redacted export for the same calendar")
    parser.add_argument("--previous-as-of", help="Actual time of the earlier export with UTC offset")
    parser.add_argument("--counts-only", action="store_true", help="Omit job IDs")
    parser.add_argument("--strict", action="store_true", help="Exit 1 for any discrepancy")
    parser.add_argument("--fresh-within", type=int, metavar="MINUTES", help="Check the current clock")
    args = parser.parse_args(argv)
    require((args.previous is None) == (args.previous_as_of is None))
    if args.fresh_within is not None:
        require(1 <= args.fresh_within <= 10080)
    args.mode = "queue"
    return args


def main():
    try:
        args = arguments(sys.argv[1:])
        require(args.calendar.is_file())
        with args.calendar.open("rb") as file:
            csv_data = file.read(LIMIT + 1)
        require(len(csv_data) < LIMIT)
        queue_data = sys.stdin.buffer.read(LIMIT - len(csv_data) + 1)
        require(len(csv_data) + len(queue_data) <= LIMIT)
        payload = {
            "as_of": args.as_of,
            "approved": approvals(csv_data),
            "response": saved_rows(queue_data),
        }
        if args.previous is not None:
            require(args.previous.is_file())
            available = LIMIT - len(csv_data) - len(queue_data)
            with args.previous.open("rb") as file:
                previous = file.read(available + 1)
            require(len(previous) <= available)
            payload["previous"] = {"as_of": args.previous_as_of, "response": saved_rows(previous)}
        result = compare(args, payload, datetime.now(timezone.utc))
    except (OSError, csv.Error, ValueError, TypeError, OverflowError, RecursionError):
        print(json.dumps({
            "status": "invalid", "retry_authorized": False,
            "next": "Check the CSV header, stable IDs, timestamp and saved fields. "
                    "Check earlier timestamps and review provider errors, notes or release URLs separately.",
        }))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    if result["status"] in ("unusable_time", "time_passed"):
        return 1
    return int(args.strict and result["status"] == "attention")


if __name__ == "__main__":
    raise SystemExit(main())
