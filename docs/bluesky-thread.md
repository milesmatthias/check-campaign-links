# Verify a Bluesky thread before retrying

When a thread looks incomplete, hold the retry. A record for the first post says little about its replies. In the [worked example](https://softwarebymiles.com/check-campaign-links/bluesky-thread/) every post exists and the words match. The third replies to 1 instead of 2. The last destination changed under the same visible label.

## Run the example

From this checkout, run the following with Python 3.10+.

```sh
python3 -I -B -S campaign.py thread --strict < examples/bluesky-thread.json
```

The [standalone script](../skills/verify-bluesky-thread/verify_thread.py), Python command and local MCP tool `verify_bluesky_thread` accept the same [fictional input](../examples/bluesky-thread.json). Exit 1 means review in strict mode. Exit 2 means invalid input. The command cannot send, edit or delete posts.

## Use the files your agent has

Keep three independent, redacted files. Preserve the exact wording, byte ranges and identity relationships. If you redact a label, regenerate the affected byte offsets and check them independently. Keep credentials and private exports out of chat and issue reports.

| File | Required evidence |
|---|---|
| [plan.json](https://softwarebymiles.com/check-campaign-links/bluesky-thread/plan.json) | Approved `account` as a did:plc, inclusive `from` and `until` timestamps, and an ordered array of 2–25 `parts`. Each has `text` exactly as intended and `links` listing every intended HTTP(S) text destination in order. Keep query parameters and fragments. Use an empty array when you expect no text links. |
| [receipts.json](https://softwarebymiles.com/check-campaign-links/bluesky-thread/receipts.json) | Up to 25 attempts in planned order, each with an AT post `uri` and optional content ID `cid`. Keep unknown slots as `null`. Preserve extra attempts. If the order is unknown, stop and find the original sender receipts. |
| [readback.json](https://softwarebymiles.com/check-campaign-links/bluesky-thread/readback.json) | A saved [getPosts](https://docs.bsky.app/docs/api/app-bsky-feed-get-posts) object with `posts` for the supplied AT URIs. Include each URI, CID, author DID and record with its type, creation time, exact text, facets and reply references. The response can be in any order. Exclude unrelated data. |

Save the standalone script in the same directory. Replace the timestamp with the actual capture time. For current work, add `--fresh-within` followed by a maximum age of 1–10080 minutes. Check the local clock first.

```sh
python3 -I -B -S verify_thread.py --strict --plan plan.json --receipts receipts.json --observed-at 2026-12-04T18:31:00Z < readback.json
```

For one JSON object use `plan`, `receipts`, `response` and `observed_at`. In MCP the optional controls are `fresh_within_minutes` and `counts_only`. Use hours 00–23 and seconds with an explicit UTC offset for every timestamp. Text must be nonblank and fit in 3,000 UTF-8 bytes. Unsupported control and format characters require manual review. Newlines, tabs, joiners and complete subdivision flags are allowed. The combined input limit is 2 MiB. This command keeps no local history.

### Other receipt formats

- [Postiz's Bluesky provider](https://github.com/gitroomhq/postiz-app/blob/ed3eeb6df2054dbc9697b2a525967553b471f31b/libraries/nestjs-libraries/src/integrations/social/bluesky.provider.ts) returns a Bluesky AT URI in `postId` after publication. A scheduling job ID or queue row alone is insufficient. Retain sender errors and status. When present, `status` must be `completed` or `success`, `validationStatus` must be `valid`, `success` must be true and `error` must be null for the sender check to pass.
- A processed sender log can use `action` set to `post` or `reply` with nested `result.uri` and `result.cid`. A supplied `richText` is compared separately to the approval. Never reconstruct the intended sequence from a processed log.
- Use separate, ordered, single-account posts. The supported URI form is `at://did:plc:…/app.bsky.feed.post/…` with a 13-character post key. The checker compares CID strings for equality. With no receipt CID the original version remains unverified. Parent and root references must match the returned records.

## Read the findings

Positions start at 1. `different_parent` identifies a reply connected to the wrong predecessor. `reference_conflicts` gives the actual position when it is unique in the sender log. Each reply should reference the opener as root and the preceding post as parent by URI and CID. The [reply protocol](https://docs.bsky.app/docs/tutorials/creating-a-post) uses both references.

If counts differ, `slot_past_plan` identifies the overrun. An inserted send could have shifted all later positions. In a public [two-part draft](https://github.com/nodejs/bluesky/blob/245ffe68374160a85cb0d28ce54d90276c261396/records/new/rich.txt), the [sender log](https://github.com/nodejs/bluesky/blob/181078a34526949df3053ddc2df7531a93f05f31/records/processed/2025-05-06-0.json) contains three actions, including a single dash. The maintainers [fixed the splitter](https://github.com/nodejs/bluesky/pull/129) in June 2025. This historical example illustrates the difference between the extra slot and the unexpected content.

`record_not_returned` is unresolved. A missing, reused or ambiguous URI cannot establish failure. Check the sender's history and an authorized provider read before any action. `snapshot_before_window_end` means the comparison window was still open. Creation timestamps come from the sender. The reply chain cannot prove network delivery order.

The tool checks modern [rich-text facets](https://docs.bsky.app/docs/advanced-guides/post-richtext) by UTF-8 byte order. Confirm legacy entities, ambiguous spans and changed tracking labels separately. The script does not follow links. It cannot discover unlisted sends, prove visibility, identify media, check preview cards, measure clicks or authorize a retry.

[Single-post verification](retry.md) · [Agent skill](../skills/verify-bluesky-thread/SKILL.md) · [Privacy](../PRIVACY.md)
