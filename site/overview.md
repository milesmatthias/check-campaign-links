# Check Campaign Links

Compare a saved Postiz queue with an independent approval, or check a Bluesky record before deciding whether to retry. The tool runs offline with Python 3.10 or later. It never looks up links, calls a provider, posts or retries. No API key or account is required.

## Choose the check

- To [verify scheduled posts](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/index.md), use `queue` or the local MCP tool `audit_postiz_queue`. Use stable IDs to compare accounts, channels, scheduled times, queue state, text and exact URLs. A queue match cannot prove publication.
- For a [Bluesky retry decision](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md), use `receipts` or `check_bluesky_records`. Compare the intended destination with the link in the supplied record. A missing record cannot establish failure.

The examples use fictional data. For real work, keep a separate approved original. Never infer IDs by order or copy expectations from the record under test. Without an original or a reliable ID mapping, leave the comparison unresolved.

## Try the offline example

Download the [Python command](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.2.1/check-campaign-links.pyz) and compare its SHA-256 with the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.2.1/SHA256SUMS). From the download directory, run

```sh
python3 check-campaign-links.pyz demo
```

Expect a missing link for `row02` and a record for `C01` despite a sender error. For a current check, use the [input and freshness guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md). The examples only describe their supplied snapshots.

## Agent setup

Use the [skill index](https://softwarebymiles.com/.well-known/agent-skills/index.json) or the [install guide](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/agents.md). The whole skill directory is required. Keep credentials, customer information and signed URLs out of inputs. Local checks send no telemetry. Agent hosts can have separate data policies.

[Project page](https://softwarebymiles.com/check-campaign-links/) · [Source](https://github.com/milesmatthias/check-campaign-links) · [Privacy](https://github.com/milesmatthias/check-campaign-links/blob/main/PRIVACY.md)
