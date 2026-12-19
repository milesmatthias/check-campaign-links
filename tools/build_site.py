"""Build a static product page and self-contained Agent Skills indexes. No deployment."""
import argparse
from datetime import datetime, timezone
from copy import deepcopy
import json
from hashlib import sha256
from pathlib import Path
from string import Template
import subprocess
import sys

import alt_guide
import package
import package_plugin
import webhook_guide


NAME = package.NAME
ORIGIN = "https://softwarebymiles.com"
SCHEMA = "https://schemas.agentskills.io/discovery/0.2.0/schema.json"
STATIC = ("site/index.html", "site/style.css", "site/examples.js", "site/postiz-tools.mjs", "site/llms.txt",
          "assets/icon.svg", "assets/icon.png", "server.json", "site/sitemap.xml")


def put_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


def reference_modules(read):
    """Package the same public data for on-demand browser imports, without network APIs."""
    def export(name, path):
        # Parse as JSON data even for names like "__proto__". No executable substitutions.
        compact = json.dumps(json.loads(read(path)), separators=(",", ":"), allow_nan=False)
        return f"export const {name} = JSON.parse({json.dumps(compact)});\n".encode("ascii")

    return {
        "postiz-alt-text/release-data.mjs": (export("table", "site/alt/coverage.json")
                                             + export("index", "site/alt/sources.json")),
        "postiz-webhook/release-data.mjs": export("table", "site/webhook/postiz-webhook.json"),
    }


def put_json(path, obj):
    put_file(path, (json.dumps(obj, indent=2) + "\n").encode())


def public_file(name):
    path = package.ROOT / name
    if path.is_symlink() or not path.resolve().is_relative_to(package.ROOT):
        raise ValueError("A site asset leaves the project")
    return path.read_bytes()


def example(directory, filename, payload, mode, expected_code):
    command = [sys.executable, "-B", "-S", str(package.ROOT / "campaign.py"), mode, "--strict"]
    output = subprocess.run(command, input=json.dumps(payload).encode(), capture_output=True, timeout=15)
    if output.returncode != expected_code:
        raise ValueError("Check the example and update the guide before releasing")
    result = json.loads(output.stdout)
    if result.get("retry_authorized") is not False or result.get("time_basis") != "supplied":
        raise ValueError("Expected a historical read-only example")
    put_json(directory / (filename + ".json"), payload)
    put_json(directory / (filename + "-result.json"), result)


def guides(page):
    template = Template(public_file("site/guide.html").decode())
    pages = (
        ("thread", "bluesky-thread", "How do I verify a Bluesky thread?",
         "Check Bluesky reply order, missing posts and changed links with a saved getPosts response and ordered receipts. Works offline."),
        ("timeout", "postiz-timeout", "Postiz timed out. Should I retry the batch?",
         "Compare a saved Postiz scheduling request with posts:list after ECONNRESET. Check each channel for a possible write before retrying."),
        ("connector", "postiz-connector", "Why does Postiz reject the integrationList format?",
         "Check missing reconnectSuggested, note and integrationPicture fields across 18 Postiz releases. Scan a saved postsListTool result offline."),
        ("scan", "postiz-duplicates", "How do I find duplicate scheduled posts in Postiz?",
         "Check a proposed post against a saved Postiz list before scheduling. Find repeat copy and time conflicts locally. No account access or upload."),
        ("postiz", "postiz-empty-reply", "Why did Postiz lose the link in my X reply?",
         "Check an empty X reply in a saved Postiz thread. Two example files show how to catch the missing link and verify a correction."),
        ("bluesky", "bluesky-retry", "Should I retry a failed Bluesky post?",
         "Check a known AT URI before retrying. Replay a sender error, a changed campaign tag and an unresolved post with sample Bluesky records."),
    )
    for key, slug, title, description in pages:
        html = template.substitute(title=title, description=description, slug=slug,
                                   body=public_file("site/" + key + ".html").decode().strip())
        put_file(page / slug / "index.html", html.encode())
    initial = json.loads(public_file("examples/empty-reply.json"))
    fixed = deepcopy(initial)
    fixed["previous"] = {"as_of": initial["as_of"], "response": initial["response"]}
    fixed["as_of"] = "2026-09-10T12:05:00Z"
    original, = (r for r in initial["approved"] if r["id"] == "reply")
    row, = (r for r in fixed["response"]["posts"] if r["id"] == "reply")
    row["content"] = original["text"]
    example(page / "postiz-empty-reply", "empty-reply", initial, "queue", 1)
    example(page / "postiz-empty-reply", "restored-reply", fixed, "queue", 0)
    example(page / "bluesky-retry", "bluesky-records",
            json.loads(public_file("skills/" + NAME + "/references/receipts.json")), "receipts", 1)


def queue_example(page):
    folder = page / "postiz-duplicates"
    program = package.calendar_files()["audit_calendar.py"]
    put_file(folder / "audit_calendar.py", program)
    put_file(folder / "audit_calendar.py.sha256", (sha256(program).hexdigest() + "  audit_calendar.py\n").encode())
    rows = [("A1", "09:00", "Winter menu", "coffee"), ("A2", "09:30", "Winter menu", "coffee"),
            ("A3", "09:30", "Holiday hours", "coffee"), ("A4", "09:00", "Winter menu", "tea")]
    posts = [{"id": key, "content": text, "state": "QUEUE", "publishDate": f"2027-01-08T{at}:00Z",
              "integration": {"id": account, "providerIdentifier": "bluesky"}}
             for key, at, text, account in rows]
    payload = {"posts": posts}
    command = [sys.executable, "-I", "-B", "-S", str(folder / "audit_calendar.py"), "--scan", "--strict"]
    run = subprocess.run(command, input=json.dumps(payload).encode(), capture_output=True, timeout=10)
    if run.returncode != 1 or run.stderr:
        raise ValueError("Expected a local queue review")
    report = json.loads(run.stdout)
    if report["groups"] != {"same_time": [["A2", "A3"]], "repeated_queued_text": [["A1", "A2"]]}:
        raise ValueError("Review the duplicate post example")
    put_json(folder / "queue.json", payload)
    put_json(folder / "scan-result.json", report)
    tool_example = public_file("skills/check-campaign-links/references/postiz-tool.json")
    trial = subprocess.run([*command, "--postiz-tool"], input=tool_example, capture_output=True, timeout=10)
    if trial.returncode != 1 or trial.stderr or json.loads(trial.stdout)["groups"] != report["groups"]:
        raise ValueError("Review the postsListTool example")
    put_file(folder / "postiz-tool.json", tool_example)
    candidate = public_file("examples/candidate.json")
    put_file(folder / "candidate.json", candidate)
    args = {**json.loads(tool_example), "candidate": json.loads(candidate)}
    proposal = subprocess.run([*command, "--postiz-tool", "--candidate", str(folder / "candidate.json")],
                              input=tool_example, capture_output=True, timeout=10)
    agent = subprocess.run([sys.executable, "-IBS", str(package.ROOT / "campaign.py"), "scan", "--strict"],
                           input=json.dumps(args).encode(), capture_output=True, timeout=10)
    if any(result.returncode != 1 or result.stderr for result in (proposal, agent)):
        raise ValueError("Review both proposed post commands")
    result = json.loads(proposal.stdout)
    if (result != json.loads(agent.stdout) or result["warnings"] != {"repeat_queued_before": ["A1", "A2"]}
            or result["unresolved"] or result["retry_authorized"] or result["range_verified"]):
        raise ValueError("Review the proposed post example")
    put_json(folder / "preflight.json", args)
    put_json(folder / "preflight-result.json", result)


def timeout_example(page):
    folder = page / "postiz-timeout"
    request = public_file("examples/timeout-attempt.json")
    saved = public_file("examples/timeout-list.json")
    put_file(folder / "attempt.json", request)
    put_file(folder / "list.json", saved)
    script = page / "postiz-duplicates" / "audit_calendar.py"
    full = subprocess.run([sys.executable, "-IBS", str(script), "--scan", "--attempt",
                           str(folder / "attempt.json"), "--strict"], input=saved, capture_output=True, timeout=10)
    # postsListTool flattens the integration and loses release references and fractional seconds.
    posts = []
    for row in json.loads(saved)["posts"]:
        integration = row["integration"]
        at = datetime.fromisoformat(row["publishDate"].replace("Z", "+00:00")).astimezone(timezone.utc)
        posts.append(dict(id=row["id"], integrationId=integration["id"], platform=integration["providerIdentifier"],
                          publishDate=at.strftime("%Y-%m-%dT%H:%M:%S"), state=row["state"], content=row["content"],
                          error=row.get("error"), note=None))
    args = {"attempt": json.loads(request), "output": {"posts": posts}}
    agent = subprocess.run([sys.executable, "-IBS", str(package.ROOT / "campaign.py"), "scan", "--strict"],
                           input=json.dumps(args).encode(), capture_output=True, timeout=10)
    for run in (full, agent):
        if run.returncode != 1 or run.stderr:
            raise ValueError("Review the lost response example")
        report = json.loads(run.stdout)
        ids = [[r["id"] for r in t["records"]] for t in report["targets"]]
        if (ids != [["Q1"], ["S2"], ["X3"], ["F4", "F5"], []] or report["decision"] != "hold_retry"
                or report["retry_authorized"] or report["delivery_verified"] or report["attempt_confirmed"]):
            raise ValueError("Review the per-destination evidence")
    put_json(folder / "result.json", json.loads(full.stdout))
    put_json(folder / "agent-input.json", args)
    put_json(folder / "agent-result.json", json.loads(agent.stdout))

    # A reader with a single directory download should be able to reproduce both outcomes.
    files = package.timeout_files()
    program = folder / "check_timeout.py"
    put_file(program, files[program.name])
    tool = (json.dumps(args["output"], indent=2, ensure_ascii=False) + "\n").encode()
    for raw, flags, expected in [(saved, [], full), (tool, ["--postiz-tool"], agent)]:
        result = subprocess.run([sys.executable, "-IBS", str(program), "--attempt",
                                 str(folder / "attempt.json"), "--strict", *flags],
                                input=raw, capture_output=True, timeout=10)
        if result.returncode != 1 or result.stderr or json.loads(result.stdout) != json.loads(expected.stdout):
            raise ValueError("Check the offline timeout example against both full programs")
    kit = folder / "postiz-timeout.zip"
    files.update({name: (folder / name).read_bytes() for name in
                  ("attempt.json", "list.json", "result.json", "agent-input.json", "agent-result.json")})
    files["tool-list.json"] = tool
    files["README.md"] = public_file("site/timeout-kit.md")
    digest = package.archive(kit, files)
    for file, checksum in [(kit, digest), (program, sha256(files[program.name]).hexdigest())]:
        put_file(file.with_suffix(file.suffix + ".sha256"), f"{checksum}  {file.name}\n".encode("ascii"))


def thread_example(page):
    folder = page / "bluesky-thread"
    program = package.thread_files()["verify_thread.py"]
    put_file(folder / "verify_thread.py", program)
    put_file(folder / "verify_thread.py.sha256", (sha256(program).hexdigest() + "  verify_thread.py\n").encode())
    raw = public_file("examples/bluesky-thread.json")
    data = json.loads(raw)
    put_file(folder / "thread.json", raw)
    put_json(folder / "plan.json", data["plan"])
    put_json(folder / "receipts.json", data["receipts"])
    put_json(folder / "readback.json", data["response"])
    sample = subprocess.run([sys.executable, "-IBS", str(folder / "verify_thread.py"), "--strict"],
                            input=raw, capture_output=True, timeout=10)
    if sample.returncode != 1 or sample.stderr:
        raise ValueError("Unexpected thread example status")
    result = json.loads(sample.stdout)
    if result["by_reason"] != {"different_parent": [3], "different_links": [4]} or result["retry_authorized"]:
        raise ValueError("Review the thread example")
    put_json(folder / "thread-result.json", result)


def connector_example(page):
    folder = page / "postiz-connector"
    data = public_file("examples/postiz-2-26-2.json")
    flags = ["--postiz-version", "2.26.2", "--strict"]
    command = [sys.executable, "-I", "-B", "-S"]
    full = subprocess.run([*command, str(page / "postiz-duplicates" / "audit_calendar.py"),
                           "--scan", "--postiz-tool", *flags], input=data, capture_output=True, timeout=10)
    direct = subprocess.run([*command, str(package.ROOT / "campaign.py"), "scan", *flags],
                            input=data, capture_output=True, timeout=10)
    if any(p.returncode != 1 or p.stderr for p in (full, direct)):
        raise ValueError("Review the 2.26.2 example")
    result = json.loads(full.stdout)
    if (result != json.loads(direct.stdout) or result["status"] != "attention"
            or result["unavailable_fields"] != ["note", "integrationPicture"]
            or result["groups"]["repeated_queued_text"] != [["q1", "q2"]]
            or result["exceptions"]["provider_error"] != ["e3"] or result["retry_authorized"]):
        raise ValueError("Review the evidence and retry decision")
    put_file(folder / "versions.json", public_file("site/postiz-versions.json"))
    put_file(folder / "postiz-2-26-2.json", data)
    put_json(folder / "arguments.json", {**json.loads(data), "postiz_version": "2.26.2"})
    put_json(folder / "result.json", result)


def build(output):
    # Never mix local artifacts, credentials or stale archives into a publishable tree.
    output.mkdir(parents=True, exist_ok=False)
    page = output / NAME
    for name in STATIC:
        put_file(page / Path(name).name, public_file(name))
    put_file(output / "_headers", public_file("site/_headers"))
    guides(page)
    for name, data in reference_modules(public_file).items():
        put_file(page / name, data)
    lookup = page / "postiz-alt-text"
    put_file(lookup / "index.html", alt_guide.render(public_file))
    for name in ("index.md", "coverage.json", "sources.json", "guide.css", "guide.js"):
        put_file(lookup / name, public_file("site/alt/" + name))
    # Standalone fixtures. Keep these separate from versioned skill and MCP bundles.
    webhook = page / "postiz-webhook"
    put_file(webhook / "index.html", webhook_guide.render(public_file))
    for name in ("index.md", "postiz-webhook.json", "webhook.css", "webhook.js"):
        put_file(webhook / name, public_file("site/webhook/" + name))
    length = page / "postiz-bluesky-length"
    checksums = []
    for name in ("index.html", "length.css", "index.md", "postiz_bluesky.py",
                 "schedule.json", "result.json"):
        data = public_file("site/length/" + name)
        put_file(length / name, data)
        if name.endswith((".py", ".json")):
            checksums.append(f"{sha256(data).hexdigest()}  {name}")
    put_file(length / "sha256.txt", ("\n".join(checksums) + "\n").encode("ascii"))
    for name in ("index.html", "check.css", "editor.mjs", "count.mjs", "names.mjs", "index.md"):
        put_file(length / "check" / name, public_file("site/length/check/" + name))
    calendar = page / "postiz-calendar"
    for name in ("index.html", "calendar.css", "calendar.mjs", "index.md", "cases.json", "postiz-day.mjs"):
        put_file(calendar / name, public_file("site/calendar/" + name))
    kit = {name: (calendar / name).read_bytes() for name in ("index.md", "cases.json", "postiz-day.mjs")}
    kit["LICENSE"] = public_file("LICENSE")
    bundle = calendar / "postiz-calendar.zip"
    hashes = [f"{package.archive(bundle, kit)}  {bundle.name}"] + [
        f"{sha256(data).hexdigest()}  {name}" for name, data in kit.items() if name != "LICENSE"
    ]
    put_file(calendar / "sha256.txt", ("\n".join(hashes) + "\n").encode("ascii"))
    receipts = page / "tiktok-post-id"
    for name in ("index.html", "example.css", "example.js", "index.md", "cases.json",
                 "read-status.mjs", "read-status.test.mjs"):
        put_file(receipts / name, public_file("site/tiktok/" + name))
    suite = {name: (receipts / name).read_bytes()
             for name in ("index.md", "cases.json", "read-status.mjs", "read-status.test.mjs")}
    suite["LICENSE"] = public_file("LICENSE")
    bundle = receipts / "tiktok-post-id-tests.zip"
    digest = package.archive(bundle, suite)
    hashes = [f"{digest}  {bundle.name}"] + [
        f"{sha256(data).hexdigest()}  {name}" for name, data in suite.items() if name != "LICENSE"
    ]
    put_file(receipts / "sha256.txt", ("\n".join(hashes) + "\n").encode("ascii"))
    queue_example(page)
    connector_example(page)
    timeout_example(page)
    thread_example(page)
    put_file(output / "llms.txt", public_file("site/domain-llms.txt"))
    for document, directory in (("overview", page), ("scan", page / "postiz-duplicates"),
                                ("connector", page / "postiz-connector"),
                                ("timeout", page / "postiz-timeout"),
                                ("thread", page / "bluesky-thread"),
                                ("postiz", page / "postiz-empty-reply"),
                                ("bluesky", page / "bluesky-retry")):
        put_file(directory / "index.md", public_file("site/" + document + ".md"))
    skill = package.skill_files()
    plugin_name = NAME + "-plugin.zip"
    plugin_hash = package_plugin.build(page / plugin_name, skill)
    put_file(page / "plugin-sha256.txt", (plugin_hash + "  " + plugin_name + "\n").encode("ascii"))
    folder = page / "skills"
    folder.mkdir()
    modern = {"$schema": SCHEMA, "skills": []}
    for expected, files in ((NAME, skill), (package.CALENDAR, package.calendar_files()),
                            (package.TIMEOUT, package.timeout_files()), (package.THREAD, package.thread_files()),
                            (package.LENGTH, package.length_files()),
                            (package.WEBHOOK, package.guide_files(package.WEBHOOK))):
        front = files["SKILL.md"].decode("utf-8").split("---", 2)[1].splitlines()
        name, = [s.removeprefix("name: ") for s in front if s.startswith("name: ")]
        desc, = [s.removeprefix("description: ") for s in front if s.startswith("description: ")]
        if name != expected or not 1 <= len(desc.strip()) <= 1024:
            raise ValueError("Check the skill name and description")
        # Discovery readers need SKILL.md at the archive root.
        plain = folder / "skill.zip"
        digest = package.archive(plain, files)
        archive = folder / (name + "-" + digest + ".zip")
        plain.rename(archive)
        entry = {"name": name, "description": desc}
        modern["skills"].append(dict(entry, type="archive",
            url=ORIGIN + "/" + archive.relative_to(output).as_posix(), digest="sha256:" + digest))
    # The legacy per-file route is specific to the original skill.
    legacy = {"skills": [dict(name=NAME, description=modern["skills"][0]["description"], files=list(skill))]}
    for base in (output, page):
        well_known = base / ".well-known"
        put_json(well_known / "agent-skills" / "index.json", modern)
        put_json(well_known / "skills" / "index.json", legacy)
        for file, content in skill.items():
            put_file(well_known / "skills" / NAME / file, content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new output directory")
    build(parser.parse_args().output)
