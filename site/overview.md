# Check Campaign Links

Check Postiz duplicates and approvals or verify Bluesky replies offline with Python 3.10+. No account, API calls, URL fetching, publishing or retries.

## Choose the check

- [Postiz timed out after posts:create](https://softwarebymiles.com/check-campaign-links/postiz-timeout/index.md) compares five destinations with a saved list.
- [Check a proposed Postiz post](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight.json) with `scan_postiz_queue` to catch repeats despite changed links.
- [Find duplicate scheduled posts in Postiz](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/index.md) with the single-file `--scan` command. Use `--postiz-tool` for a saved `postsListTool` result. The local MCP tool `scan_postiz_queue` accepts [the same object](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/postiz-tool.json). No CSV or API key needed.
- For an [approved CSV and a saved Postiz export](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/calendar.md), use [audit-postiz-queue](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/audit-postiz-queue.zip). Verify the [checksum](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/SHA256SUMS), extract the archive and run `python3 -I -B -S audit_calendar.py --demo` inside the skill folder. Expect one match and three holds.
- To [verify scheduled posts](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md), use `queue` or the local MCP tool `audit_postiz_queue`. Use stable IDs to compare accounts, channels, scheduled times, queue state, text and exact URLs. A queue match cannot prove publication.
- [Check Postiz image alt text](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/index.md) by exact worker release and channel. Use the [offline version table](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/coverage.json) for one feed photo.
- [Verify a Bluesky thread](https://softwarebymiles.com/check-campaign-links/bluesky-thread/index.md) with `thread` or `verify_bluesky_thread`. Check reply order and links.
- For a [Bluesky retry decision](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md), use `receipts` or `check_bluesky_records`. Compare the intended destination with the link in the supplied record. A missing record cannot establish failure.

Examples are fictional. Use independent approvals and reliable IDs. Never infer IDs from readback order or derive expectations from the record under test.

## Try the offline example

Download the [Python command](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/check-campaign-links.pyz) and compare its SHA-256 with the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/SHA256SUMS). From the download directory, run

```sh
python3 check-campaign-links.pyz demo
```

Expect a missing link for `row02` and a record for `C01` despite a sender error. For a current check, use the [input and freshness guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md). The examples only describe their supplied snapshots.

## Agent setup

Use the [skill index](https://softwarebymiles.com/.well-known/agent-skills/index.json) or the [install guide](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/agents.md). Keep the chosen skill directory intact. Keep credentials, customer information and signed URLs out of inputs. Local checks send no telemetry. Agent hosts can have separate data policies.

[Project page](https://softwarebymiles.com/check-campaign-links/) · [Source](https://github.com/milesmatthias/check-campaign-links) · [Privacy](https://github.com/milesmatthias/check-campaign-links/blob/main/PRIVACY.md)
