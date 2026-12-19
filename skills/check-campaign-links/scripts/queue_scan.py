"""Review a saved Postiz list without needing or inferring an approval."""

from collections import Counter
from datetime import timedelta
import re
from types import SimpleNamespace

from audit_queue import instant, safe_text
from check import array, exact, opaque, require


def tool_posts(response):
    """Accept the saved, structured output of Postiz postsListTool, never a transport transcript."""
    # This tool's source explicitly formats UTC to seconds and drops the suffix.
    # Applying this exception to a general List Posts export would guess its time zone.
    if isinstance(response, dict) and "output" in response:
        exact(response, "output")
        response = response["output"]
    exact(response, "posts")
    rows = []
    for row in array(response["posts"], low=0, high=15000):
        exact(row, "id integrationId platform publishDate state content error note",
              "integrationName integrationPicture group settings")
        stamp = row["publishDate"]
        require(type(stamp) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}", stamp))
        instant(stamp + "Z")
        require(type(row["content"]) is str and row["state"] in ("QUEUE", "DRAFT", "ERROR", "PUBLISHED"))
        require(all(row[k] is None or type(row[k]) is str for k in ("error", "note")))
        if "integrationName" in row:
            require(type(row["integrationName"]) is str)
        if "integrationPicture" in row:
            require(row["integrationPicture"] is None or type(row["integrationPicture"]) is str)
        if "group" in row:
            require(type(row["group"]) is str)
        rows.append({
            "id": opaque(row["id"]), "content": row["content"], "state": row["state"],
            "publishDate": stamp + "Z", "error": row["error"], "note": row["note"],
            "integration": {"id": opaque(row["integrationId"]), "providerIdentifier": opaque(row["platform"])},
        })
    return {"posts": rows}


def normalize_list(response, *, postiz_list=False, postiz_tool=False):
    if postiz_tool:
        response = tool_posts(response)
        postiz_list = True
    exact(response, "posts")
    rows = []
    published = []
    flags = {}
    metadata = "settings error note releaseURL"
    if postiz_list:
        metadata += " releaseId intervalInDays actualDate group creationMethod tags"
    for item in array(response["posts"], low=0, high=15000):
        exact(item, "id integration content publishDate state", metadata)
        key = opaque(item["id"])
        # Preserve conflicting evidence as reasons, without copying private values to output.
        # The original minimal format remains strict. Do not infer approval groups from Postiz.
        for field, reason in (("error", "provider_error"), ("note", "provider_note"),
                              ("releaseURL", "publication_reference"), ("releaseId", "publication_reference"),
                              ("intervalInDays", "recurrence_needs_review"), ("actualDate", "recurrence_needs_review")):
            if item.get(field) not in (None, ""):
                require(postiz_list)
                flags.setdefault(key, set()).add(reason)
        if postiz_list and item["state"] == "ERROR":
            flags.setdefault(key, set()).add("error_state")
        if item["state"] == "PUBLISHED":
            flags.setdefault(key, set()).add("published_state")
        channel = item["integration"]
        exact(channel, "id providerIdentifier", "name picture")
        rows.append({
            "id": item["id"],
            "integration": {"id": channel["id"], "providerIdentifier": channel["providerIdentifier"]},
            "state": item["state"],
            "publishDate": item["publishDate"],
            "content": item["content"],
        })
        if item["state"] == "PUBLISHED" or any(
                item.get(field) not in (None, "") for field in ("releaseId", "releaseURL")):
            published.append(rows[-1])
    return {"posts": rows}, flags, published


def tool_scope(report):
    report["source_format"] = "postsListTool"
    report["scope_note"] = ("Postiz returns UTC seconds without a suffix. Only the supplied window is visible. "
                            "An exact gap at the chosen limit needs finer timestamps. The list can omit replies, recurrence and publication references. "
                            "Check independent evidence before changing a schedule.")
    return report


def scan_tool(data, counts_only, fresh_within, now):
    """The MCP tool and the packaged CLI accept the same redacted agent result."""
    exact(data, "output", "as_of within_minutes")
    exact(data["output"], "posts")
    if "as_of" in data:
        instant(data["as_of"])
    if "within_minutes" in data:
        n = data["within_minutes"]
        require(type(n) is int and 1 <= n <= 1440)
    require(fresh_within is None or "as_of" in data)
    opts = SimpleNamespace(as_of=data.get("as_of"), within_minutes=data.get("within_minutes"), postiz_tool=True,
                           counts_only=counts_only, fresh_within=fresh_within)
    rows, flags, _ = normalize_list(data["output"], postiz_tool=True)
    return tool_scope(queue_scan(opts, rows, flags, now))


def comparable_copy(text):
    # A joiner in an emoji sequence is part of the copy. Preserve it for exact
    # comparison while retaining the stricter approval check for invisible text.
    return type(text) is str and safe_text(text.replace("\u200d", ""))


def queue_scan(args, response, flags, now):
    """Group independent IDs by exact, local-only comparisons. Keep text out of results."""
    observed = instant(args.as_of) if args.as_of else None
    truncated = getattr(args, "postiz_tool", False)
    base = {"check": "postiz_scan", "retry_authorized": False, "approvals_checked": False,
            "replies_checked": False, "delivery_verified": False}
    if args.fresh_within is not None:
        if not now - timedelta(minutes=args.fresh_within) <= observed <= now:
            return {**base, "status": "unusable_time", "next": "Check the snapshot time and obtain a fresh list."}
    rows = response["posts"]
    counts = Counter(row["id"] for row in rows)
    states = dict.fromkeys(("QUEUE", "PUBLISHED", "DRAFT", "ERROR", "OTHER"), 0)
    scheduled = {}
    by_time, by_copy, published, by_channel = {}, {}, {}, {}
    review, excluded, conflicts = {}, {}, {}
    for row in rows:
        key = row["id"]
        channel = row["integration"]
        account = opaque(channel["id"]), opaque(channel["providerIdentifier"])
        state = opaque(row["state"])
        states[state if state in states else "OTHER"] += 1
        prior = flags.get(key, set())
        # Do not hide provider warnings on non-queued, recurring or ambiguous IDs.
        for reason in ("provider_note", "provider_error"):
            if reason in prior:
                review.setdefault(reason, set()).add(key)
        if counts[key] > 1 or "recurrence_needs_review" in prior:
            reason = "recurring_post" if "recurrence_needs_review" in prior else "ambiguous_saved_id"
            excluded.setdefault(reason, set()).add(key)
            continue
        text = row["content"]
        # A returned release ID or URL can contradict a queued state.
        if "publication_reference" in prior or state == "PUBLISHED":
            if comparable_copy(text):
                published.setdefault((account, text), []).append(key)
        if state != "QUEUE":
            if state == "ERROR":
                review.setdefault("error_state", set()).add(key)
            if state != "PUBLISHED" and state != "DRAFT":
                review.setdefault("check_delivery_state", set()).add(key)
            if state != "PUBLISHED" and "publication_reference" in prior:
                review.setdefault("publication_reference", set()).add(key)
            if "provider_error" in prior or "provider_note" in prior:
                review.setdefault("provider_notice", set()).add(key)
            continue
        scheduled[key] = account
        for reason in prior:
            review.setdefault(reason, set()).add(key)
        if comparable_copy(text):
            by_copy.setdefault((account, text), []).append(key)
        else:
            review.setdefault("blank_or_unsupported_copy", set()).add(key)
            reason = "blank_copy" if type(text) is str and not text.strip() else "unsupported_copy"
            review.setdefault(reason, set()).add(key)
        try:
            at = instant(row["publishDate"])
        except (ValueError, OverflowError):
            review.setdefault("unconfirmed_time", set()).add(key)
            continue
        by_time.setdefault((account, at), []).append(key)
        if args.within_minutes:
            by_channel.setdefault(account, []).append((at, key))
        if observed and at <= (now if args.fresh_within is not None else observed):
            review.setdefault("mistimed_or_overdue", set()).add(key)

    def group(reason, keys):
        if len(keys) > 1:
            conflicts.setdefault(reason, []).append(sorted(keys))
            review.setdefault(reason, set()).update(keys)

    for keys in by_time.values():
        group("same_time", keys)
    for signature, keys in by_copy.items():
        group("repeated_queued_text", keys)
        if signature in published:
            # Show the IDs with delivery evidence separately. Repeated copy can be intentional.
            peers = set(keys) | set(published[signature])
            if len(peers) > 1:
                reason = "possible_prior_publication"
                conflicts.setdefault(reason, []).append(sorted(peers))
                review.setdefault(reason, set()).update(keys)
    if args.within_minutes:
        # Adjacent gaps suffice to identify every affected ID, with bounded output.
        horizon = timedelta(minutes=args.within_minutes)
        for jobs in by_channel.values():
            jobs.sort()
            for (at, first), (later, second) in zip(jobs, jobs[1:]):
                if at < later and later - at < horizon:
                    group("nearby_times", [first, second])
                elif truncated and later - at == horizon:
                    # A displayed gap of exactly N minutes can be just below N.
                    group("gap_precision_unknown", [first, second])

    flagged = set().union(*review.values(), *excluded.values())
    def ids(keys):
        return len(keys) if args.counts_only else sorted(keys)
    return {
        **base,
        "status": "attention" if flagged or not scheduled else "checked",
        "evidence_at": observed.isoformat() if observed else None,
        "time_basis": "clock_checked" if args.fresh_within is not None else "supplied" if observed else "unknown",
        "within_minutes": args.within_minutes,
        "saved_rows": len(rows),
        "state_counts": states,
        "queued_ids_compared": len(scheduled),
        "queued_ids_to_review": ids(set(scheduled) & flagged),
        "other_ids_to_review": ids(flagged - scheduled.keys()),
        "excluded_from_comparison": {reason: ids(keys) for reason, keys in sorted(excluded.items())},
        "exceptions": {reason: ids(keys) for reason, keys in sorted(review.items())},
        "groups": {reason: len(groups) if args.counts_only else sorted(groups)
                   for reason, groups in sorted(conflicts.items())},
        "limits": ("Same integration and provider only. Exact text and UTC instants. Lists can omit replies. "
                   "A repeated message can be intentional. Missing rows, edits, media and other accounts remain unknown."),
        "next": ("Check the date range and excluded rows. Compare flagged IDs against original approvals and delivery "
                 "records. Never send, delete, reschedule or retry from this scan."),
    }
