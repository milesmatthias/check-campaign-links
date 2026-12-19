# My agent saw a publishing error. Should it retry?

**Hold the retry until you can establish the outcome of the original attempt.** A sender error can coexist with a published post. [Buffer documented this behavior](https://status.buffer.com/incidents/01JAVBJ182RAX73DFSZG91BH46). Sending a second copy can duplicate the first one.

For a sequence of replies, [verify each parent and the common root](bluesky-thread.md). The single-post check cannot determine whether replies were attached correctly.

Keep the independent approval and the exact platform record ID for each attempt. With no ID or conflicting IDs, report the evidence gap. Do not bind to the first similar post in a feed.

[Run the three Bluesky cases with a known result](https://softwarebymiles.com/check-campaign-links/bluesky-retry/). The example includes the sender error, a changed underlying UTM tag and an absent record.

If you lost the response to a timed Postiz batch, [compare the saved request with a later list](postiz-timeout.md) before retrying any destination.

## Check a Bluesky record offline

Use a redacted copy of an existing [getPosts response](https://github.com/bluesky-social/atproto/blob/main/packages/bsky/src/api/app/bsky/feed/getPosts.ts). Keep the approved account DID, post URI, expected time window and exact destination. The [sample](../skills/check-campaign-links/references/receipts.json) uses three invented attempts.

```sh
python3 campaign.py receipts < skills/check-campaign-links/references/receipts.json
```

| Outcome | What the agent can say |
| --- | --- |
| `observed` | The specified fields match a supplied record at the time of the check. Retain the evidence and avoid a duplicate. |
| `different` | A supplied account reference, exact destination or requested text conflicts with approval. Inspect the discrepancy. |
| `unresolved` | Fresh, unambiguous evidence is missing. Check the known ID or escalate the uncertainty. |

The top-level `retry_authorized` field is always false. Stale snapshots, conflicting IDs and unconfirmed authors cannot count as matches.

## Why is the visible link shorter?

A Bluesky [rich-text facet](https://bsky.network/docs/about-bluesky-content/post-richtext/) stores the destination separately from its label. Byte offsets refer to UTF-8, so an emoji can change where the link begins. The command validates the ranges and compares the structured URL, including every campaign parameter, with your independent original.

Only one structured text link per record is supported. A preview card alone cannot establish a text link. Records can be edited or deleted between observations. The creation time is supplied by the author. It cannot establish when a post reached an audience.

[Check Campaign Links](../README.md) · [Input guide](../skills/check-campaign-links/references/guide.md)
