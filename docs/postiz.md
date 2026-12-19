# Why did Postiz remove the link from my X post?

If you see “One of the posts in this thread has no text or media”, check whether a reply contained only a URL. Link removal can leave that reply empty. A parent may have gone live already. Pause before resending the thread.

Turning off short links and preserving a destination are separate settings. A [workspace operator](https://github.com/gitroomhq/postiz-app/issues/1939#issuecomment-5473740244) reported lost links in 12 of 20 posts. An [MCP user](https://github.com/gitroomhq/postiz-app/issues/1939#issuecomment-5488720716) found the loss in stored content. A [maintainer](https://github.com/gitroomhq/postiz-app/issues/1939#issuecomment-5920249400) attributed the behavior to linked-post costs. These are historical reports. Check your actual deployment and saved content.

[Replay a missing reply and its correction](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/). The two snapshots share one approval. The example includes both JSON results for testing a CLI or MCP client.

## What the list can verify

The [public list implementation](https://github.com/gitroomhq/postiz-app/blob/ed3eeb6df2054dbc9697b2a525967553b471f31b/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L225-L280) can return only the top-level post. A missing reply in that output leaves the reply unverified. Check independent saved reply evidence before concluding its text or URL is missing. The worked example below assumes you have both rows.

For a saved CLI or API list and an independently approved CSV, use the [local list reader](calendar.md#use-an-existing-postiz-list-locally). It preserves the difference between a missing row and an empty one.

## Inspect the saved batch

1. Retrieve the original approval independently. Include the required URL with the intended UTM parameters, time with offset, account, platform and approved text. Use the stable ID returned when the scheduler created the row.
2. From an existing [Postiz list response](https://docs.postiz.com/public-api/posts/list), keep only the fields shown in the [redacted queue example](../skills/check-campaign-links/references/queue.json). Give dependent posts a shared `group` in the approvals.
3. From the repository root, try the sample below. Then substitute your own redacted input.

```sh
python3 campaign.py queue < skills/check-campaign-links/references/queue.json
```

In the sample, `row02` lacks its approved URL. The report also catches a wrong account and a lost paragraph break. `row04` needs a separate check because one snapshot encodes a nonbreaking space as `&nbsp;`. `row05` represents the same instant with a different UTC offset and matches.

A missing URL identifies a discrepancy. It does not explain why it happened. Verify the provider settings, actual account, link allowance and saved content separately. After an authorized correction, include the original snapshot as [previous](../skills/check-campaign-links/references/guide.md) to see which IDs changed.

## What about articles and LinkedIn comments?

On self-hosted deployments, check the effective [X link setting](https://github.com/gitroomhq/postiz-docs/blob/main/self-host/providers/x-twitter.mdx). The [article change](https://github.com/gitroomhq/postiz-app/commit/cc0fa12b1258e1175b0952f1de8c2fced5549114) exempts article bodies. Normal X posts and replies have a separate path. The [LinkedIn change](https://github.com/gitroomhq/postiz-app/commit/b84d72c3a54276ad0c999c41da5b7f9cd6edf7e2) removes an escaping step that damaged underscores in first-comment URLs. The [rule table](../skills/check-campaign-links/references/rules.json) records source links for seven versions and the change between 2.26.2 and 2.26.3.

Check the running version and deployment. An upgrade cannot restore a link already missing from a saved draft.

[Check Campaign Links](../README.md) · [Review a reported failure](retry.md)
