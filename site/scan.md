# How do I find duplicate scheduled posts in Postiz?

Check a proposed post before scheduling or scan a saved list. Both run offline with Python 3.10+ and the standard library. No account access, telemetry, post changes or retries.

With the operator's permission, save [audit_calendar.py](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py). Verify the [checksum](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py.sha256) and review the [source](https://github.com/milesmatthias/check-campaign-links/blob/v0.7.0/skills/audit-postiz-queue/audit_calendar.py).

## Did I already schedule this?

Try this fictional [draft](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/candidate.json) and [queue](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/queue.json).

```sh
python3 -I -B -S audit_calendar.py --scan --candidate candidate.json --strict < queue.json
```

A1 and A2 already use this wording. The new tracking link, spacing and case do not hide it. A4 belongs to another profile. Check the destination separately. Include seven days on each side of the draft time or change the window with `--repeat-days N`. Include adjacent months. The draft needs `integrationId`, `platform`, `publishDate` with an offset and `content`.

## Check the whole saved list

```sh
python3 -I -B -S audit_calendar.py --scan --strict < queue.json
```

Read the [result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/scan-result.json). A1 and A2 repeat exact text. A2 and A3 share a time. Add `--within-minutes 60` for gaps under one hour. Add `--repeat-days 7` for repeated wording within a week. Check publication evidence, provider notices and excluded IDs.

Use List Posts JSON or `postiz posts:list` output. Keep `posts` with each `id`, `integration.id`, `integration.providerIdentifier`, `state`, `content` and `publishDate` with an offset. Retain error, recurrence and publication signals. Use consistent aliases, no secrets or signed links. Limit inputs to 2 MiB total.

## Scan postsListTool output directly

For a [saved agent result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/postiz-tool.json) add `--postiz-tool` to either command. Preserve UTC seconds without a suffix, `integrationId`, `platform`, `error` and `note`. Resolve uncertain boundaries with finer timestamps.

Pass these [complete arguments](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight.json) to `scan_postiz_queue` over [local MCP](https://github.com/milesmatthias/check-campaign-links/blob/v0.7.0/docs/mcp.md#check-a-proposed-post). A `candidate` alongside `output` focuses the check on that proposal. Read `warnings`, `unresolved` and `limitations` in the [expected result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight-result.json).

Exit 1 asks for review. Exit 2 means invalid input. For a current check, add `--as-of` and `--fresh-within MINUTES` with the true observation time and operator's tolerance. Exit 0 cannot confirm approval, delivery or a complete date range. Never infer a failed send from a missing row.

[Check approvals by stable ID](https://github.com/milesmatthias/check-campaign-links/blob/v0.7.0/docs/calendar.md) · [Missing replies](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md) · [Uncertain sends](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md)
