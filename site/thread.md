# How do I verify a Bluesky thread?

Hold retries. Check the root and immediate parent of every reply against the approved order. A matching opening post can hide a missing reply or an extra send. The number of IDs alone cannot tell you whether the thread is connected.

## Run an offline example

Review [verify_thread.py](https://softwarebymiles.com/check-campaign-links/bluesky-thread/verify_thread.py), its [source](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/skills/verify-bluesky-thread/verify_thread.py) and [SHA-256](https://softwarebymiles.com/check-campaign-links/bluesky-thread/verify_thread.py.sha256). Save the [fictional input](https://softwarebymiles.com/check-campaign-links/bluesky-thread/thread.json) beside the script. No post, upload or API key is needed. Use Python 3.10+.

```sh
python3 -I -B -S verify_thread.py --strict < thread.json
```

The [report](https://softwarebymiles.com/check-campaign-links/bluesky-thread/thread-result.json) flags two positions. Post 3 replies to 1 instead of 2. Post 4 changed the campaign parameter from winter to autumn under the same link label. Expect exit 1 for review or 2 for invalid input. With local MCP, pass the same object to `verify_bluesky_thread`.

## Check your own saved files

1. Keep the independent [plan](https://softwarebymiles.com/check-campaign-links/bluesky-thread/plan.json) with the account DID, time window, exact text and link targets in order.
2. Provide the [sender receipts](https://softwarebymiles.com/check-campaign-links/bluesky-thread/receipts.json) in planned order, preserving any extra send and marking unknown slots null. A scheduler job ID cannot replace a Bluesky AT URI.
3. Use a [saved getPosts response](https://softwarebymiles.com/check-campaign-links/bluesky-thread/readback.json) for those IDs. Set `observed_at` to the actual capture time. For current work add `--fresh-within` and the maximum age in minutes. Confirm that the response covers the intended account, records and period.

Match each reply to the first post as root and the previous post as parent, by both URI and CID. Check the underlying text link destinations in UTF-8 byte order. Missing evidence leaves delivery unresolved. The checker cannot see posts outside the supplied data, verify reach or authorize a retry.

[Manual check](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/skills/verify-bluesky-thread/SKILL.md) · [Input limits](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/bluesky-thread.md) · [Check a single post](https://softwarebymiles.com/check-campaign-links/bluesky-retry/index.md)
