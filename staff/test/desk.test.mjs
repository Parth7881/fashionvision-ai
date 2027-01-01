import test from "node:test";
import assert from "node:assert/strict";
import { Session } from "../src/session.ts";
import { overview, history, stockVersion } from "../src/deskContract.ts";
import { samePieces } from "../src/stockWatch.ts";
import { Rejected } from "../src/http.ts";

const id = () => crypto.randomUUID();
const branch = { name: "A", store_id: id(), staff_role: "cashier" };
const view = {
  store_id: branch.store_id,
  role: "cashier",
  zone: "UTC",
  version: id(),
  revision: "9007199254740993",
  observed_at: new Date().toISOString(),
  available: 0,
  published: 2,
  empty: 2,
  unreceived: 1,
  drafts: null,
  sales: 1,
  sold: 2,
  returned: 0,
  recent: [],
  roster: null,
};

test("desk rejects extra fields, hidden metrics and inconsistent inventory", () => {
  assert.equal(overview.parse(view).revision, view.revision);
  for (const over of [
    { email: "x" },
    { sold: -1 },
    { drafts: 0 },
    { available: 1.5 },
    { empty: 3 },
    { unreceived: 3 },
    { role: "catalogue_editor", drafts: 1 },
    { roster: { members: [], devices: [] } },
  ]) {
    assert.equal(overview.safeParse({ ...view, ...over }).success, false);
  }
  assert.equal(history.safeParse({ events: [], before: "0" }).success, false);
});
async function signedIn(t, api) {
  const s = new Session({
    login: async () => ({ access_token: "fixture", expires_in: 3600 }),
    list: async () => [branch],
    check: async () => branch,
    select: async () => ({
      ...branch,
      access_token: "x".repeat(43),
      expires_at: new Date(Date.now() + 90000).toISOString(),
      token_type: "bearer",
    }),
    end: async () => {},
    signout: async () => {},
    ...api,
  });
  t.after(() => s.exit());
  await s.login("a@example.invalid", "fixture");
  await s.choose(branch.store_id);
  assert.equal(s.snapshot().kind, "active");
  return s;
}
test("stock signal is branch bound, never rounded and carries no roster", async (t) => {
  const value = { store_id: branch.store_id, revision: "9007199254740993" };
  const s = await signedIn(t, {
    stockVersion: async () => stockVersion.parse(value),
  });
  assert.equal(await s.stockVersion(), value.revision);
  for (const fragment of [
    { revision: 5 },
    { revision: "-1" },
    { revision: "01" },
    { roster: [] },
  ])
    assert.equal(
      stockVersion.safeParse({ ...value, ...fragment }).success,
      false,
    );
  value.store_id = id();
  await assert.rejects(s.stockVersion(), Rejected);
});
test("sale review detects changed movements and editions even if available again", () => {
  const a = {
      tag: "a",
      sku: "1",
      revision: 2,
      movement: "9",
      status: "available",
    },
    b = { ...a, tag: "b" };
  assert.ok(samePieces([a, b], [b, a]));
  for (const change of [
    { movement: "11" },
    { revision: 3 },
    { status: "hold" },
    { tag: "b" },
    { sku: "2" },
  ])
    assert.equal(samePieces([a, b], [{ ...a, ...change }, b]), false);
  assert.equal(samePieces([a, b], [a]), false);
});
test("cashier cannot issue changes or request history", async (t) => {
  let calls = 0;
  const s = await signedIn(t, {
    change: () => calls++,
    history: () => calls++,
    overview: async () => view,
  });
  assert.equal((await s.overview()).sold, 2);
  await assert.rejects(s.change({ action: "zone" }, id()), Rejected);
  await assert.rejects(s.history(), Rejected);
  assert.equal(calls, 0);
});
test("wrong branch result or role change ends the grant", async (t) => {
  const a = await signedIn(t, {
    overview: async () => ({ ...view, store_id: id() }),
  });
  await assert.rejects(a.overview(), Rejected);
  assert.notEqual(a.snapshot().kind, "active");
  let first = true;
  const b = await signedIn(t, {
    check: async () => {
      if (first) {
        first = false;
        return branch;
      }
      return { ...branch, staff_role: "owner" };
    },
  });
  await assert.rejects(b.checkDeskAccess(), Rejected);
  assert.notEqual(b.snapshot().kind, "active");
});
test("delayed dashboard cannot reopen after sign-out", async (t) => {
  let release;
  const s = await signedIn(t, {
    overview: () => new Promise((r) => (release = r)),
  });
  const pending = s.overview();
  await s.exit();
  release(view);
  await assert.rejects(pending, Rejected);
  assert.equal(s.snapshot().kind, "login");
});
