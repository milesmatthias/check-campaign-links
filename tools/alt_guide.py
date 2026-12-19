"""Render a static Postiz reference. The browser never fetches the data files."""
from html import escape
import json
from string import Template


def option(key, name, data):
    payload = escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    return f'<option value="{escape(key)}" data-info="{payload}">{escape(name)}</option>'


def render(read):
    def source(name):
        return read("site/alt/" + name).decode("utf-8")

    coverage = json.loads(source("coverage.json"))
    sources = json.loads(source("sources.json"))
    channels = coverage["channels"]
    versions = []
    for tag in coverage["versions"]:
        release = sources["versions"][tag]
        files = {}
        for key in channels:
            blob = sources["files"][release["proof"][key]]
            files[key] = [blob["path"], blob["lines"]]
        versions.append(option(tag, tag, {"commit": release["commit"], "files": files}))

    providers = [option(key, item["name"], item) for key, item in channels.items()]
    return Template(source("index.html")).substitute(
        channels="\n            ".join(providers),
        versions="\n            ".join(versions),
        reviewed=escape(coverage["reviewed"]),
    ).encode("utf-8")
