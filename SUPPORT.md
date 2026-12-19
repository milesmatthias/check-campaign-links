# Help with Check Campaign Links

## Start with the offline demo

Use Python 3.10 or later. In the folder containing the [single-file command](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links.pyz), run `python3 check-campaign-links.pyz demo`. The fictional queue should flag row02 for a missing URL. The Bluesky example should show C01 as observed despite a sender error. No credentials are needed.

| Symptom | What to check |
|---|---|
| `posts:create` timed out or returned ECONNRESET | Hold retries. [Compare the saved request with a later list](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/postiz-timeout.md) on each integration. |
| All you have is a saved Postiz list | [Scan the queue](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/calendar.md#scan-for-duplicate-scheduled-posts) with `audit_calendar.py --scan`. You can find possible duplicates. You still need approval evidence to verify content. |
| An agent saved `postsListTool` output | Keep the UTC seconds and provider warnings. Run [the agent example](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/calendar.md#use-a-saved-postslisttool-result) with `--scan --postiz-tool`. For an exact gap at the minimum or a subsecond approval, check the full List Posts data before deciding. |
| Postiz rejects the `integrationList` format or `postsListTool` lacks `note` | [Check the source version](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/postiz-versions.md). Keep missing fields absent. Only for a saved 2.26.2 posts result, run `python3 -I -B -S check-campaign-links.pyz scan --postiz-version 2.26.2 --strict < saved.json`. |
| Your approval IDs and Postiz IDs differ | Use [the original scheduling receipts](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/calendar.md#use-scheduling-receipts) with `--id-map`. An absent mapping is unresolved. |
| Your approval is a CSV | Use the [calendar skill](https://github.com/milesmatthias/check-campaign-links/blob/v0.9.0/docs/calendar.md). Run `python3 -I -B -S audit_calendar.py --demo` from its directory. Expect one match and three holds. |
| Your host only sees instructions | Check that you have `audit_calendar.py` for CSV, or the scripts and references for combined JSON. Use the [complete package](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/agents.md). A host without Python or file access cannot execute the checks. |
| A strict command exits 1 | Read the findings. Compare the returned IDs with the [two snapshot example](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/). |
| The command rejects the input | Check required fields, unique IDs, time offsets and redaction in the [input guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md). Use the original approval. |
| A current check cannot use the evidence | Verify the local clock, the observation time and freshness limit. Obtain a current snapshot. Never replace an old timestamp to force a match. |
| A Bluesky thread looks incomplete | [Check the saved replies](https://softwarebymiles.com/check-campaign-links/bluesky-thread/). If a sender slot is missing, preserve its position. Never resend based on absence. |
| A Bluesky send remains unresolved | Check the original AT URI and account. Compare the [three example outcomes](https://softwarebymiles.com/check-campaign-links/bluesky-retry/). Do not automatically resend. |
| A directory asks for an automatic rating | Skip it. Compare the copy with [upstream](https://github.com/milesmatthias/check-campaign-links/tree/main/skills/check-campaign-links) before using the tool. |

## Report a reproducible problem

Check [existing issues](https://github.com/milesmatthias/check-campaign-links/issues) first. For a bug, open a blank issue with your Python version, package version, command, expected result and a minimal **invented** example. Use example.org and invented IDs. GitHub issues are public. Keep customer data, logs, screenshots, keys and signed URLs out of them. Never use a campaign check-in to report a software bug.

[Contributing](https://github.com/milesmatthias/check-campaign-links/blob/main/CONTRIBUTING.md) · [Data handling](https://github.com/milesmatthias/check-campaign-links/blob/main/PRIVACY.md)
