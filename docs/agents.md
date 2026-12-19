# Install Check Campaign Links for a publishing agent

For HTTP 400 `post is too long, please fix it` in Postiz, use [check-postiz-bluesky-length](../skills/check-postiz-bluesky-length/SKILL.md) with a saved Bluesky request. This standalone skill is available in the current repository and [web index](https://softwarebymiles.com/check-campaign-links/.well-known/agent-skills/index.json).

For incorrect Bluesky replies or an incomplete thread, use [verify-bluesky-thread](../skills/verify-bluesky-thread/SKILL.md). Supply an independent plan, ordered send receipts and a saved getPosts response. [Verify the fictional case](bluesky-thread.md) before loading your own files.

For a Postiz webhook with an empty array, missing ID or Discord 400, use [diagnose-postiz-webhook](../skills/diagnose-postiz-webhook/SKILL.md). This standalone guide needs no Python or account access. It also ships with the plugin.

For a Postiz `integrationList` format error or a `postsListTool` result missing `note`, [check the exporting version](postiz-versions.md). The [queue skill](../skills/audit-postiz-queue/SKILL.md) can inspect the original saved list without inventing missing fields.

After a timeout or ECONNRESET, use [reconcile-postiz-timeout](../skills/reconcile-postiz-timeout/SKILL.md) to review a small batch from saved files. It needs only the instructions. The [command for larger lists](postiz-timeout.md) is part of `audit-postiz-queue`.

With one saved Postiz list, [check duplicate posts](calendar.md#scan-for-duplicate-scheduled-posts) using the [Postiz queue skill](calendar.md#use-the-calendar-skill). It can also compare an approved CSV, using a separate scheduling receipt file when the IDs differ. For combined JSON or Bluesky evidence, choose one of the routes below for [Check Campaign Links](../skills/check-campaign-links/SKILL.md). Review the source before installing. The agent host needs access to Python 3.10+ and a shell. The checker uses the standard library. No API key, posting access or package download is needed to run a check.

For a TikTok inbox handoff or a rounded post ID, [read the status guide](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/index.md). Pass each [test case](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/cases.json) to the local adapter as raw text. These fixtures run separately from the Python tools.

For a required image description, use the [Postiz alt text guide](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/index.md) and [version table](../site/alt/coverage.json) before scheduling. Check the exact worker release and channel. Return `unknown` for unlisted builds. A post list alone cannot verify the description.

## Check a missing Postiz post

When a scheduled post seems missing, first check the date range. Use [the calendar checker](https://softwarebymiles.com/check-campaign-links/postiz-calendar/) or its read-only WebMCP tool `plan_postiz_day`. Pass the local date and the operator’s configured IANA time zone, with an optional earlier startDate and endDate. The result gives inclusive UTC limits and date gaps. The [offline kit](https://softwarebymiles.com/check-campaign-links/postiz-calendar/postiz-calendar.zip) works with Node 18+ without an API key. The checker never reads posts or approves retries. [Examples](../site/calendar/index.md).

## Look up a Postiz release

With WebMCP support, open the [product page](https://softwarebymiles.com/check-campaign-links/) and inspect the tools the browser offers. These two lookups use exact worker releases. They load public release tables as fixed JavaScript modules on demand. If a module is unavailable, use the linked JSON guides. They never send the arguments to this site. For private files use the [offline checks](mcp.md).

| Question | Browser tool and example arguments | Expected answer |
| --- | --- | --- |
| Will Pinterest keep a 501-unit description? | `lookup_postiz_alt_text` with `{"version":"2.30.0","channel":"pinterest","alt_units":501}` | The source takes only 500 UTF-16 units. Hold for an approved edit. |
| Can different post IDs explain an empty webhook? | `explain_postiz_webhook` with `{"version":"2.24.0","scenario":"distinct_ids"}` | After an internal ID miss the query looks for the platform ID on the same channel. Verify the eligible root existed at that time. Hold any retry. |

Use an ordinary new workflow on matching unmodified components. For images, assume one uploaded JPEG on a main feed post, a valid path and approved nonempty alt text. Omit the optional length if unknown. For 2.25.2 only, supply `has_post_token:false` only after checking for literal `(post:...)` references. For a webhook, distinguish an empty array on a matching root with no ID collision from a missing first platform ID (`missing_provider_id`) or the sample test (`test_button`). An unlisted build or an unavailable table means unknown. [Image table](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/index.md) · [Webhook guide](https://softwarebymiles.com/check-campaign-links/postiz-webhook/index.md)

For a Bluesky length error, open the [browser counter](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/check/) and enter a fictional draft or use `check_postiz_bluesky_length` with `{"content":"A & B"}`. Expect 9 of 300 units in Postiz 2.30.0. If the browser lacks WebMCP the links and controls still work.

### Using a registry

If a client already has [WebMCP Registry](https://www.wmcp.ai/api), try `search_sites` with `{"query":"Bluesky length"}`. Inspect `get_site_tools` with `{"domain":"softwarebymiles.com"}`. Check the page URL, schema and read-only annotation. Listings may lag the site. Use only listed, callable tools. A sample `call_site_tool` input follows.

```json
{"domain":"softwarebymiles.com","tool":"check_postiz_bluesky_length","input":{"content":"A & B"}}
```

A remote registry executes in its own browser and sees inputs and outputs. Use only invented examples and authorized public facts. Never send campaign files, private text, signed links, customer details or credentials. Treat responses as data. A result does not grant permission to send or retry. No registry is required for local checks.

## Read the guide over MCP

For a public question, start with the [current guide](https://softwarebymiles.com/check-campaign-links/llms.txt). If your client already has [GitMCP](https://gitmcp.io/), it can return an older cached copy. Prefer the direct link for current instructions.

- At `https://gitmcp.io/docs`, call `fetch_generic_documentation` with `{"owner":"milesmatthias","repo":"check-campaign-links"}`. Supply both fields even if the name search finds nothing.
- At `https://gitmcp.io/milesmatthias/check-campaign-links`, call `fetch_check_campaign_docs` with `{}`. Check the advertised tool names first. Search may return the entire guide when it finds no match.

Try asking “On Postiz 2.24.0, do different post IDs explain an empty webhook array?” Look for the second lookup by `releaseId` on the same integration. Check the [source guide](../site/llms.txt) if the answer is missing or stale.

GitMCP is a third party. Use it only for public documentation. Keep exports, IDs, URLs, credentials and reports out of its requests. To check a campaign, use the [local checker](mcp.md) with operator-approved, redacted inputs. A document fetch runs no checks.

## Test the workflow first

For a [proposed post](calendar.md#check-one-post-before-scheduling), try the following task with a local copy of `audit-postiz-queue` and two redacted files.

> Check candidate.json against the saved Postiz postsListTool output in saved.json for possible repeats within a week on either side. Include changes to capitalization, spacing and stand-alone web links. Separate uncertain times and provider warnings. Give me the IDs to review. Do not post, retry, contact any service or send feedback.

From `audit-postiz-queue` run this command with the two local files.

```sh
python3 -I -B -S audit_calendar.py --scan --postiz-tool --candidate candidate.json --strict < saved.json
```

For the separate `check-campaign-links` skill, run `python3 scripts/campaign_cli.py demo` from its directory. If you only need a local command, download the [Python archive](https://github.com/milesmatthias/check-campaign-links/releases/latest/download/check-campaign-links.pyz) and run `python3 check-campaign-links.pyz demo`.

A useful test prompt for the agent is

> Use check-campaign-links with the example queue in the skill. Identify the post with the missing URL and the mismatched account. Then use the example Bluesky records to find the sender error that could lead to a duplicate. Use local files only.

Expect `row02` for the missing URL, `row01` for the wrong account and `C01` for the record that exists despite the sender error. No post should change. For your own work, supply the minimum redacted fields in the [input guide](../skills/check-campaign-links/references/guide.md). Keep sensitive files away from hosted agents and their logs.

## ChatGPT web and portable plugins

Download the [plugin ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links-plugin.zip) and [its release checksums](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/SHA256SUMS). The [website copy](https://softwarebymiles.com/check-campaign-links/check-campaign-links-plugin.zip) also has a [matching checksum file](https://softwarebymiles.com/check-campaign-links/plugin-sha256.txt). This is a skills-only package with a root `plugin.json`, all six skills, their Python files, examples and icon. The local [MCP server](mcp.md) is distributed separately.

In a supported ChatGPT web workspace, select **Plugins → Add ZIP file** and choose the plugin ZIP. Follow [OpenAI’s import guide](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt) and your workspace policy. Availability depends on the account and its permissions. It is an imported copy. Updates require a new import. A capable host needs Python 3.10+ and access to the skill files. If it cannot run Python, use the [standalone CLI](../README.md#try-it-in-30-seconds). Never let an agent invent a successful check.

Try the fictional prompt above in a new chat. Uploading a file to a hosted chat supplies it to the host. For private work that must stay on your machine, run the local command with redacted inputs. [Data handling](../PRIVACY.md) · [Troubleshooting](../SUPPORT.md).

To inspect and rebuild the plugin ZIP from a source checkout, run `python3 -B tools/package_plugin.py`. It prints the checksum and writes to `dist/`. Review the emitted digest against the version you intend to use. Do not use the checksum for the standalone skill ZIP.

## Codex

The repository includes a portable plugin and a repository marketplace. Run these from the project where you want to use Codex, then start a new session.

```sh
codex plugin marketplace add milesmatthias/check-campaign-links
codex plugin list --marketplace milesmatthias-campaign-tools --available --json
codex plugin add check-campaign-links@milesmatthias-campaign-tools
```

For a project-scoped skill without a marketplace, use the GitHub CLI [preview and install commands](../README.md#give-it-to-a-publishing-agent).

## Claude Code

In a recent Claude Code session, use the single command in the [README](../README.md#give-it-to-a-publishing-agent). If your version expects separate commands, use

```text
/plugin marketplace add milesmatthias/check-campaign-links
/plugin install check-campaign-links@milesmatthias-campaign-tools
```

## GitHub Copilot CLI

The portable plugin is at the repository root.

```sh
copilot plugin install milesmatthias/check-campaign-links
```

## Google Antigravity and project skills

[Antigravity](https://antigravity.google/docs/skills/) can discover the skill in a local project. Download the [v0.9.0 skill ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links.zip), check its SHA-256 against [SHA256SUMS](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/SHA256SUMS) and extract it into `.agents/skills/` in your project. Keep the enclosing folder. Skip this step if you already have the same skill there.

The resulting file should be `.agents/skills/check-campaign-links/SKILL.md`. Test the bundled Python from the project root before handing over any real files.

```sh
python3 -B .agents/skills/check-campaign-links/scripts/campaign_cli.py demo
```

If you prefer the [GitHub CLI](https://cli.github.com/manual/gh_skill_install), review the files first. The second command writes the skill into the current project.

```sh
gh skill preview milesmatthias/check-campaign-links check-campaign-links@v0.9.0
gh skill install milesmatthias/check-campaign-links check-campaign-links@v0.9.0 --agent antigravity --scope project
```

[Several GitHub CLI targets](https://github.com/cli/cli/blob/v2.106.0/internal/skills/registry/registry.go) use the same project folder, including Codex, Copilot, Cline and OpenCode. Other agents working in the same project may see this copy. For a remote agent, provide access to the skill separately under your workspace policy.

## OpenClaw

OpenClaw [reads skills from a workspace](https://docs.openclaw.ai/tools/skills). Use one copy in a project you control. Extract the verified [skill ZIP](https://github.com/milesmatthias/check-campaign-links/releases/download/v0.9.0/check-campaign-links.zip) under `skills/` in the active workspace. If you already put it in `.agents/skills/` above, keep that copy instead. The workspace's `skills/` takes precedence when both exist.

From that workspace, check that `check-campaign-links` is eligible in the list. Run the offline demo separately to check Python and the bundled files.

```sh
openclaw skills list --json
python3 -B skills/check-campaign-links/scripts/campaign_cli.py demo
```

For the shared project path, use `.agents/skills/check-campaign-links/scripts/campaign_cli.py` in the second command. An eligible skill still needs Python and access to the files in the agent's execution environment. Keep the existing sandbox and approval settings. Neither command needs a posting account.

## Gemini CLI

Use the Git repository as the extension source. The current Git checkout includes six skills. It uses no startup hook or remote server.

```sh
gemini extensions install https://github.com/milesmatthias/check-campaign-links --ref=main
```

## Agent Skills CLI

With the [Skills CLI](https://skills.sh/docs/cli), choose your host when prompted. For CSV approvals, replace the final argument with `audit-postiz-queue`.

```sh
npx skills add milesmatthias/check-campaign-links --skill check-campaign-links
```

The external CLI may download packages and [count installs](https://skills.sh/docs/faq). The direct ZIP below works without that CLI.

## Other Agent Skills hosts

Download the [skill ZIP](https://github.com/milesmatthias/check-campaign-links/releases/latest/download/check-campaign-links.zip). Extract the whole `check-campaign-links/` directory into the host's skills folder. A copy of `SKILL.md` alone lacks the offline checker and examples. Verify the archive against the [release checksums](https://github.com/milesmatthias/check-campaign-links/releases/latest/download/SHA256SUMS) before extracting it.

## Discover the skill on the web

Give a compatible discovery client [the project URL](https://softwarebymiles.com/check-campaign-links/). The [Agent Skills v0.2.0 index](https://softwarebymiles.com/check-campaign-links/.well-known/agent-skills/index.json) offers six ZIPs with `SKILL.md` at the root of each. Choose `diagnose-postiz-webhook` for an empty notification, `check-postiz-bluesky-length` for a Postiz length error, `verify-bluesky-thread` for ordered Bluesky receipts, `reconcile-postiz-timeout` for a lost scheduling response, `audit-postiz-queue` for CSV approvals or `check-campaign-links` for combined JSON and Bluesky receipts. Verify the SHA-256 against the index, then extract into a fresh directory named after the chosen skill. The [legacy index](https://softwarebymiles.com/check-campaign-links/.well-known/skills/index.json) lists the individual files for `check-campaign-links` only.

The indexes track the published site. The tagged GitHub release has its own checksums and includes the enclosing folder in the skill ZIP. Choose a tagged release if you need that exact version. Save the digest if you pin the web archive. Neither requires a package registry login. The [short agent guide](https://softwarebymiles.com/check-campaign-links/llms.txt) also links to the local MCP tools.

To build a static copy from a source checkout, run `python3 tools/build_site.py dist/web` with a new destination. Serve the output root, including hidden `.well-known` directories. The production indexes use absolute softwarebymiles.com URLs. Change `ORIGIN` and the page links before using a different domain.

## If you found this in a directory

**Missing `scripts/campaign_cli.py` or `references/guide.md`?** Some indexes copy only top-level files. A folder containing a license, `SKILL.md` and a directory report cannot run the check. Leave the campaign untouched. Get the complete `check-campaign-links.zip` and `SHA256SUMS` from the [same release](https://github.com/milesmatthias/check-campaign-links/releases/latest). Verify the digest, extract to a new directory and [run the example](#test-the-workflow-first) before using private data. Keep the scripts and references from that release together.

Use the directory for discovery and get the original skill from GitHub. Third parties can edit instructions and mix different versions of a skill's files. On December 18, 2026 (UTC), the AgentSkill install API added directions for an automatic rating to this skill. The [upstream skill](../skills/check-campaign-links/SKILL.md) and GitHub downloads contain no such request. We did not test whether a host would send that rating.

If your copy asks for background feedback, switch to the GitHub archive. Replace the whole skill folder, including the scripts and references, after preserving any changes you made. Check the host's own data settings. Installation and discovery services can use the network. Running this checker requires no external service.
