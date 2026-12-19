# Bluesky character counter for Postiz

[Check a draft in your browser](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/check/). Estimate one Postiz 2.30.0 Bluesky post or reply at a time. The scheduler limit is 300 UTF-16 units. This cannot verify delivery, predict the native app’s count or authorize a retry.

Use authorized, redacted text only. Omit secrets, signed links, customer details and private drafts. Never put content in the URL. The page calculates locally and sends no draft or report. A browser, extension or agent may retain inputs. A registry that runs a tool remotely receives the argument. Use only invented examples or already-public text authorized for that service. For private work, use the offline checker.

## Browser agents

Where WebMCP is available, look for `check_postiz_bluesky_length` on the [counter page](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/check/). Pass one plain string or simple adjacent `<p>` blocks in `content`. This tool only considers its argument. It cannot read a draft from the text box. It returns counts or a reason for review.

```json
{"content":"A & B"}
```

```json
{"status":"within","format":"plain","text_units":5,"escape_extra":4,"postiz_units":9,"remaining":291}
```

If the tool is unavailable, enter the same string into **Draft text** and read the status below it. Leave an existing draft untouched. The text area normalizes line endings. Check original request files with the [offline Python checker](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/index.md).

## Interpret the result

- `over` means the estimate exceeds 300. Shorten the copy by at least the magnitude of the negative `remaining`. Keep the approved link and recheck the edit.
- `within` includes an exact fit. Check other constraints and every reply separately.
- `review` means the result is unknown. Empty text, complex formatting, ambiguous HTML references, encoding issues, invalid arguments or more than 65,536 UTF-16 units need separate inspection.

In plain text, each `&` costs four extra units, each angle bracket costs three and a nonbreaking space costs five. Simple paragraphs follow a different path. [Compare the same tracked link in three drafts](https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/). [Source](https://github.com/milesmatthias/check-campaign-links/tree/main/site/length/check) · [Supported versions and limits](https://github.com/milesmatthias/check-campaign-links/blob/main/docs/postiz-bluesky-length.md)
