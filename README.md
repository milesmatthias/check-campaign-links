# Check Campaign Links

**Did the scheduler save what you approved? Did a failed post go live anyway?**

Find duplicate scheduled posts in a saved Postiz queue, even without a calendar. Add your original approvals to catch a changed account, link or time. For a Bluesky send with a known post ID, compare the actual record with what you meant to publish. Get the IDs that need attention and the evidence behind each decision.

Runs offline with Python 3.10+ and the standard library. No account access, URL fetching, telemetry, posting or retries.

[Download the Python command](https://github.com/milesmatthias/check-campaign-links/releases/latest/download/check-campaign-links.pyz) · [Download the agent skill](https://github.com/milesmatthias/check-campaign-links/releases/latest/download/check-campaign-links.zip) · [Download the MCP bundle](https://github.com/milesmatthias/check-campaign-links/releases/latest/download/check-campaign-links.mcpb) · [Read the input guide](skills/check-campaign-links/references/guide.md)

[Inspect three worked examples](https://softwarebymiles.com/check-campaign-links/) · [Guide for agents](https://softwarebymiles.com/check-campaign-links/llms.txt) · [Machine-readable skill index](https://softwarebymiles.com/.well-known/agent-skills/index.json)

[Check a Postiz release without installing software](docs/agents.md#look-up-a-postiz-release). Look up a channel’s image alt text behavior or explain an empty webhook. Only public version information is needed.

## Why does the TikTok post ID look rounded or point to the wrong post?

One TikTok upload can yield multiple posts. In the original Content Posting API status, read the full `publicaly_available_post_id` array and preserve its decimal digits. The [worked example](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/) shows how three IDs can turn into the same JavaScript number. Postiz 2.30.0 can also save an inbox handoff as `PUBLISHED`. Check the creator’s receipt before any retry.

[Test your integration](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/tiktok-post-id-tests.zip) with [19 fictional responses](site/tiktok/cases.json). Review the [decoder](site/tiktok/read-status.mjs) and [test file](site/tiktok/read-status.test.mjs), then run `node --test read-status.test.mjs` from the unpacked folder in Node with JSON reviver source support. These standalone examples include `SEND_TO_USER_INBOX` and `PUBLISH_COMPLETE`. See [how to interpret the receipt](site/tiktok/index.md).

## Why does Postiz say a Bluesky post is too long at 297 characters?

For HTTP 400 `post is too long, please fix it`, check the exact request with the [Postiz Bluesky length skill](skills/check-postiz-bluesky-length/SKILL.md). One `&` between campaign tags can add four units to the scheduler’s count. Use the [browser counter](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/check/) for one redacted draft. [Compare three drafts](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/) or check a saved request from this checkout. The [standalone Python file](site/length/postiz_bluesky.py) also works by itself.

```sh
python3 -I -B -S site/length/postiz_bluesky.py < site/length/schedule.json
```

Expect exit 1. The first item counts as 301. The same text in a paragraph counts as 297. A one-word edit fits at 300 with the full destination. [Supported inputs](site/length/index.md) · [Postiz 2.30.0 source notes](docs/postiz-bluesky-length.md)

## Does Postiz send image alt text?

[Check the publishing worker and channel](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/) before relying on the description. For a single feed photo on 2.30.0, Pinterest takes up to 500 UTF-16 code units and Slack sets an empty field. Pinterest on 2.26.0 omits it. [Read the source notes](site/alt/index.md) or use [the version table](site/alt/coverage.json) offline. There’s no need to install the checker.

## Why does my Postiz webhook send an empty array?

Hold the retry. If the “empty body” was actually `[]`, the post may have succeeded. [Check the webhook lookup for your release](https://softwarebymiles.com/check-campaign-links/postiz-webhook/). Postiz 2.23.0 can mistake the platform ID for an internal ID. On 2.24.0 it also tries `releaseId` on the same channel. The webhook row omits that field.

A green **Send test** can still accompany a Discord HTTP 400. Check the receiver separately. [Use the standalone webhook skill](skills/diagnose-postiz-webhook/SKILL.md) with just the saved evidence. [Agent guide](site/webhook/index.md) · [18 releases with exact source lines](site/webhook/postiz-webhook.json)

## Postiz timed out. Should I retry the batch?

Hold the retry. If `posts:create` lost the response, compare the original scheduling request with a later list. Try five fictional channels from the [offline example ZIP](https://softwarebymiles.com/check-campaign-links/postiz-timeout/postiz-timeout.zip) or run this in the repository.

```sh
python3 -I -B -S skills/reconcile-postiz-timeout/check_timeout.py --attempt examples/timeout-attempt.json --strict < examples/timeout-list.json
```

One channel has an error **and** a publication reference. Another has two possible records. A third has no match. None of those results clears a retry. Exit 1 means review. See the [worked example](https://softwarebymiles.com/check-campaign-links/postiz-timeout/), [input guide](docs/postiz-timeout.md) or [timeout skill](skills/reconcile-postiz-timeout/SKILL.md).

## Did my Bluesky thread stay connected?

Four IDs can hide a broken thread. [See where the replies branch](https://softwarebymiles.com/check-campaign-links/bluesky-thread/) or try a fictional example from this checkout.

```sh
python3 -I -B -S campaign.py thread --strict < examples/bluesky-thread.json
```

Post 3 replies to 1 instead of 2. Post 4 uses a different campaign tag under the same label. Expect exit 1 for review. [Use your own saved files](docs/bluesky-thread.md), [give an agent the skill](skills/verify-bluesky-thread/SKILL.md) or call `verify_bluesky_thread` in local MCP.

## Did I already schedule this?

Before scheduling, check a proposed post against published and queued posts on the same profile. Try the [fictional proposal](examples/candidate.json) and [saved list](skills/check-campaign-links/references/postiz-tool.json) from a checkout.

```sh
python3 -I -B -S skills/audit-postiz-queue/audit_calendar.py --scan --postiz-tool --candidate examples/candidate.json --strict < skills/check-campaign-links/references/postiz-tool.json
```

A1 and A2 already use the wording, even though the proposal changes spacing, capitalization and a link. Exit 1 asks you to review them. The [single-file example](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/#before-scheduling) needs no install. To run it from a local MCP client, [pass the proposal and list together](docs/mcp.md#check-a-proposed-post).

## Check for duplicate posts with one saved Postiz list

If a skill directory omitted `audit_calendar.py`, [scan one saved queue](docs/calendar.md#what-if-the-skill-is-missing-audit_calendarpy) with `scan_queue.py`. It reads only standard input. You need the full checker for a calendar, proposed post or lost scheduling response.

Have a redacted `postiz posts:list` export or List Posts JSON? Start with the [single Python file](skills/audit-postiz-queue/audit_calendar.py). Review it and run the command below from the checkout. No CSV, API key or live account is needed.

```sh
python3 -I -B -S skills/audit-postiz-queue/audit_calendar.py --scan --strict < queue.json
```

The result groups IDs with identical queued text, simultaneous posts and possible prior publication on the same profile. Add `--repeat-days 7` for a second comparison that ignores case, spacing differences and stand-alone web links. Check the [worked example](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/) and [review limits](docs/calendar.md#scan-for-duplicate-scheduled-posts). Exit 1 asks for review. Exit 2 means invalid input. The scan cannot confirm delivery or authorize a retry.

If your calendar predates scheduling, keep it unchanged. [Use scheduling receipts](docs/calendar.md#use-scheduling-receipts) to connect approval IDs with Postiz IDs without guessing by text, timing or order.

## Check a saved Postiz agent result

If your agent has a saved `postsListTool` result, use the local MCP tool [`scan_postiz_queue`](docs/mcp.md#scan-a-saved-postiz-tool-result) or try this command from a checkout.

```sh
python3 -I -B -S campaign.py scan --strict < skills/check-campaign-links/references/postiz-tool.json
```

The [example](skills/check-campaign-links/references/postiz-tool.json) returns A1 and A2 for repeated copy and A2 and A3 for a shared time. Exit 1 means review them. Replace the example with a [redacted agent result](skills/check-campaign-links/references/guide.md#postiz-agent-result). Keep provider warnings. The checker needs no credentials or posting permissions.

**“Postiz instance answered integrationList in a format this connection does not know”?** Stock 2.26.2 omits `reconnectSuggested`. Its separate `postsListTool` also omits `note` and `integrationPicture`. [Check your version and the missing fields](docs/postiz-versions.md). If you have the saved posts result, try the [2.26.2 example](examples/postiz-2-26-2.json).

```sh
python3 -I -B -S campaign.py scan --postiz-version 2.26.2 --strict < examples/postiz-2-26-2.json
```

Expect exit 1, repeated posts q1 and q2 and a provider error on e3. Never fill in a missing warning or infer a version from the response. A [full List Posts export](docs/postiz-list.md#why-is-note-missing-from-postslisttool) works with the single-file scan above without `--postiz-tool`.

## Why is a scheduled post missing from my Postiz calendar?

Open the actual month before retrying. A date visible in the adjacent month can fall outside the calendar request. The [Postiz date checker](https://softwarebymiles.com/check-campaign-links/postiz-calendar/) calculates inclusive UTC limits from the local day and checks an earlier request for gaps. No campaign data needed. [Offline instructions](site/calendar/index.md).

## Why does Postiz show the same link on two dates?

A recurring post can show the same `releaseURL` under several `publishDate` values. Its `actualDate` is the original scheduled time. [Try two Mondays](docs/postiz-list.md) to see which duplicates need attention and why two published rows cannot prove two deliveries.

## Try it in 30 seconds

With the downloaded file, run `python3 check-campaign-links.pyz demo`. Or inspect the source and run it from a checkout.

```sh
git clone https://github.com/milesmatthias/check-campaign-links.git
cd check-campaign-links
python3 campaign.py demo
```

The demo uses five fictional scheduled posts and three separate Bluesky attempts. Here’s what the three attempts show.

| ID | Sender says | Evidence | What to do |
| --- | --- | --- | --- |
| C01 | Error | The intended record exists with the right link | Avoid a duplicate |
| C02 | Published | The visible text matches, but the URL says `utm_campaign=fall` instead of `winter` | Check the destination |
| C03 | Accepted | The supplied response has no record for this ID | Get a fresh record before deciding |

An absent record never authorizes a retry. The checker cannot tell who saw a post, whether a URL works or whether anyone clicked it.

## Audit scheduled posts from two files

Already have an approved CSV calendar and a Postiz export? The [Postiz queue skill](skills/audit-postiz-queue/SKILL.md) works directly from those two files. It catches a missing URL, a post queued to the wrong profile and a changed UTM tag even when rows arrive out of order. [Compare a second export](docs/calendar.md#recheck-a-fix) to see whether a correction changed another post. No combined JSON file needed.

```sh
python3 -I -B -S skills/audit-postiz-queue/audit_calendar.py --demo
```

You can also download the [calendar skill ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/audit-postiz-queue.zip). Verify it against the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/SHA256SUMS), extract it and run `python3 -I -B -S audit_calendar.py --demo` inside the extracted folder. For your own CSV, use the [two-file instructions](docs/calendar.md).

## Run an actual check

Start with an independently approved original. Join it to a redacted snapshot by **stable ID**. Do not infer IDs from order or reconstruct the approved destination from the result. Keep campaign files outside this repository.

| Command | Input | Result |
| --- | --- | --- |
| `queue` | [Approval and saved Postiz rows](skills/check-campaign-links/references/queue.json) | Check account, platform, time, state, plain text and exact URL. Compare a second snapshot after a correction. |
| `receipts` | [Approved destinations, attempt IDs and supplied Bluesky records](skills/check-campaign-links/references/receipts.json) | Match one structured text link, account and creation window. Optionally check copy and media kind. |

```sh
python3 campaign.py queue < skills/check-campaign-links/references/queue.json
python3 campaign.py receipts < skills/check-campaign-links/references/receipts.json
python3 campaign.py queue --counts-only < examples/queue-63.json
```

The [63-post example](examples/queue-report.json) includes 26 lost paragraph breaks and two missing links. The checker marks 28 holds. All fixtures are synthetic.

For current work, select a freshness limit suitable for your campaign. This example requires evidence from the last ten minutes.

```sh
python3 campaign.py queue --strict --fresh-within 10 < local/campaign.json
```

- Read `ids_by_decision` or `ids_by_result` for one outcome per ID. Reasons can overlap. `--counts-only` omits IDs.
- Exit **0** means a report was produced. Add `--strict` to exit **1** on any discrepancy or unresolved evidence. A failed clock check always exits **1**. Invalid input exits **2**.
- By default the comparison uses the timestamps in the input. `--fresh-within` also checks the current clock and rejects stale or future evidence. The bundled examples use fixed historical times.

Use the [field guide](skills/check-campaign-links/references/guide.md) for safe inputs, limits, grouped threads, rechecks and optional X link policy checks. Keep credentials, signed links and customer data out of inputs and issue reports.

## Use as a local MCP server

Connect your client to `python3 -I -B -S /absolute/path/check-campaign-links.pyz mcp`. The server exposes `scan_postiz_queue`, `audit_postiz_queue`, `check_bluesky_records` and `verify_bluesky_thread`. It accepts redacted JSON only. Your agent host may log what you share with it. [Copy the client configuration and try a one-post example](docs/mcp.md).

For public questions such as “Why did my Postiz webhook receive an empty array?”, [read the short guide](site/llms.txt) or [fetch it with GitMCP](docs/agents.md#read-the-guide-over-mcp). GitMCP is a third-party documentation service. Keep campaign data local.

## Give it to a publishing agent

[ChatGPT plugin ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links-plugin.zip) · [Release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/SHA256SUMS) · [Import instructions](docs/agents.md#chatgpt-web-and-portable-plugins) · [Privacy](PRIVACY.md) · [Help](SUPPORT.md)

Prefer the GitHub downloads for an unmodified copy. [See how to check a directory copy](docs/agents.md#if-you-found-this-in-a-directory).

[Choose an install route for Codex, Claude Code, GitHub Copilot CLI, Google Antigravity, OpenClaw or Gemini CLI](docs/agents.md). In recent Claude Code versions, use

```text
/plugin install check-campaign-links --marketplace milesmatthias/check-campaign-links
```

The [skill](skills/check-campaign-links/SKILL.md) includes its own scripts, examples and dated rules. With a [GitHub CLI that supports skills](https://cli.github.com/manual/gh_skill_preview), preview the tagged source before using it. The second command installs it into the current Codex project.

```sh
gh skill preview milesmatthias/check-campaign-links check-campaign-links@v0.9.0
gh skill install milesmatthias/check-campaign-links check-campaign-links@v0.9.0 --agent codex --scope project
```

> Use $check-campaign-links on the approved calendar and saved queue. Which IDs lost a link, changed accounts or need review? Don't change or resend anything.

## Did this check help again?

The command keeps no history by default. With [optional local history](skills/check-campaign-links/references/activity.md), see how many different campaigns you checked in the last 30 days and how many needed attention. Checking the same job again after a correction counts once. Nothing is sent. You can [voluntarily report a real check](https://github.com/milesmatthias/check-campaign-links/issues/new?template=campaign-check.yml) using fixed choices. Your GitHub account and answers will be public. Keep all campaign details private.

## Why did Postiz remove the link from my X post?

If an X thread fails with “One of the posts in this thread has no text or media”, check the saved replies. A reply containing only a URL can become empty when the scheduler strips links. Disabling URL shortening is a separate setting. Compare the approved destination with the saved text for that account, then check whether the parent already went live. [Diagnose missing links or an empty reply](docs/postiz.md).

## Can I retry a failed post?

A sender error alone is inconclusive. Look up the original attempt by its stable record ID first. On Bluesky, the link behind shortened text can still be correct. Check its underlying destination, including the campaign parameters. [Check the record before retrying](docs/retry.md).

[Contribute a reproducible case](CONTRIBUTING.md)

Independent open-source project. [MIT license](LICENSE).
