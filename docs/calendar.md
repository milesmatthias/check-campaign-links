# Check a Postiz queue for duplicate posts and compare approvals

Start with a redacted list. For a stronger check, add the independently approved calendar. It checks exact links, the intended profile, platform, time, state and text without uploading either file. Use Python 3.10+ with the standard library. The `audit-postiz-queue` skill reads the two files directly. The [portable plugin](agents.md#chatgpt-web-and-portable-plugins) includes both skills. The `queue` command and local MCP tool take [combined JSON](../skills/check-campaign-links/references/guide.md).

## Use the calendar skill

Download the [calendar skill ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.5.0/audit-postiz-queue.zip), verify its SHA-256 against the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.5.0/SHA256SUMS) and extract it into a new directory. Review the [instructions](../skills/audit-postiz-queue/SKILL.md) and [one Python file](../skills/audit-postiz-queue/audit_calendar.py). Both live at the top of the skill directory. Even if you have only the Python file, `python3 -I -B -S audit_calendar.py --demo` runs the same four fictional rows locally. If you have only the instructions, the check cannot run.

With a recent [GitHub CLI](https://cli.github.com/manual/gh_skill_preview), preview the skill first. The second command installs it for the current Codex project.

```sh
gh skill preview milesmatthias/check-campaign-links audit-postiz-queue
gh skill install milesmatthias/check-campaign-links audit-postiz-queue --agent codex --scope project
```

For a fixed version, append `@COMMIT_SHA` to the skill name in both commands, using the full commit ID you reviewed. Alternatively copy the complete [skill folder](https://github.com/milesmatthias/check-campaign-links/tree/main/skills/audit-postiz-queue) to a host that supports Agent Skills. No plugin or scheduler credentials are needed.

## Scan for duplicate scheduled posts

From the extracted skill folder, start with a redacted List Posts response or saved `postiz posts:list` output. You can leave its standard heading in place. No approval, setup or credentials are required to scan an existing file. Review the [example and standalone file](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/).

```sh
python3 -I -B -S audit_calendar.py --scan --strict < queue.json
```

- `groups.repeated_queued_text` identifies distinct queued IDs with the same text on the same provider and account. `same_time` compares UTC instants independently of text. For an optional spacing rule add `--within-minutes 60`. This flags neighboring gaps under 60 minutes. It does not treat an hour as a provider limit.
- `possible_prior_publication` groups queued IDs with other IDs showing a published state or release reference and the same text. The publication can be intentional. Check the original provider records before acting. Never retry, merge or delete on this basis.
- Check `excluded_from_comparison` for recurring posts and ambiguous IDs. Review the date range. An empty queue needs investigation. The list can omit replies, and copy edits and media differences are outside this scan.
- A scan without `--as-of` has no observation time. It cannot detect an overdue send. For live decisions, include the actual snapshot time and `--fresh-within MINUTES`. Exit 1 asks for attention with `--strict` or a failed time check. Exit 2 indicates invalid input. Add `--counts-only` to omit IDs.

## Use scheduling receipts

The approved calendar can predate Postiz IDs. Leave each original approval ID in `id`. Keep the pair linking that approval to the [postId returned at scheduling](https://docs.postiz.com/public-api/posts/create) in a separate local CSV. Here is a fictional receipt file.

```csv
approval_id,post_id
news_intro,P01
news_reply,P02
```

Use a pair only if the scheduling log ties that response to the specific approval. Leave rows with no reliable mapping out of the receipt file. A many-to-one or one-to-many mapping, a duplicate pair or an unknown approval is rejected. Resolve competing receipts separately. Never infer a mapping from the order of a batch, profile, timing or text. Always use the intended account from the approval.

```sh
python3 -I -B -S audit_calendar.py approved.csv --id-map receipts.csv --postiz-list --as-of "$OBSERVED_AT" --strict < queue.json
```

The results use **approval IDs**. `missing_scheduling_receipt` means no trusted mapping. `missing_saved_id` means a mapped post is absent in the supplied list. A saved reply with empty content is different. Related approvals can be held together. The checker cannot verify actual thread membership. Use the same map for a recheck only when the mapping remains valid.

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
2. Use the verified saved post ID in `id` or [provide the scheduling receipts](#use-scheduling-receipts). Never fill in an intended account from the saved row.
3. Keep the saved fields shown in the sample from an existing [Postiz list response](https://docs.postiz.com/public-api/posts/list). Keep exactly one top-level `posts` array. Each row needs `id`, `integration.id`, `integration.providerIdentifier`, `content`, `state` and `publishDate`. Optional `settings`, integration `name` and `picture` are ignored. Nonempty `error`, `note` or `releaseURL` values require a separate review and stop the comparison. Preserve that evidence.
4. Set `--as-of` to **when the saved snapshot was read**, with a time zone. Do not substitute the current time for an old export. Use a current independent approval. The combined input limit is 2 MiB, with up to 5,000 approved rows. Keep each field below the Python CSV reader’s field limit.

For a live decision, set a tolerance in minutes. With the following example, the command reports discrepancies or stale evidence using exit code 1. Invalid input exits 2.

```sh
python3 examples/audit_calendar.py "$CALENDAR_CSV" --as-of "$OBSERVED_AT" --strict --fresh-within 10 < "$REDACTED_QUEUE_JSON"
```

Read `ids_by_decision` before inspecting the overlapping reasons. `--counts-only` removes the ID lists. Missing or duplicate saved IDs need review. A changed account is a proposed hold. The script cannot change a post or confirm live delivery.

## Use a saved postsListTool result

When a publishing agent has already saved [this form of Postiz output](../skills/check-campaign-links/references/postiz-tool.json), use `--postiz-tool`. Keep the `output` wrapper or just the inner object with `posts`. This is the only input mode that treats the tool’s exact suffix-free timestamps as UTC. [How to redact the tool result](../skills/check-campaign-links/references/guide.md#postiz-agent-result).

```sh
python3 -I -B -S skills/audit-postiz-queue/audit_calendar.py --scan --postiz-tool --strict < saved.json
```

For an approved CSV use `--postiz-tool` in place of `--postiz-list`. Keep both snapshots in the same format for a recheck. The tool omits fractional seconds. A gap that appears exactly at the limit returns `gap_precision_unknown`. A subsecond approval returns `time_precision_unverified`. Compare a full export to resolve either case. A matching time means the displayed seconds agree. If your agent uses MCP, it can [scan the saved result](mcp.md#scan-a-saved-postiz-tool-result) without a shell or direct access to Postiz.

## Use an existing Postiz list locally

Use `--postiz-list` when you have a saved Postiz list instead of a prepared export.

With a redacted copy of the public list response or saved `postiz posts:list` output, use this from the calendar skill directory. Keep the headings, IDs and timestamps intact. The tool never contacts a scheduler.

```sh
python3 -I -B -S audit_calendar.py "$CALENDAR_CSV" --as-of "$OBSERVED_AT" --postiz-list --strict < "$SAVED_LIST"
```

The [Postiz agent CLI](https://github.com/gitroomhq/postiz-agent/blob/1a6b7c2525dfb1c8e662c87d4aaeb1d63f0d6e82/src/commands/posts.ts#L153-L179) prints a heading before the JSON. This mode accepts exactly that heading or bare JSON. Keep only the list output, without shell prompts, logs or other commands. The same flag applies to both snapshots on a recheck. Unknown fields and duplicate JSON keys stop the comparison.

- The [list query](https://github.com/gitroomhq/postiz-app/blob/ed3eeb6df2054dbc9697b2a525967553b471f31b/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L225-L352) selects top-level posts and can expand one recurring ID into several occurrences. A missing reply means the list cannot verify it. Never infer that the reply was lost, blank or safe to resend. Supply the original grouped approval and separate saved evidence for replies.
- The checker ignores scheduling metadata such as tags and creation method. Only the independently approved CSV can establish which posts belong together. It flags notes, errors, recurring posts, publication references and published states for review. An earlier publication signal can require review even when a later list omits it.
- A nonzero `saved_rows_outside_approval_list` covers extra rows from the selected date range. `other_ids_with_provider_flags` counts distinct extra IDs with a provider or recurrence signal. Never cancel other campaigns based on either count.
- `possible_publication_under_other_id` means an unassigned row showing publication in either list matches the approved account, platform, instant and exact text. Keep the IDs separate and obtain an independent record. This can be an intentional repeat. Differences in time or copy can hide true duplicates.

## Recheck a fix

Keep the independently approved CSV unchanged. Supply both saved exports and their actual observation times. Use the same post IDs across all three inputs. The command below runs from the calendar skill directory.

```sh
python3 -I -B -S audit_calendar.py "$CALENDAR_CSV" --as-of "$NEW_TIME" \
  --previous "$OLDER_QUEUE_JSON" --previous-as-of "$OLD_TIME" --strict < "$NEW_QUEUE_JSON"
```

Read `recheck.changes`. If P02 moved to the correct profile but P03's scheduled time slipped, P02 appears under `no_longer_flagged` and P03 under `newly_flagged`. Check each new reason and any unassigned rows. A change cannot establish who caused it. The older timestamp must precede the newer one. A live check can apply `--fresh-within` to the newer snapshot. All inputs together, including any mapping, must fit in 2 MiB.

This command saves no history. Rechecking a correction is part of the same campaign. A new campaign on a later day can be a return. An operator can choose to [report a check on GitHub](https://github.com/milesmatthias/check-campaign-links/issues/new?template=campaign-check.yml) using fixed choices. The answers and account will be public. Keep all campaign data private.

[Check Campaign Links](../README.md) · [What if a send already happened?](retry.md)
