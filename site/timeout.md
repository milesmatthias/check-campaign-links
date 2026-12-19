# Postiz timed out. Should I retry the batch?

Hold all retries after a timeout or ECONNRESET from `posts:create`. A lost response leaves the write uncertain. Check each destination against a later readback. With only a short list, follow the [manual checks](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/skills/reconcile-postiz-timeout/SKILL.md).

## Try a five-channel example

With permission, save [audit_calendar.py](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py), its [SHA-256](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py.sha256), the [original request](https://softwarebymiles.com/check-campaign-links/postiz-timeout/attempt.json) and the [subsequent list](https://softwarebymiles.com/check-campaign-links/postiz-timeout/list.json) in one directory. Review the [source](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/skills/audit-postiz-queue/audit_calendar.py) and checksum. Run locally with Python 3.10+.

```sh
python3 -I -B -S audit_calendar.py --scan --attempt attempt.json --strict < list.json
```

Expect exit 1 for review. Exit 2 means invalid input. The [expected report](https://softwarebymiles.com/check-campaign-links/postiz-timeout/result.json) follows the original request order.

1. Q1 is queued at the intended time.
2. S2 is marked published.
3. X3 has a provider error and a release URL. Verify publication independently.
4. F4 has a different link. F5 has the original text two minutes earlier.
5. No candidate in the list. Y7 is on another profile. Check coverage.

## Use a saved agent result

Pass [the complete fictional arguments](https://softwarebymiles.com/check-campaign-links/postiz-timeout/agent-input.json) to the local MCP tool `scan_postiz_queue`. Supply `attempt` and `output` together. The [agent report](https://softwarebymiles.com/check-campaign-links/postiz-timeout/agent-result.json) shows the error. The saved `postsListTool` result omits the release URL. For the single-file command, add `--postiz-tool` only if passing that tool's saved output as the list.

## Use your own files

Use only redacted, authorized copies. Preserve distinct integration IDs, the original timed schedule with its offset and a later saved list covering the schedule. Verify workspace, capture time and filters. A record can match by time or wording alone. Check omissions and flags. Confirm using the original receipt or provider evidence. Compare links, media, settings and replies separately. No result proves delivery or authorizes a retry.

[Input limits](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/postiz-timeout.md) · [MCP setup](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/mcp.md) · [Worked example](https://softwarebymiles.com/check-campaign-links/postiz-timeout/)
