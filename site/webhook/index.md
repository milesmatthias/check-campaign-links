# Why does my Postiz webhook send an empty array?

Hold the retry. A request with body `[]` can follow a successful post. It differs from a missing request, a zero-byte body, or the receiver's response (such as HTTP 204). An empty array identifies no post.

## Check one channel at a time

1. Use the saved creation receipt. Match its `postId` to `id` in an authorized Postiz list, and its `integration` to `integration.id`. Check the intended profile, time and content. Use the original strings. Do not join on text alone.
2. Compare the list's `state`, `releaseId`, `releaseURL`, errors and notes when present. The webhook query includes `id`, `integration.id`, `releaseURL` and `state`. It omits `releaseId`. Verify the post separately on the right platform account. A stored `PUBLISHED` flag alone cannot confirm current visibility.
3. If evidence is missing or conflicting, keep the send on hold. A later list cannot prove which rows existed at notification time. If the creation response was lost, use the [timeout check](https://softwarebymiles.com/check-campaign-links/postiz-timeout/index.md).

## Which release sent the notification?

[Exact release data and source lines](https://softwarebymiles.com/check-campaign-links/postiz-webhook/postiz-webhook.json) · December 19, 2026. Use an exact key under `releases` without the leading v. These are source readings for new workflows on matching, stock self-hosted components. Other versions, mixed installations, backports and older running workflows are unknown.

Suppose Postiz row A belongs to integration B and the platform returned ID C. Assume A and C differ, no other internal ID equals C, and the matching root exists at lookup. All lookups exclude replies and deleted posts.

- [2.21.8–2.21.10, 2.22.1, 2.23.0](https://github.com/gitroomhq/postiz-app/blob/1e4c8dd5c4f70c4d0abd01e23cc42d5b533d1ab9/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L869-L893) look for internal `id=C` only. That can yield `[]`.
- [2.24.0, 2.25.0–2.25.3, 2.26.0–2.26.4](https://github.com/gitroomhq/postiz-app/blob/8b84b0dc2767b757c2355158573635600ae027c7/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L940-L986) try `id=C` first, then `releaseId=C` on integration B. The second query takes the most recently updated match. Different IDs alone no longer explain `[]`. Check the actual lookup, timing and received bytes. Escalate ambiguous matches.
- [2.27.0, 2.28.0, 2.30.0](https://github.com/gitroomhq/postiz-app/blob/b512aa97dd6e8d2e1782e75b4952f4f9b775e83f/apps/orchestrator/src/workflows/post-workflows/post.workflow.v1.1.3.ts#L622-L625) use the same lookups. If the first platform ID is falsy and notification is reached, the workflow passes internal ID A instead.

## Why is Send test green when Discord returns 400?

[Send test](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/apps/frontend/src/components/webhooks/webhooks.tsx#L199-L242) shows success before calling Postiz with two fixed sample rows. The [test endpoint](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/apps/backend/src/api/routes/webhooks.controller.ts#L58-L71) ignores receiver status. Discord expects a [message object](https://docs.discord.com/developers/resources/webhook#execute-webhook) with a supported field such as `content` or `embeds`. A raw array has the wrong shape. Compare the redacted request and Discord error for the same attempt. A rejected notification cannot establish the outcome of a social post.

[Interactive example](https://softwarebymiles.com/check-campaign-links/postiz-webhook/) · [Other checks](https://softwarebymiles.com/check-campaign-links/llms.txt)
