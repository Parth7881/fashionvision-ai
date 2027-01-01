import { test } from "node:test";
import assert from "node:assert/strict";
import { parseReport, totals } from "../src/reportContract.ts";
const d = {
  day: "2026-03-09",
  fittings: 2,
  linked_fittings: 1,
  sales: 3,
  linked_sales: 2,
  sold: 4,
  returned: 3,
  held: 1,
  released: 1,
  written_off: 0,
};
const r = {
  store_id: crypto.randomUUID(),
  zone: "Asia/Kolkata",
  observed_at: "2026-03-08T18:30:00Z",
  revision: "9",
  days: [d],
};
test("use the branch day, keep links distinct and preserve net negative days", () => {
  assert.equal(parseReport(r, 1).days[0].day, d.day);
  assert.equal(
    totals(parseReport({ ...r, days: [{ ...d, returned: 7 }] }, 1).days)
      .returned,
    7,
  );
  assert.throws(() => parseReport({ ...r, zone: "UTC" }, 1));
});
test("discard inconsistent or identifying report payloads", () => {
  for (const change of [
    { held: 4 },
    { linked_sales: 4 },
    { linked_fittings: 3 },
    { sold: 1 },
    { sold: 1.2 },
    { ratings: 3 },
    { actor: "x" },
    { day: "2026-02-30" },
  ])
    assert.throws(() => parseReport({ ...r, days: [{ ...d, ...change }] }, 1));
  assert.throws(() => parseReport({ ...r, days: Array(7).fill(d) }, 7));
  assert.throws(() => parseReport(r, 7));
  assert.throws(() =>
    parseReport({ ...r, days: [{ ...d, linked_sales: 0 }] }, 1),
  );
});
