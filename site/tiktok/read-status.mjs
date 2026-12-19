// MIT · Check Campaign Links · https://github.com/milesmatthias/check-campaign-links
// A local reference decoder for the TikTok Content Posting API, not the Business API.
// Pass the original response text. Once another parser has rounded an ID it cannot be recovered here.
const statuses = new Set([
  "PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "PROCESSING_UPLOAD", "PROCESSING_DOWNLOAD", "FAILED"
])
const fields = new Set([
  "status", "publicaly_available_post_id", "uploaded_bytes", "downloaded_bytes", "fail_reason"
])

function record(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value)
}

// JSON.parse keeps only the last value for duplicate keys. In valid JSON every colon
// outside a string introduces a member. Compare the count to the surviving keys.
function memberCount(text) {
  let count = 0, quoted = false
  for (let i = 0; i < text.length; i++) {
    if (quoted && text[i] === "\\") i++
    else if (text[i] === '"') quoted = !quoted
    else if (!quoted && text[i] === ":") count++
  }
  return count
}

function isPostId(id) {
  return typeof id === "string" && /^[1-9][0-9]{0,18}$/.test(id) &&
    (id.length < 19 || id <= "9223372036854775807")
}

export function readStatus(text) {
  if (typeof text !== "string" || text.length > 1048576) return null
  let members = 0, result, unsupported = false
  try {
    result = JSON.parse(text, (_key, value, context) => {
      if (record(value)) members += Object.keys(value).length
      if (typeof value !== "number") return value
      // Keep the exact source token, including any exponent or decimal point.
      // Converting value to a string here would stringify the rounded number.
      if (typeof context?.source !== "string") unsupported = true
      return context?.source
    })
  } catch {
    return null
  }
  if (unsupported) throw new Error("This runtime needs JSON.parse reviver context.source for numeric IDs.")
  if (members !== memberCount(text) || !record(result) || !record(result.error) ||
      result.error.code !== "ok" || !record(result.data)) return null
  const data = result.data
  if (Object.keys(data).some(key => !fields.has(key)) || !statuses.has(data.status)) return null
  const ids = Object.hasOwn(data, "publicaly_available_post_id") ? data.publicaly_available_post_id : []
  if (!Array.isArray(ids) || !ids.every(isPostId)) return null
  if (data.status !== "PUBLISH_COMPLETE" && ids.length) return null
  if (data.status !== "FAILED" && data.fail_reason) return null
  return { status: data.status, ids }
}
