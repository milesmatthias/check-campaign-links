# Postiz integrationList or postsListTool format error

“Your Postiz instance answered integrationList in a format this connection does not know” can follow a successful native read. Compare the exact stock export version with the reader's requirements. A row missing a required key can fail even if that key allows null. An empty list provides no row evidence.

- Stock 2.26.2 omits `reconnectSuggested` from `integrationList`. Keep reconnect status unknown. Never insert false.
- Its `postsListTool` separately omits `note` and `integrationPicture`. This holds for 2.25.1–2.25.3 and 2.26.0–2.26.4. On 2.24.0 and 2.25.0, `error` is also absent.
- 2.27.0, 2.28.0 and 2.30.0 include those fields. An empty missing-key list cannot establish compatibility. The [18-release table](https://softwarebymiles.com/check-campaign-links/postiz-connector/versions.json) uses exact version keys under `versions`. Check `registered` before `missing`. Unlisted and modified builds are unknown. [Pinned sources and limits](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/postiz-versions.md).

## Scan a saved 2.26.2 list

A connector error or channel list alone cannot establish which posts exist. Hold retries. For a saved native posts result, keep stable aliases, UTC seconds, state, text equality and warning fields. Remove settings, pictures, names and private data. Preserve nulls and omissions. Never guess a version to fit the data.

With permission, save [audit_calendar.py](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py), its [SHA-256](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/audit_calendar.py.sha256) and the [fictional list](https://softwarebymiles.com/check-campaign-links/postiz-connector/postiz-2-26-2.json). Review the code, verify the hash and run locally with Python 3.10+.

```sh
python3 -I -B -S audit_calendar.py --scan --postiz-tool --postiz-version 2.26.2 --strict < postiz-2-26-2.json
```

Expect exit 1. q1 and q2 repeat. e3 has a provider error. p4 has state PUBLISHED. Delivery remains unverified. Read [the result](https://softwarebymiles.com/check-campaign-links/postiz-connector/result.json). Report `unavailable_fields` even when no repeat was found. Exit 2 means invalid input.

For [local MCP](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/mcp.md), pass [these arguments](https://softwarebymiles.com/check-campaign-links/postiz-connector/arguments.json) to `scan_postiz_queue`. Supply `postiz_version` beside `output` only from independent evidence. Use a [full List Posts export](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/index.md) for an unknown build or for approvals when warnings are missing.
