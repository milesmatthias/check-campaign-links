# Postiz timed out. Should I retry the batch?

Hold all retries after a timeout or ECONNRESET from `posts:create`. A lost response leaves the write uncertain. Check each destination against a later readback. With only a short list, follow the [manual checks](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/reconcile-postiz-timeout/SKILL.md).

## Try a five-channel example

With permission, save the [offline example](https://softwarebymiles.com/check-campaign-links/postiz-timeout/postiz-timeout.zip), verify its [SHA-256](https://softwarebymiles.com/check-campaign-links/postiz-timeout/postiz-timeout.zip.sha256) and unzip it. Review the [code](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/reconcile-postiz-timeout/check_timeout.py) before running with Python 3.10+.

The same files are available individually. Save [check_timeout.py](https://softwarebymiles.com/check-campaign-links/postiz-timeout/check_timeout.py), its [SHA-256](https://softwarebymiles.com/check-campaign-links/postiz-timeout/check_timeout.py.sha256), the [original request](https://softwarebymiles.com/check-campaign-links/postiz-timeout/attempt.json) and [later list](https://softwarebymiles.com/check-campaign-links/postiz-timeout/list.json) together.

```sh
python3 -I -B -S check_timeout.py --attempt attempt.json --strict < list.json
```

Expect exit 1 for review. Exit 2 means invalid input. The [expected report](https://softwarebymiles.com/check-campaign-links/postiz-timeout/result.json) follows the original request order.

1. Q1 is queued at the intended time.
2. S2 is marked published.
3. X3 has a provider error and a release URL. Verify publication independently.
4. F4 has a different link. F5 has the original text two minutes earlier.
5. No candidate in the list. Y7 is on another profile. Check coverage.

## Use a saved agent result

To reproduce the agent report with the ZIP, add `--postiz-tool` and replace `list.json` with `tool-list.json` from the same folder.

Or pass [the complete fictional arguments](https://softwarebymiles.com/check-campaign-links/postiz-timeout/agent-input.json) to the local MCP tool `scan_postiz_queue`. Supply `attempt` and `output` together. The [agent report](https://softwarebymiles.com/check-campaign-links/postiz-timeout/agent-result.json) shows the error. The saved `postsListTool` result omits the release URL. For the single-file command, add `--postiz-tool` only if passing that tool's saved output as the list.

## Use your own files

Use only redacted, authorized copies. Preserve distinct integration IDs, the original timed schedule with its offset and a later saved list covering the schedule. Verify workspace, capture time and filters. A record can match by time or wording alone. Check omissions and flags. Confirm using the original receipt or provider evidence. Compare links, media, settings and replies separately. No result proves delivery or authorizes a retry.

[Input limits](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/postiz-timeout.md) · [MCP setup](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/mcp.md) · [Worked example](https://softwarebymiles.com/check-campaign-links/postiz-timeout/)
