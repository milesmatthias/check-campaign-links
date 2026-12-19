"""Check Postiz 2.30.0's Bluesky length rule on a redacted local JSON file.

python3 -I -B -S postiz_bluesky.py < schedule.json
python3 -I -B -S postiz_bluesky.py --post 2 < mixed.json

POST /posts positions start at 1. With --post, confirm that integration is
Bluesky yourself. A single {"content":"..."} assumes Bluesky. No network,
writes, text in reports, or publishing decision. See the worked examples at
https://softwarebymiles.com/check-campaign-links/postiz-bluesky-length/
"""
import html
import json
import re
import sys

LIMIT = 300
MAX_INPUT = 2 * 1024 * 1024
MAX_ITEMS = 1000


def invalid(*_):
    raise ValueError("Unsupported input")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        invalid()
    return obj


def units(text):
    return len(text.encode("utf-16-le")) // 2


def measure(content):
    """Mirror the two narrow branches of stripHtmlValidation, then countLength."""
    if not isinstance(content, str):
        invalid()
    if not content.strip():
        return {"status": "review", "reason": "empty_text"}
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]", content):
        return {"status": "review", "reason": "control_or_encoding"}
    paragraphs = content.startswith("<p>") and content.endswith("</p>")
    if paragraphs:
        # Only adjacent, unstyled paragraphs. Markup can change the stored text.
        body = content[3:-4].replace("</p><p>", "\n")
        if "<" in body or ">" in body:
            return {"status": "review", "reason": "formatted_text"}
    else:
        if re.search(r"<(?!\s|$)", content):
            return {"status": "review", "reason": "formatted_text"}
        body = content
    # Round-trip a limited subset of HTML text nodes. Do not guess at named,
    # numeric or nested references that could change how the link is read.
    text = body.replace("&amp;", "&")
    if "&#" in text or html.unescape(text) != text:
        return {"status": "review", "reason": "html_reference"}
    if not text.strip():
        return {"status": "review", "reason": "empty_text"}
    if paragraphs:
        # The paragraph branch removes wrappers and decodes ampersands.
        counted = text.replace("\u00a0", " ")
    else:
        # Without a paragraph the helper returns the serialized fragment.
        counted = html.escape(text, quote=False).replace("\u00a0", "&nbsp;")
    n, size = units(counted), units(text)
    return {
        "status": "over" if n > LIMIT else "within",
        "format": "paragraphs" if paragraphs else "plain",
        "text_units": size,
        "escape_extra": n - size,
        "postiz_units": n,
        "remaining": LIMIT - n,
    }


def targets(row, confirmed):
    if not isinstance(row, dict):
        invalid()
    labels = [row[key] for key in ("platform", "providerIdentifier") if key in row]
    for name, key in (("settings", "__type"), ("integration", "providerIdentifier"),
                      ("integration", "provider")):
        child = row.get(name, {})
        if not isinstance(child, dict):
            invalid()
        if key in child:
            labels.append(child[key])
    return (confirmed or bool(labels)) and all(label == "bluesky" for label in labels)


def inspect(data, selected=None):
    if not isinstance(data, dict):
        invalid()
    results = []
    if "content" in data:
        if selected is not None or any(k in data for k in ("posts", "value", "type")):
            invalid()
        if not targets(data, True):
            invalid()
        results.append({"post": 1, "item": 1, **measure(data["content"])})
    else:
        posts = data.get("posts")
        if (data.get("type") not in ("now", "schedule") or
                not isinstance(posts, list) or not 1 <= len(posts) <= 100 or
                (selected is not None and not 1 <= selected <= len(posts))):
            invalid()
        for pos, post in enumerate(posts, 1):
            if selected is not None and pos != selected:
                continue
            if len(results) >= MAX_ITEMS:
                invalid()
            if not targets(post, selected is not None):
                results.append({"post": pos, "status": "review", "reason": "confirm_bluesky"})
                continue
            items = post.get("value")
            if not isinstance(items, list) or not items or len(results) + len(items) > MAX_ITEMS:
                invalid()
            for i, item in enumerate(items, 1):
                if not isinstance(item, dict):
                    invalid()
                results.append({"post": pos, "item": i, **measure(item.get("content"))})
    return {"rule": "postiz_2.30.0_bluesky_length", "limit": LIMIT,
            "selected_post": selected, "results": results}


def main(args):
    if args == ["--help"]:
        print(__doc__)
        return 0
    try:
        selected = None
        if args:
            if len(args) != 2 or args[0] != "--post" or not re.fullmatch("[1-9][0-9]{0,2}", args[1]):
                invalid()
            selected = int(args[1])
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            invalid()
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
        result = inspect(data, selected)
    except (ValueError, OverflowError, RecursionError, OSError):
        print('{"error":"invalid_input","help":"Run with --help for supported inputs."}')
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return int(any(item["status"] != "within" for item in result["results"]))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# MIT License
#
# Copyright (c) 2026 Miles Matthias
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
