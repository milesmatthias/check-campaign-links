# Check Campaign Links

Scan a saved Postiz queue for duplicates, compare it with an independent approval, or check a Bluesky record before deciding whether to retry. The tool runs offline with Python 3.10 or later. It never looks up links, calls a provider, posts or retries. No API key or account is required.

## Choose the check

- [Postiz timed out after posts:create](https://softwarebymiles.com/check-campaign-links/postiz-timeout/index.md) checks each destination against a saved list before a retry. Includes a five-channel example and local MCP arguments.
- [Check a proposed Postiz post](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight.json) with these fictional arguments to `scan_postiz_queue`. Match earlier and later wording on the same profile, even after a tracking link changes.
- [Find duplicate scheduled posts in Postiz](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/index.md) with the single-file `--scan` command. Use `--postiz-tool` for a saved `postsListTool` result. The local MCP tool `scan_postiz_queue` accepts [the same object](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/postiz-tool.json). No CSV or API key needed.
- For an [approved CSV and a saved Postiz export](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/calendar.md), use [audit-postiz-queue](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.7.0/audit-postiz-queue.zip). Verify the [checksum](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.7.0/SHA256SUMS), extract the archive and run `python3 -I -B -S audit_calendar.py --demo` inside the skill folder. Expect one match and three holds.
- To [verify scheduled posts](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md), use `queue` or the local MCP tool `audit_postiz_queue`. Use stable IDs to compare accounts, channels, scheduled times, queue state, text and exact URLs. A queue match cannot prove publication.
- For a [Bluesky retry decision](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md), use `receipts` or `check_bluesky_records`. Compare the intended destination with the link in the supplied record. A missing record cannot establish failure.

The examples use fictional data. For real work, keep a separate approved original. Never infer IDs by order or copy expectations from the record under test. Without an original or a reliable ID mapping, leave the comparison unresolved.

## Try the offline example

Download the [Python command](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.7.0/check-campaign-links.pyz) and compare its SHA-256 with the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.7.0/SHA256SUMS). From the download directory, run

```sh
python3 check-campaign-links.pyz demo
```

Expect a missing link for `row02` and a record for `C01` despite a sender error. For a current check, use the [input and freshness guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md). The examples only describe their supplied snapshots.

## Agent setup

Use the [skill index](https://softwarebymiles.com/.well-known/agent-skills/index.json) or the [install guide](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/agents.md). Keep the chosen skill directory intact. Keep credentials, customer information and signed URLs out of inputs. Local checks send no telemetry. Agent hosts can have separate data policies.

[Project page](https://softwarebymiles.com/check-campaign-links/) · [Source](https://github.com/milesmatthias/check-campaign-links) · [Privacy](https://github.com/milesmatthias/check-campaign-links/blob/main/PRIVACY.md)
