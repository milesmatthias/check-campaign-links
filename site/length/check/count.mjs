// Match measure() in ../postiz_bluesky.py for one Postiz 2.30.0 content string.
import {names} from "./names.mjs";

const references = new Set(names);
const longestPrefix = Math.max(...names.filter(n => !n.endsWith(";")).map(n => n.length));
const whitespace = /[\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/u;
const blank = s => !/[^\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/u.test(s);
const review = reason => ({status: "review", reason});

function hasReference(text) {
  if (text.includes("&#")) return true;
  // HTML parsers can decode a prefix of a longer name. Never parse a draft as markup.
  for (const [, name] of text.matchAll(/&([a-zA-Z0-9]{1,31};?)/g)) {
    if (references.has(name)) return true;
    for (let n = 1; n <= Math.min(longestPrefix, name.length); n++) {
      if (references.has(name.slice(0, n))) return true;
    }
  }
  return false;
}

export function measure(content) {
  if (typeof content !== "string") return review("invalid_input");
  if (content.length > 65536) return review("input_too_large");
  if (blank(content)) return review("empty_text");
  if (/[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]/u.test(content)) return review("control_or_encoding");
  const paragraphs = content.startsWith("<p>") && content.endsWith("</p>");
  let body = content;
  if (paragraphs) {
    body = content.slice(3, -4).replaceAll("</p><p>", "\n");
    if (/[<>]/.test(body)) return review("formatted_text");
  } else {
    for (let i = 0; i < content.length - 1; i++) {
      if (content[i] === "<" && !whitespace.test(content[i + 1])) return review("formatted_text");
    }
  }
  const text = body.replaceAll("&amp;", "&");
  if (hasReference(text)) return review("html_reference");
  if (blank(text)) return review("empty_text");
  const size = text.length;
  let extra = 0;
  if (!paragraphs) {
    for (const c of text) {
      if (c === "&") extra += 4;
      else if (c === "<" || c === ">") extra += 3;
      else if (c === "\xa0") extra += 5;
    }
  }
  const units = size + extra;
  return {
    status: units > 300 ? "over" : "within",
    format: paragraphs ? "paragraphs" : "plain",
    text_units: size, escape_extra: extra, postiz_units: units, remaining: 300 - units
  };
}

// An agent must supply its own authorized input. This tool has no access to the editor.
export const lengthTool = {
  name: "check_postiz_bluesky_length",
  description: "Check Postiz Bluesky length when a draft or reply fails with 'post is too long' in 2.30.0. " +
    "Negative remaining means shorten the copy. Review means unknown. Never publishes or authorizes a retry. " +
    "Remote tools see inputs. Use fictional or approved public text with a relay.",
  inputSchema: {
    type: "object",
    properties: {
      content: {
        type: "string",
        description: "One authorized, redacted content string, plain text or simple adjacent <p> blocks. " +
          "Omit credentials, signed URLs, private data and scheduling JSON. Up to 65,536 UTF-16 units."
      }
    },
    required: ["content"],
    additionalProperties: false
  },
  annotations: {readOnlyHint: true},
  async execute(args) {
    if (!args || typeof args !== "object" || Array.isArray(args) ||
        Object.keys(args).length !== 1 || !Object.hasOwn(args, "content")) {
      return review("invalid_input");
    }
    return measure(args.content);
  }
};
