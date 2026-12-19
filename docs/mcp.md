# Check Campaign Links over MCP

Use a saved, redacted Postiz agent result to screen a queue. Add independent approvals to verify what was saved or compare Bluesky records with an earlier attempt. The process reads JSON over standard input. It cannot fetch a post, open a supplied path, publish, retry or record usage.

| Tool | Inputs | Useful result |
| --- | --- | --- |
| `scan_postiz_queue` | [Redacted postsListTool result](../skills/check-campaign-links/references/postiz-tool.json) | Which posts repeat, share a time or show signs of earlier publication? |
| `audit_postiz_queue` | [Approved rows and saved Postiz queue](../skills/check-campaign-links/references/queue.json) | Which IDs lost a link, changed accounts or need review? |
| `check_bluesky_records` | [Expected links, known attempts and supplied records](../skills/check-campaign-links/references/receipts.json) | Did a reported error leave the intended record? Is the actual destination different? |
| `verify_bluesky_thread` | [Approved thread, ordered receipts and saved getPosts data](../examples/bluesky-thread.json) | Which replies branch off or link to a different page? |

## Connect a local client

Download the [Python command](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links.pyz). Review the [source](../skills/check-campaign-links/scripts/offline_mcp.py) and verify the [checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/SHA256SUMS). The command needs Python 3.10+ and no third-party dependencies. Use an absolute path in your client's local stdio configuration. Replace `python3` with your Python executable if necessary.

```json
{
  "mcpServers": {
    "check-campaign-links": {
      "command": "python3",
      "args": ["-I", "-B", "-S", "/absolute/path/check-campaign-links.pyz", "mcp"]
    }
  }
}
```

From a checkout the equivalent command is `python3 -I -B -S campaign.py mcp`. Start it from your client. It waits for protocol messages and exits when the input stream closes. Clients that accept Python MCP bundles can instead open the [MCPB download](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links.mcpb). A client may restrict unsigned bundles. Keep your client's trust policy intact.

## Scan a saved Postiz tool result

Use `scan_postiz_queue` when the operator already has a redacted [postsListTool result](../skills/check-campaign-links/references/guide.md#postiz-agent-result). Pass the object with its `output.posts` array directly. Only send data the host is allowed to see. Omit pictures, names, groups and settings. Keep stable IDs, the original UTC seconds, copy equality and provider warnings.

Try these [fictional tool arguments](../skills/check-campaign-links/references/postiz-tool.json). Expect `repeated_queued_text` for A1 and A2, and `same_time` for A2 and A3. A4 uses another account. For a minimum gap add `within_minutes` beside `output`. For example, 60 flags adjacent posts less than an hour apart within a profile. The agent tool drops fractions of a second, so a gap displayed as exactly 60 minutes needs a more precise timestamp. This scan can miss replies, recurring jobs and publication references. An empty list never establishes that a retry is safe.

If the agent tool omitted `note`, [verify the exporting version](postiz-versions.md). For a confirmed stock 2.26.2 file, add `"postiz_version":"2.26.2"` beside `output` in the tool arguments. Try the [four-row example](../examples/postiz-2-26-2.json) with that argument. Expect `q1` and `q2` to repeat, a warning for `e3`, and `unavailable_fields` containing `note` and `integrationPicture`. Keep omitted fields absent. The checker reports the caller's version and cannot infer it. Use a standalone scan for a saved List Posts API response.

## Verify a Bluesky thread

Pass the [four-part example](../examples/bluesky-thread.json) as the arguments to `verify_bluesky_thread`. Keep the sender receipts in planned order. The readback can be shuffled. Expect a parent mismatch on 3 and a destination change on 4. [Check the original evidence and limits](bluesky-thread.md). For a single send, use `check_bluesky_records` instead.

## Review a timeout after posts:create

Pass [this five-channel example](https://softwarebymiles.com/check-campaign-links/postiz-timeout/agent-input.json) to `scan_postiz_queue`. Keep the original timed schedule in `attempt` and the saved `postsListTool` result in `output`. Compare the [expected report](https://softwarebymiles.com/check-campaign-links/postiz-timeout/agent-result.json). Position 3 has a provider error. The full List Posts record also has a publication reference that the tool omits. See [limits and next checks](postiz-timeout.md). Never resend from this report.

## Check a proposed post

Pass [these complete fictional arguments](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight.json) to `scan_postiz_queue`. Keep `output` intact and place the [candidate](../examples/candidate.json) alongside it. The proposed time needs an explicit UTC offset. The default window spans seven days before and after. Make sure the saved list covers the full range on the same profile and service.

Read `warnings.repeat_queued_before` for A1 and A2. They use the same wording despite the new link, case and spacing. A4 belongs to another account. The [result](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/preflight-result.json) also has `unresolved` and `limitations`. An incomplete list can hide a match. Check the actual destination and original schedule before making a decision.

Set `repeat_days` to 1–90 to change the window. Omit `candidate` and keep `repeat_days` to look for this pattern in the queue itself. Exact matches still cover the entire list. [Window and time precision](calendar.md#check-one-post-before-scheduling).

## Try one post

Pass this object as the arguments to `audit_postiz_queue`. The timestamps are fictional. The saved copy lost the URL.

```json
{
  "as_of": "2026-12-17T18:15:00Z",
  "approved": [{
    "id": "r7", "provider": "x", "account": "a1", "at": "2026-12-19T13:00:00Z",
    "text": "Read more https://example.org/menu?utm_campaign=winter",
    "url": "https://example.org/menu?utm_campaign=winter"
  }],
  "response": {
    "posts": [{
      "id": "r7", "integration": {"id": "a1", "providerIdentifier": "x"},
      "publishDate": "2026-12-19T13:00:00Z", "state": "QUEUE", "content": "Read more"
    }]
  }
}
```

Expect `status: attention`, `ids_by_decision.hold: ["r7"]`, `expected_url_absent` and `retry_authorized: false`. A discrepancy is a successful check. A malformed input or a failed clock check returns a tool error. Read the report before acting. The [Bluesky example](../skills/check-campaign-links/references/receipts.json) should mark C01 observed, C02 different and C03 unresolved.

## What stays local

The four tools take the same object for their mode as the [command line](../skills/check-campaign-links/references/guide.md). Add `fresh_within_minutes` from 1 to 10080 for current work. Otherwise the findings describe the supplied time. Add `counts_only: true` to omit job IDs from the output.

Your host or model may receive and log tool arguments and results. Only supply redacted data you can share with that host. Do not include credentials, private customer text or signed URLs. For sensitive work, run the standalone checker in a trusted local environment. The server never starts a network listener and has no history or feedback tool.

Keep requests below 2 MiB. The server allows 4 KiB more for protocol fields. For a larger valid request up to 4 MiB it returns an error with the request ID. Beyond 4 MiB it closes the connection. Split work into independent groups without separating linked replies.

The stdio transport supports the `2026-07-28` request metadata format and the `2025-11-25` and `2025-06-18` handshakes. The only advertised capability is tools. No polling or background service is required.
