"""Compare locally approved rows with a minimal Postiz queue export. No network or writes."""
from collections import Counter
from datetime import datetime, timezone
import json
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
from check import (LIMIT, array, exact, inspect_text, invalid, opaque, public_url,
                   require, unique, RULES)


def instant(s):
    # Refuse timestamps with no explicit offset and RFC 3339's unknown local offset.
    require(type(s) is str and not s.endswith("-00:00"))
    require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9](\.[0-9]{1,6})?)?(Z|[-+](?:[01][0-9]|2[0-3]):[0-5][0-9])", s))
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def answer(reasons):
    if not reasons:
        return "match"
    if any(k in HARD for k in reasons):
        return "hold"
    return "review"


HARD = {"different_provider", "different_account", "different_time", "expected_url_absent",
        "changed_link_or_wrapper", "different_text", "paragraphs_collapsed", "escaped_underscore",
        "dependent_row_needs_review", "mistimed_or_overdue"}


def safe_text(t):
    return (type(t) is str and bool(t.strip()) and not any(
        unicodedata.category(c) in ("Cf", "Cs") or unicodedata.category(c) == "Cc" and c not in "\t\n\r" for c in t))


def compare_content(approved, saved):
    original = approved["text"]
    target = approved.get("url")
    if not safe_text(original):
        return ["unsupported_approved_text"]
    if not isinstance(saved, str):
        return ["missing_saved_text"]
    findings = []
    if target is not None:
        if inspect_text(original, target)[0] != "stored_text_match":
            findings.append("check_original_link_or_format")
        status, why = inspect_text(saved, target)
        if status == "hold":
            findings.append({"escaped_underscore_observed": "escaped_underscore",
                             "different_url_or_wrapper_review_destination": "changed_link_or_wrapper",
                             "expected_url_absent_from_supplied_text": "expected_url_absent"}[why])
        elif status == "verify":
            findings.append("check_saved_link_or_format")
    if not saved.strip():
        findings.append("different_text")
        return findings
    if (not safe_text(saved) or any(c in s for c in "<>" for s in (original, saved))
        or any(re.search(r"(?m)^\s*(?:~~~|\x60\x60\x60)|\]\s*\(", t) for t in (original, saved))):
        findings.append("review_rich_or_invisible_text")
        return findings
    if original == saved:
        return findings
    before = original.replace("\r\n", "\n")
    after = saved.replace("\r\n", "\n")
    if before == after:
        findings.append("line_ending_difference")
    elif before.replace("&nbsp;", "\u00a0") == after.replace("&nbsp;", "\u00a0"):
        findings.append("nbsp_encoding_difference")
    elif re.search(r"\n[ \t]*\n", before) and len(re.findall(r"\n[ \t]*\n", before)) > len(re.findall(r"\n[ \t]*\n", after)):
        findings.append("paragraphs_collapsed")
    else:
        findings.append("different_text")
    return findings


def inspect(approved, queue, as_of, *, seconds_only=False):
    findings = []
    if not queue:
        return ["missing_saved_id"]
    if len(queue) != 1:
        return ["duplicate_saved_id"]
    post = queue[0]
    if post["integration"]["providerIdentifier"] != approved["provider"]:
        findings.append("different_provider")
    if post["integration"]["id"] != approved["account"]:
        findings.append("different_account")
    if post["state"] != "QUEUE":
        findings.append("state_is_not_queue")
    try:
        saved_time = instant(post["publishDate"])
    except (ValueError, OverflowError):
        findings.append("unconfirmed_time")
    else:
        expected = instant(approved["at"])
        if seconds_only:
            expected = expected.replace(microsecond=0)
        if saved_time != expected:
            findings.append("different_time")
        if saved_time <= as_of:
            findings.append("mistimed_or_overdue")
    findings.extend(compare_content(approved, post["content"]))
    return findings


def one_snapshot(payload, provider_flags=None, post_ids=None, earlier=None):
    exact(payload, "as_of approved response")
    exact(payload["response"], "posts")
    as_of = instant(payload["as_of"])
    current = {}
    for post in array(payload["response"]["posts"], low=0, high=15000):
        exact(post, "id content publishDate state integration")
        exact(post["integration"], "id providerIdentifier")
        opaque(post["integration"]["id"])
        opaque(post["integration"]["providerIdentifier"])
        current.setdefault(opaque(post["id"]), []).append(post)
    ids = set()
    groups = {}
    reasons = {}
    claimed = set()
    previous_public = set()
    previous_overlap = set()
    if earlier:
        before = earlier["exceptions"]
        previous_public.update(before.get("publication_reference", ()))
        previous_public.update(before.get("published_state", ()))
        previous_overlap.update(before.get("possible_publication_under_other_id", ()))
    for row in array(payload["approved"]):
        exact(row, "id account provider at text", "url group")
        key = opaque(row["id"])
        require(key not in ids)
        ids.add(key)
        opaque(row["provider"])
        opaque(row["account"])
        instant(row["at"])
        require(type(row["text"]) is str and row["text"].strip())
        if "url" in row:
            public_url(row["url"])
        if "group" in row:
            groups[key] = opaque(row["group"])
        # Approval and Postiz IDs can overlap. Never infer a missing receipt
        # from a same-named saved row, a timestamp or matching text.
        saved_id = key if post_ids is None else post_ids.get(key)
        # Flags come from the local adapter. JSON input cannot select a coarser precision.
        extra = set((provider_flags or {}).get(key, ()))
        if saved_id is None:
            reasons[key] = ["missing_scheduling_receipt"]
        else:
            require(saved_id not in claimed)
            claimed.add(saved_id)
            reasons[key] = inspect(row, current.get(saved_id), as_of,
                                   seconds_only="time_precision_unverified" in extra)
        # Both the map and any extra evidence are private adapter arguments,
        # never fields read from untrusted JSON. All reasons use approval IDs.
        if saved_id is not None and any(post["state"] == "PUBLISHED" for post in current.get(saved_id, ())):
            extra.add("published_state")
        if key in previous_public and not extra & {"published_state", "publication_reference"}:
            extra.add("prior_publication_evidence")
        if key in previous_overlap:
            extra.add("possible_publication_under_other_id")
        reasons[key].extend(sorted(extra))
    if post_ids is not None:
        require(set(post_ids) <= ids)
    pending = {g for key, g in groups.items() if reasons[key]}
    for key, g in groups.items():
        if g in pending and not reasons[key]:
            reasons[key].append("dependent_row_needs_review")
    summary = Counter(answer(v) for v in reasons.values())
    grouped = {}
    for rid, why in reasons.items():
        for item in why:
            grouped.setdefault(item, []).append(rid)
    unclaimed = sum(len(group) for pid, group in current.items() if pid not in claimed)
    result = {"scope": "Supplied, sanitized Postiz queue rows only. One row per approved post ID. No account checked.",
            "checked": len(reasons), "counts": {k: summary[k] for k in ("match", "review", "hold")},
            "exceptions": grouped, "saved_rows_outside_approval_list": unclaimed,
            "limits": "A match covers supplied IDs, provider, time, QUEUE state, intended plain text and any explicit URL token. "
                     "It cannot prove approval, media, live delivery, platform rendering, working destinations or clicks.",
            "next": "Resolve holds and ambiguity against current source records. Confirm any unassigned rows separately. "
                   "Never modify, cancel or replay a queued job based on this result.",
            "sources": {k: RULES["sources"][k]["url"] for k in ("preach", "pbluebefore", "pwrong", "phidden")}}
    if "possible_publication_under_other_id" in grouped:
        result["possible_publication"] = (
            "An unassigned row in a supplied list indicates publication and matches the approved "
            "account, platform, instant and text. Confirm the original record independently. "
            "A duplicate is unproven. Do not resend, cancel or assign the other ID.")
    if post_ids is not None:
        result["id_basis"] = "approval_id"
        result["mapped_approvals"] = len(claimed)
        result["scope"] = ("One result per approval ID using the supplied scheduling receipts. "
                           "Verify the source of the mapping independently.")
    result["decision"] = ("review_scope" if unclaimed and summary["match"] == len(reasons) else
                        "hold_listed" if summary["hold"] else "check_evidence" if summary["review"] else "matched_supplied_fields")
    decisions = {rid: answer(why) for rid, why in reasons.items()}
    # Reason groups overlap. Use these disjoint groups to route individual jobs.
    result["ids_by_decision"] = {
        decision: [rid for rid, status in decisions.items() if status == decision]
        for decision in ("hold", "review", "match")
    }
    return result, decisions


def evaluate(payload, counts_only=False, *, provider_flags=None, previous_flags=None, post_ids=None):
    exact(payload, "as_of approved response", "previous")
    current = {k: v for k, v in payload.items() if k != "previous"}
    old_result = None
    if "previous" in payload:
        previous = payload["previous"]
        exact(previous, "as_of response")
        require(instant(previous["as_of"]) < instant(current["as_of"]))
        old_result, old = one_snapshot(dict(previous, approved=current["approved"]), previous_flags, post_ids)
    result, new = one_snapshot(current, provider_flags, post_ids, old_result)
    if old_result is not None:
        changes = {"no_longer_flagged": [], "newly_flagged": [], "still_flagged": [], "matched_both": []}
        for rid in old:
            if old[rid] == "match":
                key = "matched_both" if new[rid] == "match" else "newly_flagged"
            else:
                key = "no_longer_flagged" if new[rid] == "match" else "still_flagged"
            changes[key].append(rid)
        result["recheck"] = {"basis": "Same approved IDs in two supplied snapshots. A change of evidence cannot identify what caused it.",
                           "previous_counts": old_result["counts"],
                           "changes": {k: len(v) if counts_only else v for k, v in changes.items()}}
    if counts_only:
        del result["ids_by_decision"]
        result["exceptions"] = {k: len(v) for k, v in result["exceptions"].items()}
        result["detail"] = "Counts only. No post IDs or text. A row can have several reasons."
        if result["decision"] == "hold_listed":
            result["decision"] = "holds_present"
    return result


def main():
    try:
        require(sys.argv[1:] in ([], ["--counts-only"]))
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(len(raw) <= LIMIT)
        data = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
        out = evaluate(data, counts_only=bool(sys.argv[1:]))
    except (ValueError, TypeError, OverflowError, RecursionError):
        print(json.dumps({"decision": "invalid", "message": "Supply a redacted approval and the matching saved fields per references/guide.md."}))
        return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
