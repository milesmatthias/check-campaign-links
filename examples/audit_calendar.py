"""Compare an approved CSV with a redacted Postiz list supplied on stdin."""

import csv
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "check-campaign-links" / "scripts"))
sys.path.insert(1, str(Path(__file__).resolve().parent))
from campaign_cli import Options, compare
from queue_scan import normalize_list, queue_scan, tool_scope
from audit_queue import instant
from check import LIMIT, array, invalid, opaque, require, unique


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


def receipt_map(raw):
    """Only allow a one-to-one join captured when the posts were scheduled."""
    reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    require(next(reader, None) == ["approval_id", "post_id"])
    table, claimed = {}, set()
    for row in reader:
        require(len(row) == 2)
        approval, post = map(opaque, row)
        require(approval not in table and post not in claimed and len(table) < 5000)
        table[approval] = post
        claimed.add(post)
    return table


def read_bounded(path, remaining):
    require(path.is_file() and remaining > 0)
    with path.open("rb") as file:
        data = file.read(remaining + 1)
    require(len(data) <= remaining)
    return data


def saved_rows(raw, *, postiz_list=False, postiz_tool=False, scan=False, postiz_version=None):
    # Postiz CLI prints a label to stdout before the JSON. Accept only that exact line.
    if postiz_list and not postiz_tool:
        text = raw.decode("utf-8-sig")
        if text.startswith(("📋 Posts:\n", "📋 Posts:\r\n")):
            text = text.split("\n", 1)[1]
        raw = text
    response = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
    return normalize_list(response, postiz_list=postiz_list, postiz_tool=postiz_tool,
                          scan=scan, postiz_version=postiz_version)


def approval_flags(approved, published, flags, post_ids, *, seconds_only=False):
    """Translate findings into approval IDs without ever inferring an absent receipt."""
    by_approval = {}
    known = set(post_ids.values()) if post_ids is not None else {row["id"] for row in approved}
    signals = set()
    for post in published:
        channel = post["integration"]
        if post["id"] in known or not isinstance(post["content"], str):
            continue
        try:
            at = instant(post["publishDate"])
        except (ValueError, OverflowError):
            continue
        signals.add((opaque(channel["id"]), opaque(channel["providerIdentifier"]), at, post["content"]))
    for row in approved:
        intended = instant(row["at"])
        identity = (row["account"], row["provider"],
                    intended.replace(microsecond=0) if seconds_only else intended, row["text"])
        key = row["id"] if post_ids is None else post_ids.get(row["id"])
        if key in flags:
            by_approval[row["id"]] = set(flags[key])
        if seconds_only and intended.microsecond:
            by_approval.setdefault(row["id"], set()).add("time_precision_unverified")
        if identity in signals:
            by_approval.setdefault(row["id"], set()).add("possible_publication_under_other_id")
    return by_approval


def arguments(argv):
    parser = Options(
        prog="audit_calendar.py", allow_abbrev=False,
        description="Read saved Postiz JSON on stdin. Scan it alone or check a UTF-8 calendar CSV.",
    )
    parser.add_argument("calendar", type=Path, nargs="?", help="Approved CSV. Use --id-map for approval IDs")
    parser.add_argument("--id-map", type=Path, help="Receipt CSV with approval_id,post_id pairs")
    parser.add_argument("--scan", action="store_true", help="Check one saved list for conflicts without a calendar")
    parser.add_argument("--within-minutes", type=int, help="Also flag smaller gaps on the same account in --scan")
    parser.add_argument("--candidate", type=Path, help="In --scan, focus on one proposed post from a JSON file")
    parser.add_argument("--attempt", type=Path, help="In --scan, check a saved Postiz scheduling request after a timeout")
    parser.add_argument("--repeat-days", type=int, help="Compare wording within 1–90 days on each side. With --candidate the default is 7")
    parser.add_argument("--as-of", help="Actual snapshot time with UTC offset. Required with a calendar or freshness")
    parser.add_argument("--previous", type=Path, help="Earlier redacted export for the same calendar")
    parser.add_argument("--previous-as-of", help="Actual time of the earlier export with UTC offset")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--postiz-tool", action="store_true",
                         help="Read a saved postsListTool result with flat account fields and UTC seconds")
    formats.add_argument("--postiz-list", action="store_true",
                        help="Read a saved Postiz list response or CLI output. Top-level posts only.")
    parser.add_argument("--postiz-version", action="append", help="For --scan --postiz-tool, exact stock release such as 2.26.2")
    parser.add_argument("--counts-only", action="store_true", help="Omit job IDs")
    parser.add_argument("--strict", action="store_true", help="Exit 1 for any discrepancy")
    parser.add_argument("--fresh-within", type=int, metavar="MINUTES", help="Check the current clock")
    args = parser.parse_args(argv)
    if args.postiz_version is not None:
        require(len(args.postiz_version) == 1 and args.scan and args.postiz_tool)
        args.postiz_version = args.postiz_version[0]
    require((args.previous is None) == (args.previous_as_of is None))
    if args.attempt is not None:
        require(args.scan and args.candidate is None and args.within_minutes is None and args.repeat_days is None)
    if args.postiz_tool:
        args.postiz_list = True
    if args.scan:
        require(args.calendar is None and args.id_map is None and args.previous is None)
        require(args.within_minutes is None or 1 <= args.within_minutes <= 1440)
        require(args.as_of is None or bool(args.as_of))
        require(args.repeat_days is None or 1 <= args.repeat_days <= 90)
        args.postiz_list = True
    else:
        require(args.calendar is not None and args.as_of and args.within_minutes is None)
        require(args.candidate is None and args.repeat_days is None)
    if args.fresh_within is not None:
        require(args.as_of and 1 <= args.fresh_within <= 10080)
    args.mode = "queue"
    return args


def main():
    try:
        args = arguments(sys.argv[1:])
        available = LIMIT
        post_ids = None
        for field in ("candidate", "attempt"):
            path = getattr(args, field)
            if path is not None:
                raw = read_bounded(path, available)
                available -= len(raw)
                data = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
                require(type(data) is dict)
                setattr(args, field, data)
        if args.id_map is not None:
            pairs = read_bounded(args.id_map, available)
            available -= len(pairs)
            post_ids = receipt_map(pairs)
        if not args.scan:
            csv_data = read_bounded(args.calendar, available)
            available -= len(csv_data)
        queue_data = sys.stdin.buffer.read(available + 1)
        require(len(queue_data) <= available)
        formats = {"postiz_list": args.postiz_list, "postiz_tool": args.postiz_tool}
        current, flags, published = saved_rows(queue_data, scan=args.scan, postiz_version=args.postiz_version, **formats)
        if args.scan:
            return emit_result(args, queue_scan(args, current, flags, datetime.now(timezone.utc)))
        current_flag_ids = set(flags)
        prior_flags = None
        payload = {
            "as_of": args.as_of,
            "approved": approvals(csv_data),
            "response": current,
        }
        flags = approval_flags(payload["approved"], published, flags, post_ids, seconds_only=args.postiz_tool)
        if args.previous is not None:
            previous = read_bounded(args.previous, available - len(queue_data))
            earlier, prior_flags, prior_published = saved_rows(previous, **formats)
            payload["previous"] = {"as_of": args.previous_as_of, "response": earlier}
            prior_flags = approval_flags(payload["approved"], prior_published, prior_flags, post_ids,
                                         seconds_only=args.postiz_tool)
        result = compare(args, payload, datetime.now(timezone.utc),
                         provider_flags=flags, previous_flags=prior_flags, post_ids=post_ids)
        if args.postiz_list:
            result["replies_checked"] = False
            result["coverage"] = ("Postiz lists can omit replies. A matching parent cannot verify a thread. "
                                  "Get separate saved reply evidence. Missing IDs do not establish deletion.")
            approved = set(post_ids.values()) if post_ids is not None else {row["id"] for row in payload["approved"]}
            result["other_ids_with_provider_flags"] = len(current_flag_ids - approved)
    except (OSError, csv.Error, ValueError, TypeError, OverflowError, RecursionError):
        print(json.dumps({
            "status": "invalid", "retry_authorized": False,
            "next": "Check the CSV header, one-to-one ID mapping, timestamp and saved fields. "
                    "Use --postiz-list for a saved Postiz CLI list or full list response. "
                    "Use --postiz-tool for a saved postsListTool result. Use --scan alone or add one "
                    "of --candidate and --attempt with an explicit time offset. Use --attempt only for a "
                    "saved schedule request with distinct integrations. Hold retries and check provider evidence.",
        }))
        return 2
    return emit_result(args, result)


def emit_result(args, result):
    if args.postiz_tool:
        tool_scope(result, args.postiz_version)
    print(json.dumps(result, separators=(",", ":")))
    if result["status"] in ("unusable_time", "time_passed"):
        return 1
    return int(args.strict and result["status"] == "attention")


if __name__ == "__main__":
    raise SystemExit(main())
