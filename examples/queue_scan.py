"""Review a saved Postiz list without needing or inferring an approval."""

from collections import Counter
from datetime import timedelta

from audit_queue import instant, safe_text
from check import opaque, require


def comparable_copy(text):
    # A joiner in an emoji sequence is part of the copy. Preserve it for exact
    # comparison while retaining the stricter approval check for invisible text.
    return type(text) is str and safe_text(text.replace("\u200d", ""))


def queue_scan(args, response, flags, now):
    """Group independent IDs by exact, local-only comparisons. Keep text out of results."""
    observed = instant(args.as_of) if args.as_of else None
    base = {"check": "postiz_scan", "retry_authorized": False, "approvals_checked": False,
            "replies_checked": False, "delivery_verified": False}
    if args.fresh_within is not None:
        if not now - timedelta(minutes=args.fresh_within) <= observed <= now:
            return {**base, "status": "unusable_time", "next": "Check the snapshot time and obtain a fresh list."}
    rows = response["posts"]
    counts = Counter(row["id"] for row in rows)
    scheduled = {}
    by_time, by_copy, published, by_channel = {}, {}, {}, {}
    review, excluded, conflicts = {}, {}, {}
    for row in rows:
        key = row["id"]
        channel = row["integration"]
        account = opaque(channel["id"]), opaque(channel["providerIdentifier"])
        state = opaque(row["state"])
        prior = flags.get(key, set())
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
