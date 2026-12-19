# TikTok post IDs changed or missing after a Postiz upload

Hold retries. One upload can produce several posts. Match the same authorized account and publish job before comparing receipts.

## TikTok Content Posting API

- [Get Post Status](https://developers.tiktok.com/docs/en/content-posting-api-reference-get-video-status) returns `data.publicaly_available_post_id` with that spelling. Preserve **every** ID as a decimal string from the original JSON. Count distinct IDs, retaining repeated positions. IDs show past public visibility. Order cannot establish timing.
- [Status events](https://developers.tiktok.com/docs/en/content-posting-api-track-post-status) distinguish inbox delivery, completion and public visibility. `SEND_TO_USER_INBOX` means a notification went to the creator. Check whether they already finished. `PUBLISH_COMPLETE` alone leaves the public ID count unresolved. Never infer a safe retry.
- Compare exact IDs against the campaign report. Flag missing, extra or repeated entries. Check visibility and content separately. Keep all logs and identifiers private.

## Test a parser offline

Download [19 fictional cases](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/cases.json). Pass each `body` string unchanged to your decoder. Compare to `expect` in order. `null` means reject or review an unsupported response. The last case accepts quoted decimal IDs as an extension.

In the first case, three distinct IDs round to the same JavaScript number. Casting it to `String` or `BigInt` cannot recover digits. Use [JSON.parse reviver source](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse) or another lossless parser. If a log was already converted, seek an original source.

Download the [test ZIP](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/tiktok-post-id-tests.zip). [Checksums](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/sha256.txt). Review the [reference decoder](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/read-status.mjs) and [tests](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/read-status.test.mjs). Beside `cases.json`, run `node --test read-status.test.mjs` in Node with reviver source support. Swap the import for your adapter. Limit 1,048,576 UTF-16 units.

## Postiz 2.30.0

- Both [TikTok](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/tiktok.provider.ts#L487-L506) and [TikTok Business](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/tiktok.business.provider.ts#L532-L554) can return a completed inbox handoff. Postiz [saves PUBLISHED](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L726-L736). A messages URL with `releaseId=missing` points to that handoff. A profile link proves no specific post. Either can be stale.
- The [standard provider](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/tiktok.provider.ts#L530-L537) reads the first public ID. [postsListTool](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/chat/tools/posts.list.tool.ts#L111-L129) omits the release ID and URL. A saved API [list](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/database/prisma/posts/posts.repository.ts#L246-L277) can include both. Neither supplies the full status history.
- The Business API has a separate format. Use these fixtures only for the standard API. [Worked example](https://softwarebymiles.com/check-campaign-links/tiktok-post-id/)
