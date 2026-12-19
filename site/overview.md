# Check Campaign Links

Check Postiz approvals, duplicates and Bluesky replies offline. Python 3.10+. No account, API calls, sends or retries.

## Choose the check

- [Empty Postiz webhook array](https://softwarebymiles.com/check-campaign-links/postiz-webhook/index.md) covers 18 releases.
- [Postiz timed out after posts:create](https://softwarebymiles.com/check-campaign-links/postiz-timeout/index.md) checks five channels.
- [Check a proposed Postiz post](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight.json) with `scan_postiz_queue` for repeats.
- [Find duplicate scheduled posts in Postiz](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/index.md) with `--scan`. Add `--postiz-tool` for `postsListTool`. MCP `scan_postiz_queue` accepts [this object](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/postiz-tool.json).
- For an [approved CSV and a saved Postiz export](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/calendar.md), use [audit-postiz-queue](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/audit-postiz-queue.zip). Verify the [checksum](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/SHA256SUMS), extract the archive and run `python3 -I -B -S audit_calendar.py --demo` inside the skill folder. Expect one match and three holds.
- To [verify scheduled posts](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md), use `queue` or the local MCP tool `audit_postiz_queue`. Compare stable IDs, profiles, times, state, text and URLs. Verify publication separately.
- [Postiz says a Bluesky post is too long](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/index.md) checks each reply before scheduling.
- [TikTok post ID tests](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/index.md) catch rounding and lost IDs.
- [Check Postiz image alt text](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/index.md) by exact worker release and channel. Use the [offline version table](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/coverage.json) for one feed photo.
- [Verify a Bluesky thread](https://softwarebymiles.com/check-campaign-links/bluesky-thread/index.md) with `thread` or `verify_bluesky_thread`. Check reply order and links.
- For a [Bluesky retry decision](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md), use `receipts` or `check_bluesky_records`. Compare exact links. Absence cannot prove failure.

Use independent approvals. Never infer IDs from row order.

## Try the offline example

Download the [Python command](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/check-campaign-links.pyz) and compare its SHA-256 with the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.8.0/SHA256SUMS). From the download directory, run

```sh
python3 check-campaign-links.pyz demo
```

Expect a missing link for `row02` and a record for `C01` despite a sender error. For a current check, use the [input and freshness guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md).

## Agent setup

[Look up Postiz releases](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/agents.md#look-up-a-postiz-release) with public inputs.

Use the [skill index](https://softwarebymiles.com/.well-known/agent-skills/index.json) or the [install guide](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/agents.md). Keep skills intact. Omit secrets, private data and signed URLs. Agent hosts can see inputs.

[Project page](https://softwarebymiles.com/check-campaign-links/) · [Source](https://github.com/milesmatthias/check-campaign-links) · [Privacy](https://github.com/milesmatthias/check-campaign-links/blob/main/PRIVACY.md)
