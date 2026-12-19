# How Check Campaign Links handles data

December 19, 2026 · Miles Matthias · [Project](https://softwarebymiles.com/check-campaign-links/)

## Running the checker

The Python command reads a redacted snapshot and, when provided, independent approvals from standard input. For a saved Postiz agent result, omit settings, profile images, account names and groups. Use consistent aliases. The scan returns review IDs, counts and reasons. It omits post text, profile names and provider messages. It writes findings to standard output. The local MCP tools accept JSON from your client over standard input and return their results over standard output. They do not contact a provider, visit a URL, send analytics, or request access to a social account. No registration is required.

The separate Postiz skill reads a redacted saved list from standard input. It can also read local files you specify for one proposed post, the approved calendar, the scheduling receipt map and an earlier export. It does not keep a history. By default it prints relevant IDs and reasons. Use `--counts-only` to omit IDs.

Run the standalone command on a machine you trust to keep your work there. An agent, model provider, shell, log collector or workspace can separately see or retain files, arguments and results. In a hosted chat, a file you attach goes to that host. Check the host’s privacy and sharing controls before using it. Remove secrets, signed links, customer details and unrelated records. Use `--counts-only` in the CLI or `counts_only` over MCP to omit job IDs from the report.

## Optional local activity

Default runs leave no activity database. The scan command and the MCP tools have no history option. Explicitly choosing `--history` creates a private local SQLite file. It holds a random key, keyed fingerprints of opaque campaign and job IDs, a first-check date and an attention flag. It stores no post content, raw labels, account names or links. Anyone who obtains the file can try to guess identifiers. Protect it and keep it outside synced or shared directories.

The history remains until you remove the dedicated history directory and any backups. Deleting that history resets your counts. Only the command line exposes this option. See the [local activity guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/activity.md) for the counting rules.

## Discovery and feedback

The product website serves static files. Examples use invented posts. The [browser counter](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/check/) accepts one redacted draft. It calculates locally without sending or saving the text or count. It clears the text box when the page is hidden by navigation. An optional read-only WebMCP tool measures only the text the agent supplies. Never include sensitive data. Browsers, extensions and agent providers have their own access and retention settings.

The [calendar checker](https://softwarebymiles.com/check-campaign-links/postiz-calendar/) accepts a date, zone name and optional timestamps. It compares the bundled IANA rules with the local runtime. The page sends no entered dates or zone to the server. Only the Copy JSON button writes UTC dates to the clipboard. A browser agent may call `plan_postiz_day` with its own arguments. Its calculation reads no form values. Use only non-sensitive examples with external agents or relays.

The two browser lookups on the product page use fixed, public Postiz version tables. They load the relevant tables from this site in a JavaScript module on demand. Their addresses contain no input values. If an agent uses a third-party registry to run a tool, that service receives the arguments and results. Use public references or invented examples there. Keep real campaign work offline.

Web hosting, GitHub, plugin hosts and directories handle ordinary requests under their own privacy policies. The project uses aggregate web request and download counts to see which resources people find. It has no campaign upload service. A directory may record its own searches, installs or plugin usage. A local execution does not send a receipt to this project.

Voluntary GitHub reports are public. GitHub displays the account, date and answers. The project can count reporting accounts, repeat reports, discovery sources and outcomes. Never submit real campaign information. Preparing a draft through the CLI does not open a browser or send any answer. The agent must not post feedback for you without your explicit instruction.

[Get help with a fictional example](https://github.com/milesmatthias/check-campaign-links/blob/main/SUPPORT.md) · [GitHub privacy information](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) · [Cloudflare privacy information](https://www.cloudflare.com/privacypolicy/)
