// MIT · Check Campaign Links. Replace this import with your local decoder to test it.
import { readStatus } from "./read-status.mjs"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import assert from "node:assert/strict"

const suite = JSON.parse(readFileSync(new URL("./cases.json", import.meta.url), "utf8"))
assert.equal(suite.version, 1)
assert.equal(suite.cases.length, 19)

for (const { name, body, expect } of suite.cases) {
  test(name, () => {
    assert.deepStrictEqual(readStatus(body), expect)
  })
}
