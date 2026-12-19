# How do I find duplicate scheduled posts in Postiz?

Scan a saved list or check a draft offline with Python 3.10+ and its standard library. No account access, telemetry, edits or retries.

With the operator's permission, save [audit_calendar.py](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py). Verify the [checksum](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py.sha256) and review the [source](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/skills/audit-postiz-queue/audit_calendar.py).

[Check the day](https://softwarebymiles.com/check-campaign-links/postiz-calendar/index.md)

## Did I already schedule this?

Try this fictional [draft](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/candidate.json) and [queue](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/queue.json).

```sh
python3 -I -B -S audit_calendar.py --scan --candidate candidate.json --strict < queue.json
```

A1 and A2 match despite a new tracking link, spacing and case. A4 uses another profile. Check the destination separately. Cover seven days either side, across months if needed, or set `--repeat-days N`. The draft needs `integrationId`, `platform`, `publishDate` with an offset and `content`.

## Check the whole saved list

```sh
python3 -I -B -S audit_calendar.py --scan --strict < queue.json
```

Read the [result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/scan-result.json). A1 and A2 repeat exact text. A2 and A3 share a time. Add `--within-minutes 60` for gaps under one hour. Add `--repeat-days 7` for repeated wording within a week. Check publication evidence, provider notices and excluded IDs.

Use List Posts JSON or `postiz posts:list` output. Keep `posts` with each `id`, `integration.id`, `integration.providerIdentifier`, `state`, `content` and `publishDate` with an offset. Retain error, recurrence and publication signals. Use consistent aliases, no secrets or signed links. Limit inputs to 2 MiB total.

## Scan postsListTool output directly

For a [saved agent result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/postiz-tool.json) add `--postiz-tool` to either command. Preserve UTC seconds without a suffix, `integrationId`, `platform`, `error` and `note`. Resolve uncertain boundaries with finer timestamps.

Pass [these arguments](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight.json) to `scan_postiz_queue` over [local MCP](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/mcp.md#check-a-proposed-post). Add a `candidate` beside `output` to check one proposal. Read `warnings`, `unresolved` and `limitations` in the [expected result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight-result.json).

Exit 1 asks for review. Exit 2 means invalid input. For a current check, add `--as-of` and `--fresh-within MINUTES` with the true observation time and operator's tolerance. Exit 0 cannot confirm approval, delivery or a complete date range. Never infer a failed send from a missing row.

## Missing note or repeated releaseURL?

[Check which versions omit `note`](https://softwarebymiles.com/check-campaign-links/postiz-connector/index.md). Add `--postiz-version 2.26.2` to a saved tool scan only for a confirmed stock 2.26.2 export. For a full export omit both version and `--postiz-tool`. For recurring posts, `actualDate` is the original schedule. One link can appear on several dates. [Check the version and two Mondays example](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/postiz-list.md).

[Check approvals by stable ID](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/calendar.md) · [Missing replies](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md) · [Uncertain sends](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md)
