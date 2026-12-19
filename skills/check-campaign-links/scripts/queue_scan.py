"""Review a saved Postiz list without needing or inferring an approval."""

from collections import Counter
from datetime import timedelta
import re
from types import SimpleNamespace
import unicodedata
from urllib.parse import urlsplit

from audit_queue import instant, safe_text
from check import array, exact, opaque, require


# Pinned postsListTool schemas and output mappers are listed in docs/postiz-versions.md.
# Only the caller can identify the exporting server. Never infer it from missing fields.
NO_ERROR_FIELD = ("2.24.0", "2.25.0")
NO_NOTE_FIELD = NO_ERROR_FIELD + ("2.25.1", "2.25.2", "2.25.3", "2.26.0", "2.26.1", "2.26.2", "2.26.3", "2.26.4")
POSTIZ_VERSIONS = NO_NOTE_FIELD + ("2.27.0", "2.28.0", "2.30.0")


def tool_posts(response, postiz_version=None):
    """Accept the saved, structured output of Postiz postsListTool, never a transport transcript."""
    # This tool's source explicitly formats UTC to seconds and drops the suffix.
    # Applying this exception to a general List Posts export would guess its time zone.
    require(postiz_version is None or postiz_version in POSTIZ_VERSIONS)
    legacy = postiz_version in NO_NOTE_FIELD
    notices = () if postiz_version in NO_ERROR_FIELD else ("error",) if legacy else ("error", "note")
    required = "id integrationId platform publishDate state content " + " ".join(notices)
    optional = "integrationName group settings" + ("" if legacy else " integrationPicture")
    if isinstance(response, dict) and "output" in response:
        exact(response, "output")
        response = response["output"]
    exact(response, "posts")
    rows = []
    for row in array(response["posts"], low=0, high=15000):
        exact(row, required, optional)
        stamp = row["publishDate"]
        require(type(stamp) is str and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}", stamp))
        instant(stamp + "Z")
        require(type(row["content"]) is str and row["state"] in ("QUEUE", "DRAFT", "ERROR", "PUBLISHED"))
        require(all(row[k] is None or type(row[k]) is str for k in notices))
        if "integrationName" in row:
            require(type(row["integrationName"]) is str)
        if "integrationPicture" in row:
            require(row["integrationPicture"] is None or type(row["integrationPicture"]) is str)
        if "group" in row:
            require(type(row["group"]) is str)
        rows.append({
            "id": opaque(row["id"]), "content": row["content"], "state": row["state"],
            "publishDate": stamp + "Z", **{k: row[k] for k in notices},
            "integration": {"id": opaque(row["integrationId"]), "providerIdentifier": opaque(row["platform"])},
        })
    return {"posts": rows}


def normalize_list(response, *, postiz_list=False, postiz_tool=False, scan=False, postiz_version=None):
    require(postiz_version is None or (postiz_tool and scan))
    if postiz_tool:
        response = tool_posts(response, postiz_version)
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
        # A scan can contain repeated IDs on different profiles. Keep warnings
        # attached to the originating row. Approval joins still require stable IDs.
        if scan:
            key = len(rows)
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


def tool_scope(report, postiz_version=None):
    report["source_format"] = "postsListTool"
    report["scope_note"] = ("Postiz returns UTC seconds without a suffix. Only the supplied window is visible. "
                            "Use finer timestamps for uncertain boundaries. The list can omit replies, recurrence and publication references. "
                            "Check independent evidence before changing a schedule.")
    if postiz_version is not None:
        require(postiz_version in POSTIZ_VERSIONS)
        report["postiz_version"] = postiz_version
        report["version_source"] = "caller_declared"
    if postiz_version in NO_NOTE_FIELD:
        absent = ["error"] if postiz_version in NO_ERROR_FIELD else []
        absent.extend(["note", "integrationPicture"])
        report["unavailable_fields"] = absent
        report["scope_note"] += (" This release omits " + " and ".join((", ".join(absent[:-1]), absent[-1])) +
                                 ". Provider warnings may be missing. Check the original delivery records.")
        # The comparison is useful, but a missing warning must never become an all-clear.
        if report["status"] == "checked":
            report["status"] = "attention"
    return report


def scan_tool(data, counts_only, fresh_within, now, postiz_version=None):
    """The MCP tool and the packaged CLI accept the same redacted agent result."""
    exact(data, "output", "as_of within_minutes candidate repeat_days attempt")
    if "attempt" in data:
        require(type(data["attempt"]) is dict and not {"candidate", "within_minutes", "repeat_days"} & data.keys())
    if "candidate" in data:
        require(type(data["candidate"]) is dict)
    if "repeat_days" in data:
        require(type(data["repeat_days"]) is int and 1 <= data["repeat_days"] <= 90)
    exact(data["output"], "posts")
    if "as_of" in data:
        instant(data["as_of"])
    if "within_minutes" in data:
        n = data["within_minutes"]
        require(type(n) is int and 1 <= n <= 1440)
    require(fresh_within is None or "as_of" in data)
    opts = SimpleNamespace(as_of=data.get("as_of"), within_minutes=data.get("within_minutes"), postiz_tool=True,
                           counts_only=counts_only, fresh_within=fresh_within,
                           candidate=data.get("candidate"), repeat_days=data.get("repeat_days"), attempt=data.get("attempt"))
    rows, flags, _ = normalize_list(data["output"], postiz_tool=True, scan=True, postiz_version=postiz_version)
    return tool_scope(queue_scan(opts, rows, flags, now), postiz_version)


def comparable_copy(text):
    # A joiner in an emoji sequence is part of the copy. Preserve it for exact
    # comparison while retaining the stricter approval check for invisible text.
    return type(text) is str and safe_text(text.replace("\u200d", ""))


def plain_web_link(token):
    """Recognize a whole URL token conservatively, without decoding or visiting it."""
    if not token.lower().startswith(("http://", "https://")) or len(token) > 8192:
        return False
    if token[-1] in ".,!;:" or re.search(r"""[<>"{}|^\\\x60]|%(?![0-9a-fA-F]{2})""", token):
        return False
    try:
        link = urlsplit(token)
        if not link.hostname or link.username is not None or link.port == 0 or link.netloc.endswith(":"):
            return False
        if link.netloc.startswith("["):
            if not re.fullmatch(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", link.netloc):
                return False
        else:
            host = link.hostname.encode("idna").decode("ascii")
            if not re.fullmatch(r"[a-zA-Z0-9.-]+", host) or any(
                    not part or part.startswith("-") or part.endswith("-") for part in host.split(".")):
                return False
    except (ValueError, UnicodeError):
        return False
    # Parentheses can be part of a path. Do not discard an unmatched wrapper.
    depth = 0
    for char in token:
        if char == "(":
            depth += 1
        if char == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def repeat_text(text):
    """Compare wording only. Never change a URL check or an approved-text comparison."""
    if not comparable_copy(text) or len(text) > 65536:
        return None
    key = " ".join(token for token in text.split() if not plain_web_link(token))
    if not any(ch.isalnum() for ch in key):
        return None
    # Bound combining runs before canonical normalization on untrusted input.
    marks = 0
    for ch in key:
        marks = marks + 1 if unicodedata.combining(ch) else 0
        if marks > 128:
            return None
    return unicodedata.normalize("NFC", key.casefold())


def repeat_groups(records, days, truncated, conflicts, review):
    """Use adjacent queued neighbors and the closest publication on each side."""
    horizon = timedelta(days=days)
    seen = set()

    def pair(first, second, reason):
        at, key, _, _ = first
        later, peer, _, _ = second
        distance = abs(later - at)
        if distance > horizon or key == peer:
            return
        if truncated and distance == horizon:
            reason = "repeat_window_precision"
        ids = tuple(sorted((key, peer)))
        if (reason, ids) not in seen:
            conflicts.setdefault(reason, []).append(list(ids))
            seen.add((reason, ids))
        review.setdefault(reason, set()).add(key)
        if second[2]:
            review[reason].add(peer)

    for items in records.values():
        items.sort()
        for order in (items, reversed(items)):
            queued = published = None
            for item in order:
                if item[2]:
                    if queued is not None:
                        pair(item, queued, "repeat_queued")
                    if published is not None:
                        pair(item, published, "repeat_publication")
                    queued = item
                if item[3]:
                    published = item


def check_candidate(args, rows, flags, base, observed, now):
    """One unscheduled proposal against a saved date range. No fictional saved ID."""
    proposed = args.candidate
    exact(proposed, "integrationId platform publishDate content")
    profile = opaque(proposed["integrationId"]), opaque(proposed["platform"])
    require(type(proposed["content"]) is str)
    wanted = repeat_text(proposed["content"])
    when = instant(proposed["publishDate"])
    days = args.repeat_days if args.repeat_days is not None else 7
    horizon = timedelta(days=days)
    gap = timedelta(minutes=args.within_minutes or 0)
    precision = timedelta(microseconds=999999) if args.postiz_tool else timedelta()
    zero = timedelta()
    basis = now if args.fresh_within is not None else observed
    counts = Counter(row["id"] for row in rows)
    warnings, unresolved = {}, {}
    compared, in_range = 0, 0
    issues = []

    if wanted is None:
        issues.append("proposal_copy_unavailable")
    if basis and when <= basis:
        if args.fresh_within is not None:
            return {**base, "status": "time_passed", "next": "Check the intended time and delivery records."}
        issues.append("proposal_time_passed")

    for index, row in enumerate(rows):
        key = row["id"]
        channel = row["integration"]
        account = opaque(channel["id"]), opaque(channel["providerIdentifier"])
        state = opaque(row["state"])
        if account != profile:
            continue
        prior = flags.get(index, set())
        if state == "PUBLISHED":
            prior = prior - {"publication_reference", "published_state"}
        if counts[key] > 1 or "recurrence_needs_review" in prior:
            if counts[key] > 1:
                unresolved.setdefault("ambiguous_saved_id", set()).add(key)
            if "recurrence_needs_review" in prior:
                unresolved.setdefault("recurring_post", set()).add(key)
            for reason in prior - {"recurrence_needs_review"}:
                unresolved.setdefault(reason, set()).add(key)
            continue
        if state == "DRAFT" and not prior:
            continue
        try:
            start = instant(row["publishDate"]) - when
        except (ValueError, OverflowError):
            unresolved.setdefault("unconfirmed_time", set()).add(key)
            for reason in prior:
                unresolved.setdefault(reason, set()).add(key)
            continue
        end = start + precision
        if start > horizon or end < -horizon:
            continue
        in_range += 1
        for reason in prior:
            unresolved.setdefault(reason, set()).add(key)
        if state not in ("QUEUE", "PUBLISHED", "DRAFT", "ERROR"):
            unresolved.setdefault("check_delivery_state", set()).add(key)
        if state not in ("QUEUE", "PUBLISHED") and "publication_reference" not in prior:
            continue
        if end < zero:
            relative = "before"
        elif start > zero:
            relative = "after"
        else:
            relative = "same_second" if precision else "same_time"
        if state == "QUEUE":
            if basis and start <= basis - when:
                # With a truncated time, wait for the whole displayed second to elapse.
                uncertain = args.postiz_tool and basis - when - start < timedelta(seconds=1)
                reason = "due_time_precision_unknown" if uncertain else "mistimed_or_overdue"
                unresolved.setdefault(reason, set()).add(key)
            if start <= zero <= end:
                warnings.setdefault(relative, set()).add(key)
            elif max(abs(start), abs(end)) < gap:
                warnings.setdefault("nearby_times", set()).add(key)
            elif min(abs(start), abs(end)) < gap:
                unresolved.setdefault("gap_precision_unknown", set()).add(key)
        signature = repeat_text(row["content"])
        if signature is None:
            unresolved.setdefault("repeat_copy_unavailable", set()).add(key)
            continue
        if wanted is None:
            continue
        compared += 1
        if signature != wanted:
            continue
        if start < -horizon or end > horizon:
            unresolved.setdefault("repeat_window_precision", set()).add(key)
            continue
        kind = ("published" if state == "PUBLISHED" else
                "queued" if state == "QUEUE" else "publication_reference")
        warnings.setdefault(f"repeat_{kind}_{relative}", set()).add(key)

    if not compared:
        issues.append("no_comparable_posts")
    def report_ids(mapping):
        return {reason: len(keys) if args.counts_only else sorted(keys)
                for reason, keys in sorted(mapping.items())}
    return {
        **base, "status": "attention" if warnings or unresolved or issues else "checked",
        "time_basis": "clock_checked" if args.fresh_within is not None else "supplied" if observed else "unknown",
        "repeat_days": days, "within_minutes": args.within_minutes,
        "saved_rows": len(rows), "profile_rows_in_window": in_range, "copy_comparisons": compared,
        "warnings": report_ids(warnings), "unresolved": report_ids(unresolved), "limitations": issues,
        "range_verified": False,
        "limits": ("Same profile and service. Ignores case, whitespace differences and stand-alone web links. "
                   "Compares wording only. Repeats can be intentional. No semantic or media comparison."),
        "next": ("Check that the list covers both sides of the proposed time. Review IDs, original links and "
                 "delivery evidence. Never send, delete, reschedule or retry from this scan."),
    }


def request_targets(attempt):
    """Use only a saved, timed create request. Never reconstruct one from the list."""
    exact(attempt, "type date posts", "tags shortLink creationMethod")
    require(attempt["type"] == "schedule")
    when = instant(attempt["date"])
    if "shortLink" in attempt:
        require(type(attempt["shortLink"]) is bool)
    if "tags" in attempt:
        require(type(attempt["tags"]) is list)
    if "creationMethod" in attempt:
        require(type(attempt["creationMethod"]) is str)
    targets = {}
    for post in array(attempt["posts"], high=100):
        exact(post, "integration value", "settings")
        exact(post["integration"], "id")
        profile = opaque(post["integration"]["id"])
        require(profile not in targets)
        parts = array(post["value"], high=500)
        for part in parts:
            exact(part, "content", "image delay")
            require(type(part["content"]) is str)
            if "image" in part:
                require(type(part["image"]) is list)
            if "delay" in part:
                require(type(part["delay"]) is int and part["delay"] >= 0)
        # List Posts shows top-level posts. A reply cannot identify a parent.
        content = parts[0]["content"]
        targets[profile] = (content, repeat_text(content), len(parts) - 1)
    return when, targets


def limit_attempt_rows(decisions):
    """Cap details across the report. Save space for every profile with a possible record."""
    cap = 250
    if sum(len(item["records"]) for item in decisions) <= cap:
        return
    groups = []
    for item in decisions:
        records = item["records"]
        item["omitted_rows"] = len(records)
        item["records"] = []
        possible = [r for r in records if r["possible"]]
        # Within each profile, favor records that agree on both time and content.
        possible.sort(key=lambda r: (r["text"] not in ("exact", "same_wording") or
                                     r["time"] not in ("same", "same_second"), r["text"] != "exact"))
        groups.append((possible, [r for r in records if not r["possible"]]))
    for phase in (0, 1):
        for index in range(max(len(group[phase]) for group in groups)):
            for item, group in zip(decisions, groups):
                if index < len(group[phase]):
                    item["records"].append(group[phase][index])
                    item["omitted_rows"] -= 1
                    cap -= 1
                    if not cap:
                        return


def reconcile_attempt(args, rows, flags, base, observed):
    """Locate evidence after a missing scheduling response. Timing and copy cannot prove a write."""
    when, targets = request_targets(args.attempt)
    counts = Counter(row["id"] for row in rows)
    by_profile = {key: [] for key in targets}
    providers = {key: set() for key in targets}
    for index, row in enumerate(rows):
        channel = row["integration"]
        key = opaque(channel["id"])
        provider = opaque(channel["providerIdentifier"])
        if key in targets:
            by_profile[key].append((row, flags.get(index, set())))
            providers[key].add(provider)

    decisions = []
    totals = Counter()
    for position, (key, (original, wording, replies)) in enumerate(targets.items(), 1):
        evidence = []
        categories = Counter()
        limits = []
        if len(providers[key]) > 1:
            limits.append("conflicting_providers")
        if wording is None:
            limits.append("request_wording_unavailable")
        if replies:
            limits.append("replies_omitted")
        if not by_profile[key]:
            limits.append("profile_absent")
        candidates = uncertain = 0
        for row, warnings in by_profile[key]:
            reasons = set(warnings)
            saved = row["content"]
            saved_key = repeat_text(saved)
            if comparable_copy(saved) and saved == original:
                copy = "exact"
            elif wording is not None and saved_key == wording:
                copy = "same_wording"
            elif wording is None or saved_key is None:
                copy = "unknown"
            else:
                copy = "different"
            try:
                diff = when - instant(row["publishDate"])
                if args.postiz_tool:
                    slot = "same_second" if timedelta() <= diff < timedelta(seconds=1) else "different"
                else:
                    slot = "same" if not diff else "different"
            except (ValueError, OverflowError):
                slot = "unknown"
            possible = slot in ("same", "same_second") or copy in ("exact", "same_wording")
            if counts[row["id"]] > 1:
                reasons.add("ambiguous_saved_id")
            if slot == "unknown":
                reasons.add("time_unknown")
            if copy == "unknown":
                reasons.add("text_unknown")
            uncertain_row = reasons & {"ambiguous_saved_id", "time_unknown", "text_unknown", "recurrence_needs_review"}
            if not possible and not uncertain_row:
                continue
            if possible:
                candidates += 1
            else:
                uncertain += 1
            phase = row["state"]
            if phase not in ("QUEUE", "PUBLISHED", "ERROR", "DRAFT"):
                phase = "UNKNOWN"
                reasons.add("unknown_state")
            categories[phase] += 1
            for finding in reasons:
                categories[finding] += 1
            if not args.counts_only:
                evidence.append({"id": row["id"], "state": phase, "time": slot, "text": copy,
                                 "possible": possible, "flags": sorted(reasons)})
        finding = ("multiple_possible_records" if candidates > 1 else
                   "one_possible_record" if candidates else "no_candidate_in_list")
        totals[finding] += 1
        item = {"post_number": position, "finding": finding, "possible_rows": candidates,
                "unresolved_rows": uncertain, "signals": dict(sorted(categories.items())), "limits": limits}
        if not args.counts_only:
            item["records"] = evidence
            item["omitted_rows"] = candidates + uncertain - len(evidence)
        decisions.append(item)
    if not args.counts_only:
        limit_attempt_rows(decisions)
    return {
        **base, "status": "attention", "decision": "hold_retry",
        "attempt_confirmed": False, "range_verified": False, "media_checked": False,
        "time_basis": "clock_checked" if args.fresh_within is not None else "supplied" if observed else "unknown",
        "saved_rows": len(rows), "request_posts": len(targets), "totals": dict(totals), "targets": decisions,
        "limits": ("Positions follow the request. Same integration ID and either a matching time or wording "
                   "across the supplied list. A possible record may be unrelated. No match cannot rule out a write. "
                   "Verify the workspace, date range, links, media, replies and any release references separately."),
        "next": ("Hold the retry. Confirm each channel against the original request, scheduling receipts "
                 "and provider records. Never replay the batch from this report."),
    }


def queue_scan(args, response, flags, now):
    """Group independent IDs by exact, local-only comparisons. Keep text out of results."""
    observed = instant(args.as_of) if args.as_of else None
    truncated = getattr(args, "postiz_tool", False)
    proposal = getattr(args, "candidate", None) is not None
    days = getattr(args, "repeat_days", None)
    base = {"check": "postiz_candidate" if proposal else "postiz_scan", "retry_authorized": False, "approvals_checked": False,
            "replies_checked": False, "delivery_verified": False}
    recovery = getattr(args, "attempt", None) is not None
    if recovery:
        require(not proposal and days is None and args.within_minutes is None)
        base.update(check="postiz_attempt", decision="hold_retry", attempt_confirmed=False)
    if args.fresh_within is not None:
        if not now - timedelta(minutes=args.fresh_within) <= observed <= now:
            return {**base, "status": "unusable_time", "next": "Check the snapshot time and obtain a fresh list."}
    rows = response["posts"]
    if recovery:
        return reconcile_attempt(args, rows, flags, base, observed)
    if proposal:
        return check_candidate(args, rows, flags, base, observed, now)
    records = {}
    counts = Counter(row["id"] for row in rows)
    states = dict.fromkeys(("QUEUE", "PUBLISHED", "DRAFT", "ERROR", "OTHER"), 0)
    scheduled = {}
    by_time, by_copy, published, by_channel = {}, {}, {}, {}
    review, excluded, conflicts = {}, {}, {}
    for index, row in enumerate(rows):
        key = row["id"]
        channel = row["integration"]
        account = opaque(channel["id"]), opaque(channel["providerIdentifier"])
        state = opaque(row["state"])
        states[state if state in states else "OTHER"] += 1
        prior = flags.get(index, set())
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
        evidence = "publication_reference" in prior or state == "PUBLISHED"
        if days and (evidence or state == "QUEUE"):
            wording = repeat_text(text)
            if wording is None:
                review.setdefault("repeat_copy_unavailable", set()).add(key)
            else:
                try:
                    timestamp = instant(row["publishDate"])
                except (ValueError, OverflowError):
                    review.setdefault("repeat_time_unconfirmed", set()).add(key)
                else:
                    records.setdefault((account, wording), []).append((timestamp, key, state == "QUEUE", evidence))
        if evidence:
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
        basis = now if args.fresh_within is not None else observed
        if basis and at <= basis:
            uncertain = truncated and basis - at < timedelta(seconds=1)
            review.setdefault("due_time_precision_unknown" if uncertain else "mistimed_or_overdue", set()).add(key)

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

    scope = {}
    if days:
        repeat_groups(records, days, truncated, conflicts, review)
        scope = {"repeat_days": days, "range_verified": False,
                 "repeat_scope": ("Additional wording comparison ignores case, whitespace differences and stand-alone "
                                  "web links. Shows neighboring queued pairs and nearest publication evidence on each "
                                  "side. Exact groups still cover the full supplied list. Check both ends of the window.")}
    flagged = set().union(*review.values(), *excluded.values())
    def ids(keys):
        return len(keys) if args.counts_only else sorted(keys)
    return {
        **base, **scope,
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
