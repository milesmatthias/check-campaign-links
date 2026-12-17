# Audit scheduled posts from a CSV calendar and a Postiz export

Use this example when you already have a calendar and a redacted copy of the saved posts. It checks exact links, the intended profile, platform, time, state and text without uploading either file. It runs in a checkout of the repository’s main branch with Python 3.10+. The standalone v0.1.0 downloads use the [combined JSON input](../skills/check-campaign-links/references/guide.md).

## Try a week of posts

Run this from the repository root.

```sh
python3 examples/audit_calendar.py examples/approved.csv --as-of 2026-12-17T18:15:00Z < examples/postiz-list.json
```

The [original calendar](../examples/approved.csv) and [saved batch](../examples/postiz-list.json) have a different row order. The sample deliberately includes a comma, a multiline post, and a different time zone.

| ID | Decision | What changed |
| --- | --- | --- |
| P01 | Hold | The required menu URL is gone. |
| P02 | Hold | The saved post targets the tea profile. The approval named the coffee profile. |
| P03 | Match | Multiline text agrees. Both timestamps represent the same instant. |
| P04 | Hold | The gift card URL uses the fall campaign instead of winter. |

## Bring your own two files

Keep the files in an approved local environment outside the repository. Never submit real campaigns, credentials, signed links, personal data or raw authenticated exports. Use matching pseudonyms on both sides. The checker reads the two files and returns JSON without saving a combined copy.

1. Export the approved calendar as UTF-8 CSV. Use headers `id,account,provider,at,text,url,group`. The first five are required. `url` and `group` are optional. Supply `url` for every required destination. Quote text containing commas, quotes or line breaks. Preserve the actual approved whitespace.
2. Use the **saved post ID** returned by the scheduler for `id`, linked through the original scheduling record. If the post ID was not available at approval time, add only that ID to the independently approved row. The approved `account` is the intended integration ID. Never fill in that intended account by reading where the scheduler actually put the row. With no trustworthy mapping, leave it unresolved.
3. Keep the saved fields shown in the sample from an existing [Postiz list response](https://docs.postiz.com/public-api/posts/list). Keep exactly one top-level `posts` array. Each row needs `id`, `integration.id`, `integration.providerIdentifier`, `content`, `state` and `publishDate`. Optional `settings`, integration `name` and `picture` are ignored. Nonempty `error`, `note` or `releaseURL` values require a separate review and stop the comparison. Preserve that evidence.
4. Set `--as-of` to **when the saved snapshot was read**, with a time zone. Do not substitute the current time for an old export. Use a current independent approval. The combined input limit is 2 MiB, with up to 5,000 approved rows. Keep each field below the Python CSV reader’s field limit.

For a live decision, set a tolerance in minutes. With the following example, the command reports discrepancies or stale evidence using exit code 1. Invalid input exits 2.

```sh
python3 examples/audit_calendar.py "$CALENDAR_CSV" --as-of "$OBSERVED_AT" --strict --fresh-within 10 < "$REDACTED_QUEUE_JSON"
```

Read `ids_by_decision` before inspecting the overlapping reasons. `--counts-only` removes the ID lists. Missing or duplicate saved IDs need review. A changed account is a proposed hold. The script cannot change a post or confirm live delivery.

[Check Campaign Links](../README.md) · [What if a send already happened?](retry.md)
