"""Protocol, privacy and packaged runtime checks. All examples are synthetic."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "check-campaign-links" / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))
import campaign_cli
import offline_mcp as server
import package


META = {server.PREFIX + "protocolVersion": server.MODERN,
        server.PREFIX + "clientCapabilities": {}}


def rpc(method, params=None, ident=1, modern=True):
    body = dict(jsonrpc="2.0", method=method, params=dict(params or {}))
    if modern:
        body["params"]["_meta"] = META
    if ident is not None:
        body["id"] = ident
    return body


def call(mode, arguments=None, modern=True):
    if arguments is None:
        arguments = campaign_cli.sample(mode)
    name = next(name for name, check in server.MODES.items() if check == mode)
    return rpc("tools/call", {"name": name, "arguments": arguments}, modern=modern)


def tool_queue():
    common = {"integrationId": "privateAccount", "platform": "bluesky", "state": "QUEUE",
              "content":"privateCopy", "publishDate":"2027-01-08T09:00:00", "note":None, "error":None}
    return {"output":{"posts":[dict(common, id="q01"), dict(common, id="q02", note="privateWarning")]}}


def boot(version=server.LEGACY[0]):
    return [rpc("initialize", {"protocolVersion": version, "capabilities": {},
                               "clientInfo": {"name": "local-test", "version": "1"}},
                modern=False), rpc("notifications/initialized", ident=None, modern=False)]


class MCP(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)

    def exchange(self, *frames, command=None):
        wire = b"".join((f if type(f) is bytes else json.dumps(f).encode()) + b"\n" for f in frames)
        proc = subprocess.run([sys.executable, "-I", "-B", "-S", *(command or [ROOT / "campaign.py", "mcp"])],
                              cwd=self.cwd, input=wire, capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, b"")
        messages = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertTrue(all(m["jsonrpc"] == "2.0" for m in messages))
        return messages

    def test_modern_stateless(self):
        for mode in ("queue", "receipts"):
            message, = self.exchange(call(mode))
            result = message["result"]
            self.assertEqual(result["resultType"], "complete")
            self.assertIn(server.PREFIX + "serverInfo", result["_meta"])
            self.assertFalse(result["isError"])
            report = result["structuredContent"]
            self.assertEqual(report, json.loads(result["content"][0]["text"]))
            self.assertEqual(report["status"], "attention")
            self.assertFalse(report["retry_authorized"])
            self.assertNotIn("example.org", str(report))
            self.assertNotIn("did:plc", str(report))
        self.assertFalse(list(self.cwd.iterdir()))

    def test_legacy_client(self):
        for version in server.LEGACY:
            hello, pong, listing, response = self.exchange(
                *boot(version), rpc("ping", modern=False, ident="ping"),
                rpc("tools/list", modern=False), call("queue", modern=False))
            self.assertEqual(hello["result"]["protocolVersion"], version)
            self.assertEqual((pong["id"], pong["result"]), ("ping", {}))
            self.assertEqual(listing["result"]["tools"], server.TOOLS)
            report = json.loads(response["result"]["content"][0]["text"])
            self.assertEqual(report["counts"]["hold"], 3)
            self.assertNotIn("resultType", response["result"])

    def test_discovery_and_annotations(self):
        discover, listing = self.exchange(rpc("server/discover"), rpc("tools/list"))
        self.assertIn(server.MODERN, discover["result"]["supportedVersions"])
        self.assertEqual(set(discover["result"]["capabilities"]), {"tools"})
        tools = listing["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], list(server.MODES))
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["openWorldHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
            self.assertFalse({"path", "history", "campaign"} & set(tool["inputSchema"]["properties"]))

    def test_redacted_postiz_tool_to_local_scan(self):
        source = tool_queue()
        result, summary, expired = self.exchange(
            call("scan", source), call("scan", dict(source, counts_only=True)),
            call("scan", dict(source, fresh_within_minutes=1, as_of="2010-11-01T13:00:00Z")))
        for item in (result, summary, expired):
            self.assertNotIn("private", str(item))
            self.assertFalse(item["result"]["structuredContent"]["retry_authorized"])
        self.assertFalse(result["result"]["isError"])
        report = result["result"]["structuredContent"]
        self.assertEqual(report["groups"]["same_time"], [["q01", "q02"]])
        self.assertEqual(report["exceptions"]["provider_note"], ["q02"])
        self.assertNotIn("q01", str(summary))
        self.assertTrue(expired["result"]["isError"])
        self.assertEqual(expired["result"]["structuredContent"]["status"], "unusable_time")
        legacy = self.exchange(*boot(), call("scan", source, modern=False))
        self.assertEqual(legacy[-1]["result"]["structuredContent"], report)

    def test_invalid_or_ambiguous_scan_rejected_without_echo(self):
        invalid = [dict(tool_queue(), **{k:v}) for k,v in
                   (("path","private"),("within_minutes",0),("counts_only",1),
                    ("fresh_within_minutes",1),("campaign","private"),("output",{"posts":[{"id":"private"}]}))]
        for message in self.exchange(*(call("scan", obj) for obj in invalid)):
            self.assertNotIn("private", str(message))
            self.assertTrue(message["result"]["isError"])
            self.assertEqual(message["result"]["structuredContent"]["status"], "invalid")

    def test_wrong_version_and_unknown_methods(self):
        frame = rpc("server/discover")
        frame["params"]["_meta"] = {**META, server.PREFIX + "protocolVersion": "2000-01-01"}
        errors = self.exchange(frame, rpc("tools/list", modern=False), rpc("send"),
                               rpc("tools/call", {"name": "resend"}))
        self.assertEqual([m["error"]["code"] for m in errors], [-32022, -32002, -32601, -32602])
        self.assertIn(server.MODERN, errors[0]["error"]["data"]["supported"])

    def test_no_query_or_write_side_effects(self):
        bad = [dict(history="private-file"), dict(path="private-file"), dict(counts_only="yes"),
               dict(fresh_within_minutes=True), dict(fresh_within_minutes=0),
               dict(fresh_within_minutes=None), dict(fresh_within_minutes=10081)]
        packets = self.exchange(*(call("queue", {**campaign_cli.sample("queue"), **x}) for x in bad))
        self.assertEqual(len(packets), len(bad))
        for answer in packets:
            self.assertTrue(answer["result"]["isError"])
            self.assertEqual(answer["result"]["structuredContent"]["status"], "invalid")
            self.assertNotIn("private-file", str(answer))
        self.assertFalse(list(self.cwd.iterdir()))

    def test_bad_frames_and_notifications(self):
        replies = self.exchange(b'{"duplicate":1,"duplicate":2}', b'{"secret":"hidden"',
                                b'\xff', rpc("tools/call", {"data": "a" * server.MAX_FRAME}, ident=87),
                                rpc("tools/call", ident=None),
                                rpc("tools/list", ident="end"))
        self.assertEqual([r["error"]["code"] for r in replies[:-1]], [-32700] * 3 + [-32600])
        self.assertNotIn("hidden", str(replies))
        self.assertEqual(replies[-2]["id"], 87)
        self.assertEqual(replies[-1]["id"], "end")

    def test_unreadable_frame_ends_stream(self):
        process = subprocess.run([sys.executable, "-I", "-B", "-S", ROOT / "campaign.py", "mcp"],
                                 input=b"x" * (server.HARD_LIMIT + 1), cwd=self.cwd,
                                 capture_output=True, timeout=5)
        self.assertEqual((process.returncode, process.stdout, process.stderr), (2, b"", b""))

    def test_non_date_version_and_malformed_init(self):
        msg = rpc("server/discover")
        msg["params"]["_meta"] = {**META, server.PREFIX + "protocolVersion": "draft"}
        malformed = boot()[0]
        malformed["params"]["clientInfo"] = {"name": "incomplete"}
        a, b = self.exchange(msg, malformed)
        self.assertEqual(a["error"]["code"], -32022)
        self.assertEqual(b["error"]["code"], -32602)

    def test_counts_and_clock(self):
        data = dict(campaign_cli.sample("queue"), counts_only=True)
        answer, reject = self.exchange(call("queue", data),
                                       call("queue", dict(data, as_of="2020-01-01T00:00:00Z",
                                                          fresh_within_minutes=1)))
        self.assertNotIn("row01", str(answer))
        self.assertTrue(reject["result"]["isError"])
        self.assertEqual(reject["result"]["structuredContent"]["status"], "unusable_time")

    def test_thread_from_unpacked_bundle_and_command(self):
        package.build(self.cwd)
        name = "check-campaign-links"
        with ZipFile(self.cwd / (name + ".mcpb")) as z:
            z.extractall(self.cwd / "bundle")
        fixture = (ROOT / "examples/bluesky-thread.json").read_bytes()
        args = json.loads(fixture)
        expected = json.loads(subprocess.check_output(
            [sys.executable, "-IBS", ROOT / "skills/verify-bluesky-thread/verify_thread.py"],
            input=fixture, cwd=self.cwd))
        self.assertEqual(expected["by_reason"], {"different_parent": [3], "different_links": [4]})
        for path in (ROOT / "campaign.py", self.cwd / (name + ".pyz")):
            answer = subprocess.run([sys.executable, "-IBS", path, "thread", "--strict"],
                                    input=fixture, capture_output=True, cwd=self.cwd, timeout=7)
            self.assertEqual((answer.returncode, answer.stderr), (1, b""))
            self.assertEqual(json.loads(answer.stdout), expected)
        for command in ([self.cwd / (name + ".pyz"), "mcp"], [self.cwd / "bundle/server/main.py"]):
            good, small, bad = self.exchange(call("thread", args), call("thread", dict(args, counts_only=True)),
                                             call("thread", dict(args, receipts=[{}])), command=command)
            self.assertEqual(good["result"]["structuredContent"], expected)
            self.assertFalse(good["result"]["isError"])
            self.assertEqual(small["result"]["structuredContent"]["by_reason"],
                             {"different_parent": 1, "different_links": 1})
            self.assertTrue(bad["result"]["isError"])
            for version in server.LEGACY:
                hello, report = self.exchange(*boot(version), call("thread", args, modern=False),
                                              command=command)
                self.assertEqual(report["result"]["structuredContent"], expected)

    def test_readme_example(self):
        blocks = (ROOT / "docs/mcp.md").read_text(encoding="utf-8").split("```json\n")[1:]
        config, sample = [json.loads(block.split("```")[0]) for block in blocks]
        self.assertEqual(config["mcpServers"]["check-campaign-links"]["args"][-1], "mcp")
        reply, = self.exchange(call("queue", sample))
        report = reply["result"]["structuredContent"]
        self.assertEqual(report["ids_by_decision"]["hold"], ["r7"])
        self.assertEqual(report["exceptions"]["expected_url_absent"], ["r7"])

    def test_archive_matches_local_tools(self):
        dist = self.cwd / "out"
        package.build(dist)
        self.assertEqual((dist / "server.json").read_bytes(), (ROOT / "server.json").read_bytes())
        with ZipFile(dist / "check-campaign-links.mcpb") as z:
            self.assertIsNone(z.testzip())
            self.assertNotIn("server/local_history.py", z.namelist())
            self.assertNotIn("campaign-checks.sqlite3", z.namelist())
            manifest = json.loads(z.read("manifest.json"))
            self.assertEqual(manifest["version"], server.INFO["version"])
            self.assertEqual([t["name"] for t in manifest["tools"]], list(server.MODES))
            self.assertEqual(manifest["version"], json.loads((ROOT / "plugin.json").read_bytes())["version"])
            z.extractall(self.cwd)
        config = manifest["server"]["mcp_config"]
        self.assertEqual(config["args"][:-1], ["-I", "-B", "-S"])
        executable = config["args"][-1].replace("${__dirname}", str(self.cwd))
        self.assertEqual(Path(executable), self.cwd / manifest["server"]["entry_point"])
        packets = [rpc("tools/list"), call("queue"), call("receipts"), call("scan", tool_queue())]
        expected = self.exchange(*packets)
        self.assertEqual(self.exchange(*packets, command=[executable]), expected)
        self.assertEqual(self.exchange(*packets, command=[dist / "check-campaign-links.pyz", "mcp"]), expected)


if __name__ == "__main__":
    unittest.main()
