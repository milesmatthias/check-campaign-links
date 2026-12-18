# Audit scheduled posts from a CSV calendar and a Postiz export

Use this example when you already have a calendar and a redacted copy of the saved posts. It checks exact links, the intended profile, platform, time, state and text without uploading either file. Use Python 3.10+ with the standard library. The `audit-postiz-queue` skill reads the two files directly. The [portable plugin](agents.md#chatgpt-web-and-portable-plugins) includes both skills. The `queue` command and local MCP tool take [combined JSON](../skills/check-campaign-links/references/guide.md).

## Use the calendar skill

Download the [calendar skill ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.3.0/audit-postiz-queue.zip), verify its SHA-256 against the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.3.0/SHA256SUMS) and extract it into a new directory. Review the [instructions](../skills/audit-postiz-queue/SKILL.md) and [one Python file](../skills/audit-postiz-queue/audit_calendar.py). Both live at the top of the skill directory. Even if you have only the Python file, `python3 -I -B -S audit_calendar.py --demo` runs the same four fictional rows locally. If you have only the instructions, the check cannot run.

With a recent [GitHub CLI](https://cli.github.com/manual/gh_skill_preview), preview the skill first. The second command installs it for the current Codex project.

```sh
gh skill preview milesmatthias/check-campaign-links audit-postiz-queue
gh skill install milesmatthias/check-campaign-links audit-postiz-queue --agent codex --scope project
```

For a fixed version, append `@COMMIT_SHA` to the skill name in both commands, using the full commit ID you reviewed. Alternatively copy the complete [skill folder](https://github.com/milesmatthias/check-campaign-links/tree/main/skills/audit-postiz-queue) to a host that supports Agent Skills. No plugin or scheduler credentials are needed.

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

## Recheck a fix

Keep the independently approved CSV unchanged. Supply both saved exports and their actual observation times. Use the same post IDs across all three inputs. The command below runs from the calendar skill directory.

```sh
python3 -I -B -S audit_calendar.py "$CALENDAR_CSV" --as-of "$NEW_TIME" \
  --previous "$OLDER_QUEUE_JSON" --previous-as-of "$OLD_TIME" --strict < "$NEW_QUEUE_JSON"
```

Read `recheck.changes`. If P02 moved to the correct profile but P03's scheduled time slipped, P02 appears under `no_longer_flagged` and P03 under `newly_flagged`. Check each new reason and any unassigned rows. A change cannot establish who caused it. The older timestamp must precede the newer one. A live check can apply `--fresh-within` to the newer snapshot. The three inputs together must fit in 2 MiB.

This command saves no history. Rechecking a correction is part of the same campaign. A new campaign on a later day can be a return. An operator can choose to [report a check on GitHub](https://github.com/milesmatthias/check-campaign-links/issues/new?template=campaign-check.yml) using fixed choices. The answers and account will be public. Keep all campaign data private.

[Check Campaign Links](../README.md) · [What if a send already happened?](retry.md)
