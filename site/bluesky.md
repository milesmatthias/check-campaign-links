# Should I retry a failed Bluesky post?

A sender error can happen even when the post exists. Check the known record URI, account, creation window and underlying link against the approval. An absent record leaves the outcome unresolved. Never resend from that evidence alone.

For a 400 length error, [check the request before editing](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/index.md). A 297-character draft can count as 301.

## Postiz says Bluesky may have already published this post

Hold the retry. The [Postiz warning](https://github.com/gitroomhq/postiz-app/blob/ed3eeb6df2054dbc9697b2a525967553b471f31b/libraries/nestjs-libraries/src/integrations/social/bluesky.provider.ts#L505-L519) leaves the outcome unresolved. Retain the original approval, sending account, time, log and any returned Bluesky URI. A scheduler ID does not identify the public record. With permission, look for the exact author and underlying link around the send time and check each candidate by its own URI. A candidate needs independent evidence linking it to the attempt. No match is inconclusive.

## Reproduce three outcomes offline

Save the [verified Python command](https://softwarebymiles.com/check-campaign-links/index.md) with the [fictional attempts and records](https://softwarebymiles.com/check-campaign-links/bluesky-retry/bluesky-records.json). Run

```sh
python3 check-campaign-links.pyz receipts --strict < bluesky-records.json
```

The [expected result](https://softwarebymiles.com/check-campaign-links/bluesky-retry/bluesky-records-result.json) has one ID in each group. The command exits 1 because some records need attention. The local MCP tool `check_bluesky_records` takes the same input.

- `C01` is observed. The sender reported an error but the supplied record matches. Avoid a duplicate.
- `C02` differs. The visible words match. The link facet uses `utm_campaign=fall` where the approval specifies `utm_campaign=winter`. Review the destination.
- `C03` is unresolved. The sender accepted the request but the response contains no matching record. Obtain fresh evidence.

A Bluesky [link facet](https://github.com/bluesky-social/atproto/blob/main/packages/api/lexicons/app/bsky/richtext/facet.json) refers to a range of UTF-8 bytes. In “🎯 Read the news” the link begins at byte 5 and ends before byte 18. Comparing just the label misses the changed destination.

No decision here proves current visibility or clicks. The checker never follows the URL or authorizes a retry. Use redacted inputs and keep private records local.

[Worked example](https://softwarebymiles.com/check-campaign-links/bluesky-retry/) · [Input guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md#bluesky-retry)
