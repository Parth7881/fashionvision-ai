import test from "node:test";
import assert from "node:assert/strict";
import { columns, queue, review } from "../src/importContract.ts";
const batch = {
  correction: false,
  id: crypto.randomUUID(),
  state: "review",
  created: new Date().toISOString(),
  attempt: 1,
  parser: "supplier-1",
  name: "test.csv",
  parent: null,
  retry: false,
  issue: null,
  total: 1,
  remaining: 1,
};
const values = Object.fromEntries(columns.map((k) => [k, ""]));
const row = {
  line: 1,
  version: 1,
  location: "CSV · row 2",
  excerpt: "",
  fields: values,
  original: values,
  variant: null,
  approved: false,
  preview: null,
  bounds: null,
  issues: ["supplier_key"],
};
const read = (r) =>
  review.safeParse({
    batch,
    publisher: false,
    rows: [r],
    fingerprint: "a".repeat(64),
  }).success;
test("no arbitrary source URLs or surprise supplier fields", () => {
  assert.ok(read(row));
  for (const bad of [
    { preview: "https://example.invalid/file" },
    { fields: { ...values, stock: "10" } },
    { original: {} },
    { variant: "x" },
    { approved: "true" },
    { bounds: ["95"] },
  ]) {
    assert.equal(read({ ...row, ...bad }), false);
  }
});
test("refuse queue state drift and raw evidence in summaries", () => {
  const valid = { publisher: true, batches: [batch], more: false };
  assert.ok(queue.safeParse(valid).success);
  for (const change of [
    { state: "complete" },
    { source: "data" },
    { name: null },
    { remaining: -1 },
  ]) {
    assert.equal(
      queue.safeParse({ ...valid, batches: [{ ...batch, ...change }] }).success,
      false,
    );
  }
});
