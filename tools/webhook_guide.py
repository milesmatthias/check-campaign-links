"""Render release-specific links without sending a request when the selection changes."""
from html import escape
import json
import re


def render(read):
    data = json.loads(read("site/webhook/postiz-webhook.json"))
    template = read("site/webhook/index.html").decode("utf-8")
    marker = "<!-- checked releases -->"
    if template.count(marker) != 1:
        raise ValueError("Missing list of checked releases")
    options = []
    for version, entry in reversed(data["releases"].items()):
        commit = entry["commit"]
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError("Expected a full Git commit ID")
        attrs = {"value": version, "data-group": entry["group"]}
        for attr, key in (("flow", "flow_send"), ("lookup", "store_lookup"),
                          ("ui", "ui_test"), ("test", "test_endpoint")):
            name = key.split("_", 1)[0]
            path = data["paths"][entry["workflow"] if name == "flow" else name]
            first, last = entry["lines"][key]
            attrs["data-" + attr] = (
                f"https://github.com/gitroomhq/postiz-app/blob/{commit}/{path}#L{first}-L{last}"
            )
        fields = " ".join(f'{k}="{escape(v)}"' for k, v in attrs.items())
        selected = " selected" if version == "2.23.0" else ""
        options.append(f"<option {fields}{selected}>{escape(version)}</option>")
    return template.replace(marker, "\n            ".join(options)).encode("utf-8")
