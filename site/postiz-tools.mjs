// Public reference lookups. Only fixed site resources can be requested.
// No URL, ID, post text, account information or credentials are needed.
const channels = [
  "pinterest", "slack", "linkedin", "linkedin-page", "instagram", "instagram-standalone",
  "bluesky", "x", "facebook", "threads", "mastodon", "mastodon-custom", "tumblr"
];
const cases = ["distinct_ids", "missing_provider_id", "test_button"];
const version = {
  type: "string",
  description: "Exact matching stock Postiz worker release for a new workflow, e.g. 2.30.0. " +
    "Do not infer from the CLI, a hosted service, a backport or a mixed installation."
};
const unknown = reason => ({status: "unknown", reason, action: "Hold and verify separately."});
const source = (commit, path, [a, b]) =>
  "https://github.com/gitroomhq/postiz-app/blob/" + commit + "/" + path + "#L" + a + "-L" + b;

function valid(args, required, optional = []) {
  return args && typeof args === "object" && !Array.isArray(args) &&
    Object.keys(args).every(k => required.includes(k) || optional.includes(k)) &&
    required.every(k => Object.hasOwn(args, k)) && typeof args.version === "string" &&
    /^v?[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}$/.test(args.version);
}

async function altText(args) {
  if (!valid(args, ["version", "channel"], ["alt_units", "has_post_token"]) ||
      !channels.includes(args.channel) ||
      (Object.hasOwn(args, "has_post_token") && typeof args.has_post_token !== "boolean") ||
      (Object.hasOwn(args, "alt_units") && (!Number.isSafeInteger(args.alt_units) || args.alt_units < 1))) {
    return unknown("invalid_input");
  }
  const release = args.version.replace(/^v/, "");
  try {
    const {default: table} = await import("./postiz-alt-text/coverage.json", {with: {type: "json"}});
    if (!table.versions.includes(release)) return unknown("unreviewed_release");
    if (release === "2.25.2" && args.has_post_token !== false) {
      return {...unknown("check_post_token"), note: table.inputs.tags};
    }
    const channel = table.channels[args.channel];
    const status = channel.versions[release];
    if (!["mapped", "capped", "empty", "omitted"].includes(status)) return unknown("unreviewed_channel");
    const {default: index} = await import("./postiz-alt-text/sources.json", {with: {type: "json"}});
    if (table.reviewed !== index.reviewed) return unknown("source_mismatch");
    const row = index.versions[release];
    const link = (key, n) => {
      const file = index.files[row.proof[key]];
      return source(row.commit, file.path, file.lines[n]);
    };
    const key = channel.shared || args.channel;
    const sources = [link(key, 0)];
    const result = {
      version: release, channel: args.channel, status, rule: table.rules[status],
      scope: table.scope, sources, checked: table.reviewed,
      action: "Verify the saved description and the published image separately."
    };
    if (channel.shared) sources.push(link(args.channel, 0));
    if (status === "empty" || status === "omitted") {
      result.action = "Hold if the description is required. " + channel.note;
    } else if (channel.max_utf16_if_mapped) {
      result.limit_utf16 = channel.max_utf16_if_mapped;
      sources.push(link(key, 1));
      if (!Object.hasOwn(args, "alt_units")) {
        result.length = "unknown";
        result.action = "Check the approved description's UTF-16 length before relying on the mapping.";
      } else if (args.alt_units > result.limit_utf16) {
        result.length = channel.over_limit === "slice" ? "truncated" : "can_fail_validation";
        result.action = "Hold for an approved edit. Do not cut the description automatically.";
      } else {
        result.length = "within_source_limit";
      }
    }
    return result;
  } catch {
    return unknown("reference_unavailable");
  }
}

async function webhook(args) {
  if (!valid(args, ["version", "scenario"]) || !cases.includes(args.scenario)) {
    return unknown("invalid_input");
  }
  const release = args.version.replace(/^v/, "");
  try {
    const {default: table} = await import("./postiz-webhook/postiz-webhook.json", {with: {type: "json"}});
    const row = table.releases[release];
    if (!row) return unknown("unreviewed_release");
    const link = key => {
      const kind = key.split("_", 1)[0];
      return source(row.commit, table.paths[kind === "flow" ? row.workflow : kind], row.lines[key]);
    };
    const result = {
      version: release, scenario: args.scenario, retry_authorized: false, checked: table.checked,
      scope: table.scope, action: table.action
    };
    if (args.scenario === "test_button") {
      return {...result, status: "sample_only", sources: [link("ui_test"), link("test_endpoint")],
        rule: "The UI can show green before sending two fixed rows. This skips the post lookup. " +
          "Inspect the receiver response for the test. It cannot prove delivery."};
    }
    result.sources = [link("flow_send"), link("store_lookup")];
    if (args.scenario === "missing_provider_id") {
      const internal = row.group === "internal_if_missing";
      result.status = internal ? "uses_internal_root" : "missing_id_unresolved";
      result.rule = internal ? "If notification runs, a falsy first provider ID gives the lookup the internal root ID." :
        "This workflow passes the provider ID as supplied. It does not switch to the internal ID when it is missing.";
    } else {
      const firstOnly = row.group === "internal_only";
      result.status = firstOnly ? "empty_array_possible" : "channel_lookup_on_miss";
      result.rule = firstOnly ? table.groups.internal_only : table.groups.channel_fallback;
      result.assumptions = "Distinct IDs, no internal ID collision and one eligible root on that integration at lookup.";
    }
    return result;
  } catch {
    return unknown("reference_unavailable");
  }
}

export const tools = [
  {
    name: "lookup_postiz_alt_text",
    description: "Check Postiz image alt text by channel for one uploaded JPEG on a new feed post. " +
      "Returns source links and possible omission, truncation or validation failure. No image or copy needed.",
    inputSchema: {
      type: "object", additionalProperties: false, required: ["version", "channel"],
      properties: {
        version,
        channel: {type: "string", enum: channels, description: "Exact publishing channel."},
        alt_units: {type: "integer", minimum: 1, description: "Optional UTF-16 length of approved nonempty alt text. Omit if unknown."},
        has_post_token: {type: "boolean", description: "On 2.25.2, does the description contain a literal (post:...) reference? Omit if unknown."}
      }
    },
    annotations: {readOnlyHint: true},
    execute: altText
  },
  {
    name: "explain_postiz_webhook",
    description: "Diagnose a Postiz webhook empty array, missing provider ID or green test button. " +
      "Returns the source for this release. Never authorizes a retry. No post IDs or webhook payload needed.",
    inputSchema: {
      type: "object", additionalProperties: false, required: ["version", "scenario"],
      properties: {
        version, scenario: {type: "string", enum: cases,
          description: "Choose distinct_ids for an empty array with different internal and platform IDs, " +
            "missing_provider_id if the first platform ID was missing, or test_button for the UI test."}
      }
    },
    annotations: {readOnlyHint: true},
    execute: webhook
  }
];

if (typeof document !== "undefined") {
  let lifetime;
  function offer() {
    try {
      const context = document.modelContext;
      if (typeof context?.registerTool !== "function") return;
      lifetime = new AbortController();
      const {signal} = lifetime;
      for (const tool of tools) {
        Promise.resolve(context.registerTool(tool, {signal})).catch(() => {});
      }
    } catch {
      // The ordinary links and interactive tables work without browser agent support.
    }
  }
  window.addEventListener("pagehide", () => lifetime?.abort());
  window.addEventListener("pageshow", e => { if (e.persisted) offer(); });
  offer();
}
