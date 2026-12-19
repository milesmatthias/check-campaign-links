"""Read-only local MCP tools. Newline-delimited JSON on stdio only."""

from datetime import datetime, timezone
import json
import sys
from types import SimpleNamespace

import check
from queue_scan import NO_ERROR_FIELD, NO_NOTE_FIELD, POSTIZ_VERSIONS


INFO = {"name": "check-campaign-links", "version": "0.9.0"}
MODERN = "2026-07-28"
LEGACY = ("2025-11-25", "2025-06-18")
PREFIX = "io.modelcontextprotocol/"
CAPABILITIES = {"tools": {"listChanged": False}}
INSTRUCTIONS = ("Scan a redacted Postiz agent result or compare independent approvals with supplied records. "
                "No accounts, URL fetches, changes or retries. A missing record proves no failure.")
MAX_FRAME = check.LIMIT + 4096
HARD_LIMIT = 2 * check.LIMIT


def obj(fields, optional=()):
    return {"type": "object", "properties": fields, "additionalProperties": False,
            "required": [k for k in fields if k not in optional]}


def rows(item, limit, minimum=1):
    return {"type": "array", "minItems": minimum, "maxItems": limit, "items": item}


TEXT = {"type": "string"}
ID = {"type": "string", "pattern": "^[a-zA-Z0-9_-]{1,64}$"}
STAMP = {"type": "string", "description": "ISO 8601 timestamp with UTC offset"}
URL = {"type": "string", "description": "Approved public URL, including exact query parameters"}
SAVED = obj({"id": ID, "content": TEXT, "publishDate": STAMP, "state": TEXT,
             "integration": obj({"id": ID, "providerIdentifier": ID})})
QUEUE = obj({"posts": rows(SAVED, 15000, 0)})
ORIGINAL = obj({"id": ID, "account": ID, "provider": ID, "at": STAMP, "text": TEXT,
                "url": URL, "group": ID}, ("url", "group"))
EXPECTED = obj({"id": ID, "account": {"type": "string", "description": "Expected did:plc account"},
                "from": STAMP, "until": STAMP, "url": URL, "text": TEXT,
                "media": {"type": "string", "enum": ["images", "video"]}}, ("text", "media"))
ATTEMPT = obj({"id": ID, "state": {"type": "string", "enum": ["error", "accepted", "published", "unknown"]},
               "uri": {"type": ["string", "null"], "description": "Known at:// post URI, or null if unknown"}})
POST = {"type": "object", "description": "Supplied getPosts entry with uri, author.did, record and facets"}
MINUTES = {"type": "integer", "minimum": 1, "maximum": 10080}
OPTIONS = {
    "counts_only": {"type": "boolean", "description": "Omit job IDs"},
    "fresh_within_minutes": {**MINUTES, "description": "For current decisions, limit snapshot age by local UTC clock"},
}


def tool(name, description, fields, optional=()):
    return {"name": name, "description": description,
            "annotations": {"readOnlyHint": True, "destructiveHint": False,
                            "idempotentHint": True, "openWorldHint": False},
            "inputSchema": obj({**fields, **OPTIONS}, (*optional, *OPTIONS))}


NOTICE = {"type": ["string", "null"]}
AGENT_POST = obj({
    "id": ID, "integrationId": ID, "platform": ID,
    "publishDate": {"type": "string", "description": "UTC seconds as returned by postsListTool, e.g. 2027-01-08T09:00:00",
                    "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$"},
    "state": {"type": "string", "enum": ["QUEUE", "DRAFT", "ERROR", "PUBLISHED"]},
    "content": TEXT, "error": NOTICE, "note": NOTICE,
    "integrationName": TEXT, "integrationPicture": NOTICE, "group": TEXT, "settings": {},
}, ("error", "note", "integrationName", "integrationPicture", "group", "settings"))


def notice_contract(versions, fields):
    """The default still requires notices. Exact older versions omit specific keys."""
    def on_rows(rule):
        return {"properties": {"output": {"properties": {"posts": {"items": rule}}}}}
    return {
        "if": {"required": ["postiz_version"], "properties": {"postiz_version": {"enum": list(versions)}}},
        "then": on_rows({"properties": {k: False for k in fields}}),
        "else": on_rows({"required": [k for k in fields if k != "integrationPicture"]}),
    }


CREATE_PART = obj({"content": TEXT, "image": {"type": "array", "items": {}},
                   "delay": {"type": "integer", "minimum": 0}}, ("image", "delay"))
CREATE_POST = obj({"integration": obj({"id": ID}), "value": rows(CREATE_PART, 500), "settings": {}}, ("settings",))
SCHEDULE = obj({"type": {"type": "string", "enum": ["schedule"]}, "date": STAMP, "posts": rows(CREATE_POST, 100),
                "tags": {"type": "array", "items": {}}, "shortLink": {"type": "boolean"}, "creationMethod": TEXT},
               ("tags", "shortLink", "creationMethod"))


THREAD_PLAN = obj({
    "account": {"type": "string", "description": "Approved did:plc for the entire thread"},
    "from": STAMP, "until": STAMP,
    "parts": rows(obj({"text": TEXT, "links": rows(URL, 50, 0)}), 25, 2),
})
THREAD_RECEIPT = {"type": ["object", "null"], "description":
                  "Ordered AT URI and optional CID as {uri, cid}, or null for an unknown slot. "
                  "A provider postId containing an AT URI or a post/reply action with result.uri also works."}

TOOLS = [
    tool("audit_postiz_queue",
         "Find lost links, changed UTM tags, accounts, times or copy in a saved Postiz queue. "
         "Match approved and saved posts by stable ID. Supply url to check the exact link. "
         "Optional previous snapshot shows corrections. No publishing.",
         {"as_of": STAMP, "approved": rows(ORIGINAL, 5000), "response": QUEUE,
          "previous": obj({"as_of": STAMP, "response": QUEUE})}, ("previous",)),
    tool("check_bluesky_records",
         "Compare known Bluesky post URIs with supplied records before considering a retry. "
         "Match the author, time and actual link target. Missing evidence never permits a retry.",
         {"as_of": STAMP, "observed_at": STAMP, "max_age_minutes": MINUTES,
          "expected": rows(EXPECTED, 25), "attempts": rows(ATTEMPT, 125, 0),
          "response": obj({"posts": rows(POST, 25, 0)})}),
    tool("scan_postiz_queue",
         "Check a proposed Postiz post for repeat copy before scheduling or scan a saved queue for duplicates. "
         "Supply redacted postsListTool output. Add candidate to focus on one proposed post. "
         "repeat_days checks wording ignoring case, spacing and stand-alone web links. Keep error and note signals. "
         "After a Postiz timeout, supply attempt for each channel's possible records. Hold all retries.",
         {"output": obj({"posts": rows(AGENT_POST, 15000, 0)}), "as_of": STAMP,
          "postiz_version": {"type": "string", "enum": list(POSTIZ_VERSIONS),
                             "description": "Exact stock export version. Omit if unknown. 2.24.0 and 2.25.0 omit error. "
                                            "Releases listed before 2.27.0 omit note and integrationPicture. Never fill in missing fields."},
          "within_minutes": {"type": "integer", "minimum": 1, "maximum": 1440},
          "attempt": {**SCHEDULE, "description": "Redacted schedule request. Keep distinct integration IDs and "
                      "first post content. Omit candidate, within_minutes and repeat_days. No secrets or private media."},
          "candidate": {**obj({"integrationId": ID, "platform": ID, "publishDate": STAMP, "content": TEXT}),
                        "description": "One proposed post with an explicit UTC offset. Compare only that post."},
          "repeat_days": {"type": "integer", "minimum": 1, "maximum": 90,
                          "description": "Days before and after, inclusive. Defaults to 7 with candidate. Otherwise opt in."}},
         ("as_of", "within_minutes", "candidate", "repeat_days", "attempt", "postiz_version")),
    tool("verify_bluesky_thread",
         "Verify one Bluesky thread from 2–25 approved parts, ordered send receipts and saved getPosts output. "
         "Check links, reply order and root and parent versions. Never send or retry.",
         {"plan": THREAD_PLAN, "receipts": rows(THREAD_RECEIPT, 25, 0),
          "response": obj({"posts": rows(POST, 25, 0)}), "observed_at": STAMP}),
]
SCAN_SCHEMA = next(t["inputSchema"] for t in TOOLS if t["name"] == "scan_postiz_queue")
SCAN_SCHEMA["allOf"] = [
    notice_contract(NO_ERROR_FIELD, ("error",)),
    notice_contract(NO_NOTE_FIELD, ("note", "integrationPicture")),
    {"if": {"required": ["fresh_within_minutes"]}, "then": {"required": ["as_of"]}},
    {"if": {"required": ["attempt"]},
     "then": {"properties": {"candidate": False, "within_minutes": False, "repeat_days": False}}},
]


MODES = {"audit_postiz_queue": "queue", "check_bluesky_records": "receipts",
         "scan_postiz_queue": "scan", "verify_bluesky_thread": "thread"}


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def execute(name, arguments, compare):
    try:
        data = dict(arguments)
        counts = data.pop("counts_only", False)
        age = data.pop("fresh_within_minutes", None)
        check.require(type(counts) is bool)
        if "fresh_within_minutes" in arguments:
            check.require(type(age) is int and 1 <= age <= 10080)
        if MODES[name] == "thread":
            from verify_thread import evaluate
            report = evaluate(data, counts, age, datetime.now(timezone.utc))
        elif MODES[name] == "scan":
            from queue_scan import scan_tool
            if "postiz_version" in data:
                check.require(type(data["postiz_version"]) is str)
            version = data.pop("postiz_version", None)
            report = scan_tool(data, counts, age, datetime.now(timezone.utc), version)
        else:
            options = SimpleNamespace(mode=MODES[name], counts_only=counts, fresh_within=age)
            report = compare(options, data, datetime.now(timezone.utc))
    except (ValueError, TypeError, OverflowError, RecursionError, KeyError):
        report = {"status": "invalid", "retry_authorized": False,
                  "next": "Check field names, stable IDs and timestamps. Use redacted JSON records only."}
    return {"content": [{"type": "text", "text": encode(report)}],
            "structuredContent": report,
            "isError": report["status"] in ("invalid", "time_passed", "unusable_time")}


def error(request_id, code, message, data=None):
    problem = {"code": code, "message": message}
    if data is not None:
        problem["data"] = data
    answer = {"jsonrpc": "2.0", "error": problem}
    if request_id is not None:
        answer["id"] = request_id
    return answer


class Connection:
    def __init__(self, compare):
        self.compare = compare
        self.version = None
        self.ready = False

    def handle(self, request):
        if (type(request) is not dict or request.get("jsonrpc") != "2.0"
                or type(request.get("method")) is not str):
            return error(None, -32600, "Invalid request")
        method = request["method"]
        if "id" not in request:
            if method == "notifications/initialized" and self.version:
                self.ready = True
            return None
        ident = request["id"]
        if type(ident) not in (int, str):
            return error(None, -32600, "Invalid request ID")
        params = request.get("params", {})
        if type(params) is not dict or type(params.get("_meta", {})) is not dict:
            return error(ident, -32602, "Invalid parameters")
        meta = params.get("_meta", {})
        modern = PREFIX + "protocolVersion" in meta
        if modern:
            requested = meta[PREFIX + "protocolVersion"]
            if type(requested) is not str:
                return error(ident, -32602, "Invalid protocol version")
            if requested != MODERN:
                return error(ident, -32022, "Unsupported protocol version",
                             {"supported": [MODERN, *LEGACY], "requested": requested})
            if type(meta.get(PREFIX + "clientCapabilities")) is not dict:
                return error(ident, -32602, "Client capabilities required")

        if modern and method == "server/discover":
            result = {"supportedVersions": [MODERN, *LEGACY], "capabilities": CAPABILITIES,
                      "instructions": INSTRUCTIONS}
        elif not modern and method == "initialize":
            version = params.get("protocolVersion")
            client = params.get("clientInfo")
            if (type(version) is not str or type(params.get("capabilities")) is not dict
                    or type(client) is not dict or type(client.get("name")) is not str
                    or type(client.get("version")) is not str):
                return error(ident, -32602, "Invalid initialization")
            self.version = version if version in LEGACY else LEGACY[0]
            self.ready = False
            result = {"protocolVersion": self.version, "capabilities": CAPABILITIES,
                      "serverInfo": INFO, "instructions": INSTRUCTIONS}
        elif not modern and method == "ping":
            result = {}
        elif not modern and not self.ready:
            return error(ident, -32002, "Initialize first or provide request metadata")
        elif method == "tools/list":
            if "cursor" in params:
                return error(ident, -32602, "This tool list has no next page")
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name = params.get("name")
            arguments = params.get("arguments", {})
            if type(name) is not str or name not in MODES or type(arguments) is not dict:
                return error(ident, -32602, "Unknown tool or invalid arguments")
            result = execute(name, arguments, self.compare)
        else:
            return error(ident, -32601, "Method not found")

        if modern:
            result["resultType"] = "complete"
            result["_meta"] = {PREFIX + "serverInfo": INFO}
            if method in ("tools/list", "server/discover"):
                result.update(cacheScope="public", ttlMs=60000)
        return {"jsonrpc": "2.0", "id": ident, "result": result}


def serve(compare):
    connection = Connection(compare)
    source = sys.stdin.buffer
    while line := source.readline(HARD_LIMIT + 1):
        if len(line) > HARD_LIMIT:
            # A partial frame cannot be correlated reliably. Disconnect promptly
            # so a client never waits on an unidentifiable response.
            return 2
        try:
            frame = json.loads(line.decode("utf-8"), object_pairs_hook=check.unique,
                               parse_constant=check.invalid)
            if len(line) > MAX_FRAME:
                if type(frame) is dict and "method" in frame and "id" not in frame:
                    continue
                ident = frame.get("id") if type(frame) is dict else None
                reply = error(ident if type(ident) in (int, str) else None,
                              -32600, "Request too large. Check a smaller batch.")
            else:
                reply = connection.handle(frame)
        except (ValueError, OverflowError, RecursionError):
            reply = error(None, -32700, "Parse error")
        if reply is not None:
            try:
                sys.stdout.buffer.write(encode(reply).encode("ascii") + b"\n")
                sys.stdout.buffer.flush()
            except BrokenPipeError:
                return 0
    return 0
