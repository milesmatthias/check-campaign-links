# Does Postiz send image alt text?

In Postiz 2.30.0, [Pinterest](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/pinterest.provider.ts#L358-L363) takes up to 500 UTF-16 code units. [Slack](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/integrations/social/slack.provider.ts#L222-L229) sends an empty field. A scheduled ID or a successful post alone cannot prove that the description reached the image.

## Before using the table

Use only for a new, ordinary main feed post with one uploaded JPEG, a valid path and approved nonempty alt text. Confirm the same unmodified Postiz release at scheduling and dispatch using that release’s current workflow. Use the publishing worker version, separate from the CLI version. Unknown build, missing path, older pending job, draft, carousel, video, inline image, story, comment or other format? Return `unknown`. In 2.25.2 also treat literal `(post:...)` in alt as unknown because it can be rewritten.

## Exact lookup

Save [coverage.json](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/coverage.json). Use jq for an exact match.

```sh
jq -r --arg v '2.30.0' --arg c 'pinterest' \
  '.channels[$c].versions[$v] // "unknown"' coverage.json
```

Expect `capped`. Check `.rules` and the channel’s limit. Never substitute the nearest version. Reviewed on 2026-12-19 for 2.25.2, 2.25.3, 2.26.0 through 2.26.4, 2.27.0, 2.28.0 and 2.30.0 only.

| Channel | Source behavior across the reviewed releases |
| --- | --- |
| Pinterest | `omitted` through 2.26.0, then `capped` at 500 |
| Instagram and Instagram Standalone | `omitted` in 2.25.2 and 2.25.3, then `mapped` with validation at 1,000 |
| Bluesky, Mastodon, Mastodon Custom, Tumblr | `mapped` into the request |
| Slack | `empty` even with supplied text |
| Facebook, LinkedIn profile and Page, Threads, X | `omitted` from the reviewed request |

Count UTF-16 code units. Hold over-limit text for an approved edit. If a description is required, hold empty, omitted and unknown cases. Verify the saved attachment and the image on the destination separately. This source review cannot establish delivery, display or permission to publish or retry.

## Check the input before blaming the channel

- Postiz MCP scheduling uses `attachments: [{"path":"<uploaded path>","alt":"Red kayak, foggy lake"}]`. A bare URL carries no description. [postsListTool](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/libraries/nestjs-libraries/src/chat/tools/posts.list.tool.ts#L113-L128) omits images, so its result cannot confirm or disprove saved alt text.
- [postiz-agent 2.0.35](https://github.com/gitroomhq/postiz-agent/blob/a3974371774a13b0cc1d28e017c8337c4c3669d4/src/commands/posts.ts#L93-L104) splits `--alt` on commas and trims. Even quoted, `"Red kayak, foggy lake"` becomes `"Red kayak"` for one image. Prepare structured JSON with a separate `alt` per image. The API image object at `posts[].value[].image[]` needs `id` and `path`.
- In 2.30.0, if you have edit access, reopen the exact saved post from the calendar. Compare the correct channel’s photo and its [Alt Text field](https://github.com/gitroomhq/postiz-app/blob/9b382b32ca609d46f46e326489ec336c73aec74f/apps/frontend/src/components/launches/helpers/media.settings.component.tsx#L312-L320) with the approved original. Close without saving. If you can’t verify, hold.
- [sources.json](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/sources.json) lists commits, file paths and line ranges. For a channel with `shared`, inspect both providers. [Interactive lookup](https://softwarebymiles.com/check-campaign-links/postiz-alt-text/) runs in your browser without uploading posts.
