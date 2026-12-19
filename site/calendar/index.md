# A scheduled post is missing from the Postiz calendar

Hold the retry. Open the scheduled month, check the workspace, channel, customer filters and Postiz time zone. On stock 2.28.0 and 2.30.0, the [grid shows six weeks](https://github.com/gitroomhq/postiz-app/blob/v2.28.0/apps/frontend/src/components/launches/calendar.tsx#L627-L655) but the [default query covers the selected month](https://github.com/gitroomhq/postiz-app/blob/v2.28.0/apps/frontend/src/components/launches/calendar.context.tsx#L129-L147). A date can be visible without its posts. [January 1 report](https://github.com/gitroomhq/postiz-app/issues/2582).

## Plan a read without account access

Use the [calendar checker](https://softwarebymiles.com/check-campaign-links/postiz-calendar/). Browser agents with WebMCP can call `plan_postiz_day` on that page. Supply a date and the configured IANA zone. To check a prior List Posts range include both exact timestamps, with seconds and Z or a numeric offset. Never send content, URLs, IDs or credentials.

```json
{"day":"2027-01-01","zone":"America/Sao_Paulo","startDate":"2027-01-01T00:00:00Z","endDate":"2027-01-01T23:59:59Z"}
```

That UTC request missed 3 hours and 999 milliseconds. To request all of January 1 in São Paulo, use these inclusive bounds with the [List Posts API](https://docs.postiz.com/public-api/posts/list) or `postsListTool` only with read permission.

```json
{"startDate":"2027-01-01T03:00:00.000Z","endDate":"2027-01-02T02:59:59.999Z"}
```

## Run locally

Save and inspect the [offline kit](https://softwarebymiles.com/check-campaign-links/postiz-calendar/postiz-calendar.zip) or just [postiz-day.mjs](https://softwarebymiles.com/check-campaign-links/postiz-calendar/postiz-day.mjs). [Checksums](https://softwarebymiles.com/check-campaign-links/postiz-calendar/sha256.txt) · [Examples](https://softwarebymiles.com/check-campaign-links/postiz-calendar/cases.json). No installation, network, tokens or writes. Node.js 18 or later.

```sh
node postiz-day.mjs 2027-01-01 America/Sao_Paulo 2027-01-01T00:00:00Z 2027-01-01T23:59:59Z
```

Omit both prior bounds to plan a new request. For a module, import `planPostizDay` and pass the JSON object above. Exit 0 means planned. Exit 1 means review gaps, unknown bounds or a clock discrepancy. Exit 2 means no usable range. Never substitute a guessed offset or an adjacent date.

- `query` uses [IANA 2026f](https://www.iana.org/time-zones/releases/2026f) for 2010–2028. Recheck current rules for later changes. `runtime_clock` compares the local runtime at the boundaries only. A disagreement needs review. It says nothing about the server clock.
- `previous.coverage` describes date arguments only. `full` never establishes that the server returned every record. `missing` gives any omitted UTC intervals. The checker reads no accounts.
- Look for the original receipt ID. [Top-level posts only](https://github.com/gitroomhq/postiz-app/blob/v2.28.0/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L225-L247). A recurring ID can appear more than once. Check [saved rows](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/index.md) or [reconcile a timed-out batch](https://softwarebymiles.com/check-campaign-links/postiz-timeout/index.md). Verify actual delivery independently before deciding to retry.
