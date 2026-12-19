# Check a Postiz timeout before retrying

A dropped connection after `posts:create` can hide a successful write. Keep the original request, any receipt and a later readback separate. Hold the entire batch and individual retries while the result is uncertain. [Postiz's video workflow](https://github.com/gitroomhq/postiz-content-skills/blob/70fcc011b65635c4d38f2a021a7adda8d2432409/skills/video-shorts/SKILL.md) calls for a list check after ECONNRESET.

## Run a fictional case

The [offline ZIP](https://softwarebymiles.com/check-campaign-links/postiz-timeout/postiz-timeout.zip) includes the script, both inputs, an agent read and expected reports. Check its [SHA-256](https://softwarebymiles.com/check-campaign-links/postiz-timeout/postiz-timeout.zip.sha256) and review the code before running. Or run the same case from the repository root with Python 3.10 or later.

```sh
python3 -I -B -S skills/reconcile-postiz-timeout/check_timeout.py --attempt examples/timeout-attempt.json --strict < examples/timeout-list.json
```

Expect exit 1 for review. The [five-channel example](https://softwarebymiles.com/check-campaign-links/postiz-timeout/) includes a queued record, a published state, an error with a release URL, two possible records on the same profile and one destination without a match. Exit 2 means invalid input. For a short list, an agent can follow the [manual checks](../skills/reconcile-postiz-timeout/SKILL.md).

## Bring your own evidence

1. Use a redacted copy of the original [timed schedule body](https://github.com/gitroomhq/postiz-agent/blob/407348cba610dc9b09f0e0f4f7ad27f89051b84e/src/commands/posts.ts#L49-L180). Keep `type: schedule`, `date` with an explicit offset and the original `posts` order. Each entry needs its own `integration.id` and a `value` list with `content`. Use distinct, consistent aliases. Remove credentials, signed links and personal details. Never derive the request from the list.
2. Use a later saved List Posts JSON response or `postiz posts:list` result. Verify workspace, customer filters, integrations, date range, completeness and capture time. Include any plausible shifted dates. For a saved `postsListTool` result add `--postiz-tool`. Its UTC times have only whole seconds and its output can omit publication references.
3. Replace the two paths in the command. For a current decision add `--as-of` with the actual snapshot timestamp and `--fresh-within` with your limit in minutes. A clock check cannot establish coverage or whether the snapshot followed the attempt. For MCP, use [scan_postiz_queue](mcp.md#review-a-timeout-after-postscreate).

Use the manual checks for instant sends, drafts, edits, repeated destinations or missing input. The command accepts up to 100 unique targets. Omit candidate, repeat and proximity options. It examines the supplied range without a time window.

## Read each position

- `post_number` starts at 1 in the request. `possible` requires the same integration ID and either a matching time or a match on the opening text. `same_wording` can ignore spacing, case and standalone web links. Check the actual links separately.
- Review `signals`, `limits`, `unresolved_rows` and each record's flags, even when no candidate matches. Conflicting IDs, recurring posts and incomplete text or time can change the interpretation. At most 250 records are shown across the report. Check `omitted_rows`. Use `--counts-only` to withhold record IDs.
- `provider_error` means the saved error field has a value. The flag cannot identify the cause or confirm a provider rejection. If it coexists with a release ID or URL, verify publication independently. A queued record says nothing about delivery. Check the original receipt and compare settings, media and replies separately. Never treat an empty list, a similar post or any result as permission to send.
