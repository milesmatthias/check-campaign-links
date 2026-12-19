# How do I find duplicate scheduled posts in Postiz?

Scan a redacted saved List Posts response or the output of `postiz posts:list` locally. A CSV, account session and live API key are unnecessary. No uploads, posting, deletion, telemetry or automatic retries.

## Run one local file

With the operator's permission, save [audit_calendar.py](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py) and the [SHA-256 checksum](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py.sha256). Review the [tagged source](https://github.com/milesmatthias/check-campaign-links/blob/v0.5.0/skills/audit-postiz-queue/audit_calendar.py) before running it. Use Python 3.10+ and the standard library.

```sh
python3 -I -B -S audit_calendar.py --scan --strict < queue.json
```

Use a top-level `posts` array. Keep each saved `id`, `integration.id`, `integration.providerIdentifier`, `state`, `content` and `publishDate` with its UTC offset. Keep provider notes, publication signals and recurrence information. Exclude secrets and signed URLs. Use consistent aliases. The optional CLI heading is accepted. Limit the file to 2 MiB.

Read `groups` and `excluded_from_comparison`. Exact repeated text and the same instant are separate findings within a provider and account. To flag adjacent gaps shorter than an hour, add `--within-minutes 60`. A returned release ID, URL or published state can indicate earlier publication. Verify the original attempt independently. Never use an empty list to infer failed delivery.

Try the [fictional queue](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/queue.json) and [expected output](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/scan-result.json). A1 and A2 repeat the same text. A2 and A3 share the same instant. A4 belongs to a different account. Exit 1 means review with `--strict`. Exit 2 means invalid input. An exit of 0 cannot establish approval or delivery. An empty list requires review.

## Scan postsListTool output directly

For a saved [Postiz agent result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/postiz-tool.json) use the command below. Keep the `output.posts` array or the inner object with `posts`. The tool omits the UTC suffix and fractional seconds.

```sh
python3 -I -B -S audit_calendar.py --scan --postiz-tool --strict < postiz-tool.json
```

An agent with [the local MCP server](https://github.com/milesmatthias/check-campaign-links/blob/v0.5.0/docs/mcp.md#scan-a-saved-postiz-tool-result) can pass the redacted object with `output.posts` to `scan_postiz_queue`. Preserve `id`, `integrationId`, `platform`, `publishDate`, `content`, `state`, `error` and `note`. Keep nulls. Mark sensitive messages with nonempty aliases. Omit names, settings, groups and photos. Check a full export for gaps exactly at your limit. Preserve blanks and invisible characters. If masking changes the comparison or the host lacks access, work on a trusted local device.

## Verify the approval separately

If the calendar predates the Postiz IDs, provide an independent `approval_id,post_id` CSV from the original scheduling receipts. Use the actual export time with a UTC offset. Never infer a mapping from order, text or time. Postiz may omit replies.

```sh
python3 -I -B -S audit_calendar.py approved.csv --id-map receipts.csv --postiz-list --as-of "$OBSERVED_AT" --strict < queue.json
```

For a current decision, add `--fresh-within MINUTES` with the operator's tolerance and include `--as-of` on the scan too. [Calendar guide](https://github.com/milesmatthias/check-campaign-links/blob/v0.5.0/docs/calendar.md) · [Missing replies](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md) · [Uncertain sends](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md)
