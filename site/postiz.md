# Why did Postiz lose the link in my X reply?

If a reply originally contained only a URL and its stored text is now empty, hold the dependent thread for review. Changing `shortLink` alone cannot confirm that the link survived. Compare the actual saved reply with the original approval. If sending has started, check each live record before considering another send.

## Did Postiz save every reply and tracking link I approved?

A [Postiz list query](https://github.com/gitroomhq/postiz-app/blob/ed3eeb6df2054dbc9697b2a525967553b471f31b/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L225-L352) can omit replies. If a saved row is missing, get separate reply evidence. An existing row with blank text is a distinct result. The checker groups related approvals but cannot establish which thread a saved reply belongs to. With only a list you can still [check for duplicate posts](https://softwarebymiles.com/check-campaign-links/postiz-duplicates/index.md).

## Reproduce the decision offline

Use the [verified Python command](https://softwarebymiles.com/check-campaign-links/index.md) with [the saved thread](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/empty-reply.json) and [the corrected thread](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/restored-reply.json). Run the commands separately. The first intentionally exits 1.

```sh
python3 check-campaign-links.pyz queue --strict < empty-reply.json
python3 check-campaign-links.pyz queue --strict < restored-reply.json
```

1. [First result](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/empty-reply-result.json) · The saved reply is empty. Only `reply` lost a link. Both `intro` and `reply` appear in `ids_by_decision.hold` because the intro promises the missing reply.
2. [Second result](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/restored-reply-result.json) · The saved URL now matches the approval. Both IDs appear in `recheck.changes.no_longer_flagged`. The second check exits 0.

The local MCP tool `audit_postiz_queue` takes the same two inputs, one at a time. These fictional examples show one campaign checked twice. No publication or change to a queue is authorized. Keep real inputs local and use the original stable post IDs.

[Reported problem](https://github.com/gitroomhq/postiz-app/issues/1939) · [Example and sources](https://softwarebymiles.com/check-campaign-links/postiz-empty-reply/) · [Input guide](https://github.com/milesmatthias/check-campaign-links/blob/main/skills/check-campaign-links/references/guide.md)
