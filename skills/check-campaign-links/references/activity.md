# Know when you used it again

Checks run offline. By default, the command keeps no history. To track how often you actually use the check, choose a private directory and a short local label for each real campaign. One history should belong to one operator. Use the same label across posts, rechecks and delivery checks for that campaign. Never use a customer name, secret or URL in a command. Run this only on a machine where you control the files and shell history.

From this skill directory, use the real input you prepared with the [field guide](guide.md). With the single-file download, substitute `python3 check-campaign-links.pyz` for `python3 scripts/campaign_cli.py`.

```sh
python3 scripts/campaign_cli.py queue --strict --fresh-within 10 \
  --history "$HOME/.campaign-checks" --campaign b001 < approved-and-saved.json
python3 scripts/campaign_cli.py activity --history "$HOME/.campaign-checks"
```

Use `receipts` in place of `queue` for a [Bluesky record check](guide.md). A strict check can exit 1 and still record an important finding. The optional history result never changes the audit decision. On an error, review the audit first.

## What counts as a return?

The report uses today and the preceding 29 UTC dates on the local clock. It counts each campaign at its first eligible check. Two different campaigns first checked on two different dates qualify. For example,

| Event | Campaigns | Days | Return |
| --- | --- | --- | --- |
| Monday, check b001 | 1 | 1 | No |
| Tuesday, check b001 again after a fix | 1 | 1 | No |
| Tuesday, check b002 with different job IDs | 2 | 2 | Yes |

The report also counts first checks that needed attention. A flag alone cannot tell whether someone changed a decision.

- Use a stable, distinct key of up to 64 letters, digits, hyphens or underscores. Never rename an old campaign to count it again. Never record tests. Wrong keys, reused IDs, a shared directory or a bad clock can distort the result.
- Recording requires `--fresh-within` for a present-time check. No demo, invalid input, stale snapshot, passed schedule or recognized example approval qualifies. The history field shows `recorded`, `already_counted`, `overlapping_ids`, `skipped_time`, `skipped_example` or `unavailable`.
- Repeated keys and overlapping job IDs within the same check type are skipped, even outside the reporting window. Rechecks may add new job fingerprints to prevent later double counting. An excluded key stays excluded across queue and delivery checks. Reused aliases and copies of example text can undercount real work. Renamed or changed samples may evade detection. Use stable, unique aliases across campaigns.
- The command creates a private directory if needed. On Unix the folder must belong to you, with no group or other access. Use a local drive, never a shared location or untrusted database. If the directory is unavailable or Python lacks SQLite, the check still works.
- The folder holds a SQLite file with a random local key, keyed fingerprints of campaign labels and job IDs, first-check dates and an attention bit. It contains no raw IDs, text, links, accounts or device identifier. Anyone with the file could test guesses against the fingerprints. Keep it private. Records remain until you remove the dedicated directory, which resets the history.

## Trying examples

Leave history off for exercises. The checker skips known examples, including the two menu posts from the missing-reply guide. If you change the copy or destination, a synthetic check may look real. Use a separate empty directory for any history tests. Version 0.2.0 could count some guide examples with updated timestamps. Existing history stays on your machine. Switch directories for a clean start if needed.

## Optional feedback

The authors cannot observe local runs. If you want to help, you can [share a milestone](https://github.com/milesmatthias/check-campaign-links/issues/new?template=campaign-check.yml) with or without local history. GitHub will publicly display your account, submission date and choices. Skip it if you prefer. Never submit an export, the history file, customer data or logs.

To prepare a link locally, run

```sh
python3 scripts/campaign_cli.py activity --history "$HOME/.campaign-checks" --draft
```

The link is identical for everyone. The suggested choice is shown only on your machine. No dates, IDs, counts or campaign details go in the link. Nothing opens or sends. Opening it connects to GitHub. Select the appropriate milestone yourself. Report a return only if it was genuinely different work. An agent needs the operator's explicit approval for any public submission.
