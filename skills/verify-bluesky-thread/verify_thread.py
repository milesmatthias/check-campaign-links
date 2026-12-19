"""Check a Bluesky thread from three saved inputs. Standard library only. Never send or fetch."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import urlsplit

MAX_BYTES = 2 * 1024 * 1024
DID = re.compile(r"did:plc:[a-z2-7]{24}")
POST = "app.bsky.feed.post"
AT = re.compile(r"at://(did:plc:[a-z2-7]{24})/app\.bsky\.feed\.post/[2-7a-j][a-z2-7]{12}")
CID = re.compile(r"b[a-z2-7]{20,127}")
FACET = "app.bsky.richtext.facet#"


def require(condition):
    if not condition:
        raise ValueError("Invalid saved evidence")


def exact(data, fields, optional=""):
    required = set(fields.split())
    require(type(data) is dict and required <= set(data) <= required | set(optional.split()))


def instant(raw):
    """Compare UTC instants without rounding AT timestamps to Python microseconds."""
    require(type(raw) is str and not raw.endswith("-00:00"))
    parts = re.fullmatch(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9])"
                         r"(?:\.([0-9]+))?(Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", raw)
    require(parts)
    seconds, digits, zone = parts.groups()
    utc = datetime.fromisoformat(seconds + zone.replace("Z", "+00:00")).astimezone(timezone.utc)
    # Lexicographic comparison is exact for decimal fractions with trailing zeroes removed.
    return utc, (digits or "").rstrip("0")


def valid_text(text):
    if type(text) is not str or not text.strip() or len(text.encode()) > 3000:
        return False
    # A subdivision flag uses invisible tag letters. Accept a complete sequence only.
    visible = re.sub(r"\U0001f3f4[\U000e0030-\U000e0039\U000e0061-\U000e007a]{2,7}\U000e007f", "", text)
    return not any(unicodedata.category(ch) in ("Cc", "Cf", "Cs")
                   and ch not in "\n\t\u200c\u200d" for ch in visible)


def web_destination(url):
    require(type(url) is str and 0 < len(url.encode()) <= 8192)
    require(not any(c.isspace() or c in "\\<>\"" or unicodedata.category(c).startswith("C") for c in url))
    parsed = urlsplit(url)
    require(parsed.scheme in ("http", "https") and parsed.hostname and parsed.username is None)
    require(parsed.port != 0 and not re.search(r"%(?![a-fA-F0-9]{2})", url))
    return url


def destinations(record):
    """Compare the actual destinations in UTF-8 span order, independent of facet order."""
    text = record["text"].encode()
    annotations = record.get("facets", [])
    require(type(annotations) is list and len(annotations) <= 300)
    segments = []
    for marker in annotations:
        index = marker["index"]
        start, end = index["byteStart"], index["byteEnd"]
        require(type(start) is int and type(end) is int and 0 <= start < end <= len(text))
        label = text[start:end].decode()
        require(any(unicodedata.category(c)[0] in "LNPS" for c in label))
        features = marker["features"]
        require(type(features) is list and 1 <= len(features) <= 3)
        seen = set()
        target = None
        for feature in features:
            kind = feature["$type"]
            require(kind in (FACET + "link", FACET + "mention", FACET + "tag") and kind not in seen)
            seen.add(kind)
            if kind == FACET + "link":
                target = web_destination(feature["uri"])
        segments.append((start, end, target))
    segments.sort(key=lambda row: row[0])
    require(all(prev[1] <= nxt[0] for prev, nxt in zip(segments, segments[1:])))
    return [url for _, _, url in segments if url is not None]


def approval(plan):
    exact(plan, "account from until parts")
    require(type(plan["account"]) is str and DID.fullmatch(plan["account"]))
    start, end = instant(plan["from"]), instant(plan["until"])
    require(start <= end and type(plan["parts"]) is list and 2 <= len(plan["parts"]) <= 25)
    for part in plan["parts"]:
        exact(part, "text links")
        require(valid_text(part["text"]))
        require(type(part["links"]) is list and len(part["links"]) <= 50)
        for link in part["links"]:
            web_destination(link)
    return start, end


def sender_problem(row):
    # Empty objects can carry an unresolved provider error. Do not test their truthiness.
    return (row.get("error") is not None or row.get("success", True) is not True
            or row.get("status", "completed") not in ("completed", "success")
            or row.get("validationStatus", "valid") != "valid")


def parse_receipt(row, index, flag, parts):
    """The sender log is in planned order. A missing slot stays missing."""
    if row is None:
        return None, None
    require(type(row) is dict)
    require(sum(key in row for key in ("result", "uri", "postId")) == 1)
    if sender_problem(row):
        flag("check_sender_status", index)
    if "result" in row:
        require("cid" not in row)
        require(row.get("action") in ("post", "reply"))
        if row["action"] != ("post" if index == 1 else "reply"):
            flag("unexpected_action", index)
        if "richText" in row:
            recorded = row["richText"]
            if not valid_text(recorded):
                flag("unusable_logged_text", index)
            else:
                if re.fullmatch(r"[-*_—–]+", recorded.strip()):
                    flag("possible_logged_separator", index)
                if index <= len(parts) and recorded != parts[index - 1]["text"]:
                    flag("different_logged_text", index)
        result = row["result"]
        if result is None:
            return None, None
        require(type(result) is dict and "uri" in result)
        uri, cid = result["uri"], result.get("cid")
        if sender_problem(result):
            flag("check_sender_status", index)
    elif "postId" in row:
        # Only Bluesky provider records have AT URIs. A scheduler job ID is insufficient.
        uri, cid = row["postId"], row.get("cid")
    else:
        exact(row, "uri", "cid commit validationStatus status error success")
        uri, cid = row["uri"], row.get("cid")
    require(uri is None or (type(uri) is str and AT.fullmatch(uri)))
    if cid is not None:
        require(uri and type(cid) is str and CID.fullmatch(cid))
    return uri, cid


def evaluate(data, counts_only=False, fresh_within=None, now=None):
    exact(data, "plan receipts response observed_at")
    plan = data["plan"]
    start, end = approval(plan)
    observed = instant(data["observed_at"])
    now = now or datetime.now(timezone.utc)
    require(type(counts_only) is bool)
    if fresh_within is not None:
        require(type(fresh_within) is int and 1 <= fresh_within <= 10080)
    if observed > instant(now.isoformat()) or (fresh_within is not None and
            observed < instant((now - timedelta(minutes=fresh_within)).isoformat())):
        return {"status": "unusable_time", "retry_authorized": False,
                "next": "Get a fresh observation and verify its timestamp and the local clock."}

    log = data["receipts"]
    require(type(log) is list and len(log) <= 25)
    exact(data["response"], "posts")
    posts = data["response"]["posts"]
    require(type(posts) is list and len(posts) <= 25)
    issues = defaultdict(set)

    def flag(why, index):
        issues[why].add(index)

    slots = [parse_receipt(item, i, flag, plan["parts"]) for i, item in enumerate(log, 1)]
    size = len(plan["parts"])
    total = max(size, len(log))
    slots += [(None, None)] * (total - len(slots))
    uses = Counter(uri for uri, _ in slots if uri)
    live = defaultdict(list)
    conflicts = []
    known_positions = {uri: i for i, (uri, _) in enumerate(slots, 1) if uri and uses[uri] == 1}
    planned_links = sum(len(part["links"]) for part in plan["parts"])
    matching_link_parts = []
    for post in posts:
        require(type(post) is dict and type(post.get("uri")) is str and post["uri"] in uses)
        live[post["uri"]].append(post)

    def reference(name, index, expected, reply):
        uri, issued_cid = slots[expected - 1]
        candidates = live.get(uri, [])
        if not uri or uses[uri] != 1 or len(candidates) != 1:
            flag(name + "_unconfirmed", index)
        ref = reply.get(name)
        if type(ref) is not dict or type(ref.get("uri")) is not str or not AT.fullmatch(ref["uri"]):
            flag(name + "_reference_invalid", index)
            return
        if uri and ref["uri"] != uri:
            flag("different_" + name, index)
            conflicts.append({"position": index, "relation": name, "expected_position": expected,
                              "actual_position": known_positions.get(ref["uri"])})
            return
        version = ref.get("cid")
        if type(version) is not str or not CID.fullmatch(version):
            flag(name + "_reference_invalid", index)
            return
        if issued_cid and version != issued_cid:
            flag(name + "_version_changed", index)
        if len(candidates) == 1 and candidates[0].get("cid") != version:
            flag(name + "_version_changed", index)

    previous_time = None
    for index, (uri, cid) in enumerate(slots, 1):
        if index > size:
            flag("slot_past_plan", index)
        if not uri:
            flag("missing_receipt", index)
            continue
        if AT.fullmatch(uri)[1] != plan["account"]:
            flag("other_account", index)
        if uses[uri] > 1:
            flag("receipt_reused", index)
        if len(live[uri]) != 1:
            flag("record_ambiguous" if live[uri] else "record_not_returned", index)
            continue
        post = live[uri][0]
        author = post.get("author")
        if type(author) is not dict or author.get("did") != plan["account"]:
            flag("author_unconfirmed", index)
        if type(post.get("cid")) is not str or not CID.fullmatch(post["cid"]):
            flag("missing_record_version", index)
        elif cid and post["cid"] != cid:
            flag("record_version_changed", index)
        if "indexedAt" in post:
            try:
                if instant(post["indexedAt"]) > observed:
                    flag("check_index_time", index)
            except (ValueError, OverflowError):
                flag("check_index_time", index)
        record = post.get("record")
        if type(record) is not dict or record.get("$type") != POST or not valid_text(record.get("text")):
            flag("unusable_record", index)
            continue
        try:
            created = instant(record.get("createdAt"))
            if previous_time and created < previous_time:
                flag("check_creation_order", index)
            previous_time = created
            if not start <= created <= end or created > observed:
                flag("check_creation_time", index)
        except (ValueError, OverflowError):
            flag("check_creation_time", index)
        if re.fullmatch(r"[-*_—–]+", record["text"].strip()):
            flag("possible_separator", index)
        if "entities" in record and record["entities"] != []:
            flag("review_legacy_entities", index)
        if index <= size:
            part = plan["parts"][index - 1]
            if part["text"] != record["text"]:
                flag("different_text", index)
            try:
                if destinations(record) != part["links"]:
                    flag("different_links", index)
                elif part["links"]:
                    matching_link_parts.append(index)
            except (ValueError, KeyError, TypeError, OverflowError):
                flag("unusable_facets", index)
        if index == 1:
            if "reply" in record:
                flag("opening_is_reply", index)
        elif type(record.get("reply")) is not dict:
            flag("no_reply_reference", index)
        else:
            reference("root", index, 1, record["reply"])
            reference("parent", index, index - 1, record["reply"])

    changed = len(log) != size
    problems = set().union(*issues.values())
    return {
        "check": "bluesky_thread", "status": "attention" if changed or issues else "checked",
        "retry_authorized": False, "approved_parts": size, "receipt_slots": len(log),
        "receipt_count_changed": changed, "receipts_with_cid": sum(bool(cid) for _, cid in slots),
        "records_returned": len(posts), "positions_to_review": len(problems),
        "snapshot_before_window_end": observed < end, "planned_links": planned_links,
        "parts_with_matching_link_targets": len(matching_link_parts),
        **({} if counts_only or not conflicts else {"reference_conflicts": conflicts}),
        "time_basis": "clock_checked" if fresh_within is not None else "historical",
        "observed_at": data["observed_at"],
        "by_reason": {why: len(ids) if counts_only else sorted(ids) for why, ids in sorted(issues.items())},
        "limits": ("One-based sender positions. A count change can shift every later slot. "
                   "Only supplied IDs, text, link targets, replies, account and creation window are checked. "
                   "Without receipt CIDs the original versions remain unverified. "
                   "Missing records leave delivery unknown. Unlisted posts, embeds, media, clicks and reach are outside this check."),
    }


def unique(items):
    data = {}
    for key, value in items:
        require(key not in data)
        data[key] = value
    return data


def reject(_):
    raise ValueError("Invalid JSON")


def decode(raw):
    require(len(raw) <= MAX_BYTES)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("Invalid arguments")


def main(argv=None):
    parser = Parser(allow_abbrev=False, description="Review a saved Bluesky thread offline. Read JSON on stdin.")
    parser.add_argument("--plan", type=Path, help="Independent approval JSON, with --receipts and --observed-at")
    parser.add_argument("--receipts", type=Path, help="JSON array in send order, null where unknown")
    parser.add_argument("--observed-at", help="Time the getPosts snapshot was captured, including its UTC offset")
    parser.add_argument("--fresh-within", type=int, help="For a current check, maximum age in minutes, 1 to 10080")
    parser.add_argument("--counts-only", action="store_true", help="Omit position numbers")
    parser.add_argument("--strict", action="store_true", help="Return exit 1 if any position needs attention")
    try:
        args = parser.parse_args(argv)
        fields = (args.plan, args.receipts, args.observed_at)
        if all(x is None for x in fields):
            values = decode(sys.stdin.buffer.read(MAX_BYTES + 1))
        else:
            require(all(fields))
            values = {"observed_at": args.observed_at}
            remaining = MAX_BYTES
            for k, filename in (("plan", args.plan), ("receipts", args.receipts)):
                require(filename.is_file())
                with filename.open("rb") as handle:
                    raw = handle.read(remaining + 1)
                remaining -= len(raw)
                require(remaining >= 0)
                values[k] = decode(raw)
            raw = sys.stdin.buffer.read(remaining + 1)
            require(len(raw) <= remaining)
            values["response"] = decode(raw)
        result = evaluate(values, args.counts_only, args.fresh_within)
    except (ValueError, KeyError, OSError, TypeError, OverflowError, RecursionError):
        print(json.dumps({"status": "invalid", "retry_authorized": False,
                          "next": "Check the approval, ordered AT URI receipts, getPosts response and capture time."}))
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return int(result["status"] == "unusable_time" or (args.strict and result["status"] == "attention"))


if __name__ == "__main__":
    sys.exit(main())
