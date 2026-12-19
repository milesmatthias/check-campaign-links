# Why do different Postiz dates have the same releaseURL?

**One recurring post can fill several dates with the same link.** Count delivery only when you have a separate record for that occurrence. A calendar can show two rows marked `PUBLISHED` even when you have just one saved link.

## Try two Mondays

The [fictional list](../examples/postiz-weekly.json) has four rows. Two say `weekly`, on December 7 and 14. They have the same `actualDate` and release reference. Two more have different IDs and the same queued text.

Run this from the checkout with Python 3.10 or later. It needs no network.

```sh
python3 -I -B -S skills/audit-postiz-queue/audit_calendar.py --scan --strict < examples/postiz-weekly.json
```

Expect exit 1. Review `menu-a` and `menu-b` under `groups.repeated_queued_text`. Find `weekly` under `excluded_from_comparison.recurring_post`. The two published rows in `state_counts` count rows only. Neither Monday has an independently verified delivery in this file.

## Which date owns the link?

You cannot tell from that list. In Postiz 2.30.0 the [repeat workflow](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/apps/orchestrator/src/workflows/post-workflows/post.workflow.v1.1.3.ts#L732-L751) starts another run with the same post ID. [A successful write](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L726-L737) sets the state, release fields and publication timestamp on that record. The [list query](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L245-L280) omits the publication timestamp and child replies.

[Calendar expansion](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L319-L352) copies the row for each date. It assigns the occurrence to `publishDate` and the original scheduled date to `actualDate`. Neither field tells you when the network received the post. Even the first date can display a later link.

For each occurrence, check an independently saved platform ID, account, content and native publication time against the intended reporting window and time zone. Check access for the intended audience. If you have only the calendar, report *delivery unverified*. A missing or repeated link cannot settle whether to resend.

## Why is note missing from postsListTool?

Check the server that produced the file. The [List Posts API](https://docs.postiz.com/public-api/posts/list) and the agent tool return different shapes. In the ten tagged versions below, the tool leaves out `intervalInDays`, `actualDate`, `releaseId` and `releaseURL`. [The API](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/apps/backend/src/public-api/routes/v1/public.integrations.controller.ts#L135-L146) goes through the [posts service](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/database/prisma/posts/posts.service.ts#L592-L594) to the fuller list. These tags describe saved files. Check the source for other or customized builds.

| Server versions checked | Agent tool | For Check Campaign Links 0.8.0 |
|---|---|---|
| 2.25.2, 2.25.3, 2.26.0 through 2.26.4 | [No note field](https://github.com/gitroomhq/postiz-app/blob/2174aebd2a17663f7617c6e84d481e81a67130d0/libraries/nestjs-libraries/src/chat/tools/posts.list.tool.ts#L94-L112) | Prefer the original List Posts export. An unmodified nonempty tool response fails validation. |
| 2.27.0, 2.28.0, 2.30.0 | [Includes note](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/chat/tools/posts.list.tool.ts#L111-L129) | Use `--postiz-tool` with the [saved tool result](calendar.md#use-a-saved-postslisttool-result). Keep `note` and `error`, even when null. |

**For a saved API response or `postiz posts:list` export**, keep the original offsets and integration fields. Use the [standalone file](../skills/audit-postiz-queue/audit_calendar.py) beside a redacted copy. Leave off `--postiz-tool`.

```sh
python3 -I -B -S audit_calendar.py --scan --strict < list.json
```

**If all you have is an older tool result**, first confirm its version and preserve the original. For a duplicate scan only, in a separate redacted copy mark each absent `note` as `"unavailable in source"`. Leave present values and errors intact. Use `--scan --postiz-tool --strict` on the copy. Each marked ID must appear under `exceptions.provider_note` for review. That marker records missing evidence. Never invent a null, remove an existing warning, or use this copy to clear a send. When the source is unknown, obtain the original export.

## Can I put a PUBLISHED link in a client report?

Inspect the destination before sharing. The following cases come from the 2.30.0 publishing code. The scan checks a queue. It does not open or classify links.

| Saved evidence | Check next |
|---|---|
| X article opens `/i/articles` | [Draft creation](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/x.provider.ts#L1313-L1330) can complete without publishing a post. Check the intended draft status and the native post. |
| Reddit link points to a community | A [fallback](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/reddit.provider.ts#L441-L449) can lack a post ID. [Separate joins](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/reddit.provider.ts#L343-L357) can leave fewer IDs than links. Match each destination independently. Check replies separately. |
| YouTube error with a watch link | [The thumbnail step](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/youtube.provider.ts#L971-L983) can fail after upload. Check that video and its visibility before any recovery. |
| Instagram profile or Google Business location | A [profile](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/instagram.provider.ts#L1158-L1169) or [location](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/gmb.provider.ts#L541-L555) may stand in for a missing item link. Obtain the item’s permalink. |
| TikTok inbox | [The creator may still need to publish](../site/tiktok/index.md). Check the original receipt. |

A link that opens can still show the wrong account, a different occurrence or a restricted audience. Avoid giving anyone a private management link. [Check a timeout](postiz-timeout.md) before considering another submission.
