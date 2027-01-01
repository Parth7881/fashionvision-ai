import test from "node:test";
import assert from "node:assert/strict";
import { Session } from "../src/session.ts";
import { configure, transport, Rejected } from "../src/http.ts";
import { overlay } from "../tools/desktop.mjs";
const A = {
  store_id: crypto.randomUUID(),
  staff_role: "owner",
  name: "Hall A",
};
const B = {
  store_id: crypto.randomUUID(),
  staff_role: "cashier",
  name: "Hall B",
};
const grant = (b) => ({
  ...b,
  access_token: "x".repeat(43),
  expires_at: new Date(Date.now() + 90000).toISOString(),
  token_type: "bearer",
});
const cfg = {
  api: "https://api.example.invalid",
  identity: "https://auth.example.invalid",
  publishable: "sb_publishable_exampletest",
};
test("desktop build permits only the configured endpoints", () => {
  const csp = overlay(cfg).app.security.csp;
  assert.equal(
    csp.split("connect-src ")[1],
    "'self' " + cfg.api + " " + cfg.identity,
  );
  assert.throws(() =>
    overlay({ ...cfg, identity: cfg.identity + "; script-src *" }),
  );
});
function make(t, over = {}) {
  const session = new Session({
    login: async () => ({ access_token: "proof", expires_in: 3600 }),
    list: async () => [A, B],
    select: async (_, b) => grant(b),
    check: async () => A,
    end: async () => {},
    signout: async () => {},
    ...over,
  });
  t.after(() => session.exit());
  return session;
}
const start = (s) => s.login("a@example.invalid", "example");
test("unlisted ID, repeated click and delayed store response after exit", async (t) => {
  let finish,
    calls = 0;
  const s = make(t, {
    select: () => {
      calls++;
      return new Promise((r) => {
        finish = r;
      });
    },
  });
  await start(s);
  await s.choose("unknown");
  assert.equal(calls, 0);
  const delayed = s.choose(A.store_id);
  await s.choose(A.store_id);
  await s.exit();
  finish(grant(A));
  await delayed;
  assert.equal(calls, 1);
  assert.equal(s.snapshot().kind, "login");
});
test("lost grant response reuses the original idempotency key", async (t) => {
  let keys = [];
  const s = make(t, {
    select: async (_, b, key) => {
      keys.push(key);
      if (keys.length === 1) throw new TypeError();
      return grant(b);
    },
  });
  await start(s);
  await s.choose(A.store_id);
  assert.equal(s.snapshot().kind, "retry");
  await s.choose(A.store_id);
  assert.equal(keys.length, 2);
  assert.equal(keys[0], keys[1]);
  assert.equal(s.snapshot().kind, "active");
  assert.ok(!JSON.stringify(s.snapshot()).includes("access_token"));
});
for (const [name, data] of [
  ["wrong branch", grant(B)],
  ["changed role", { ...grant(A), staff_role: "cashier" }],
  ["expired", { ...grant(A), expires_at: "2000-01-01T00:00:00Z" }],
  ["unbounded", { ...grant(A), expires_at: "2099-01-01T00:00:00Z" }],
]) {
  test("reject " + name, async (t) => {
    const s = make(t, { select: async () => data });
    await start(s);
    await s.choose(A.store_id);
    assert.equal(s.snapshot().kind, "login");
  });
}
test("resume cannot revive revoked permission", async (t) => {
  let count = 0;
  const s = make(t, {
    check: async () => {
      if (count++) throw new Rejected(403);
      return A;
    },
  });
  await start(s);
  await s.choose(A.store_id);
  s.hide();
  assert.deepEqual(s.snapshot(), { kind: "locked" });
  await s.resume();
  assert.equal(s.snapshot().kind, "login");
});
test("no branch data remains if logout is offline", async (t) => {
  const s = make(t, {
    end: async () => {
      throw Error("sensitive");
    },
  });
  await start(s);
  await s.choose(A.store_id);
  await s.exit();
  assert.match(s.snapshot().message, /could not/);
  assert.doesNotMatch(s.snapshot().message, /sensitive/);
});
test("branch change revokes the old bearer before fetching new permissions", async (t) => {
  const order = [];
  const s = make(t, {
    end: async () => order.push("end"),
    list: async () => {
      order.push("list");
      return [A];
    },
  });
  await start(s);
  await s.choose(A.store_id);
  await s.branches();
  assert.deepEqual(order, ["list", "end", "list"]);
  assert.equal(s.snapshot().kind, "branches");
});
test("allow only explicit public settings", () => {
  for (const x of [
    { api: "http://foo" },
    { api: cfg.identity },
    { identity: "https://a.invalid/path" },
    { publishable: "sb_secret_unsafe" },
  ])
    assert.throws(() => configure({ ...cfg, ...x }));
});
test("directory rejects duplicate IDs, unknown roles and injected fields", async (t) => {
  for (const bad of [
    [A, A],
    [{ ...A, staff_role: "admin" }],
    [{ ...A, token: "x" }],
  ]) {
    const stub = t.mock.method(globalThis, "fetch", async () =>
      Response.json({ branches: bad }),
    );
    await assert.rejects(
      transport(cfg).list("example", new AbortController().signal),
    );
    stub.mock.restore();
  }
});
test("expire while a branch is visible", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: Date.now() });
  const s = make(t);
  await start(s);
  await s.choose(A.store_id);
  t.mock.timers.tick(90001);
  assert.equal(s.snapshot().kind, "login");
});
