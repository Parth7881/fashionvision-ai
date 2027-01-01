import test from "node:test";
import assert from "node:assert/strict";
import { Session } from "../src/session.ts";
import { transport, Rejected } from "../src/http.ts";

const cfg = {
  api: "https://api.example.invalid",
  identity: "https://id.example.invalid",
  publishable: "sb_publishable_exampletest",
};
const auth = () => ({ access_token: "signed.test.response", expires_in: 240 });
const response = (body, status = 200) =>
  new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

test("setup ignores unlisted offers and a late acknowledgement cannot reopen a signed-out account", async () => {
  const offer = { id: crypto.randomUUID() };
  let accepted = 0,
    done;
  const wait = new Promise((resolve) => {
    done = resolve;
  });
  const session = new Session(
    {
      login: async () => auth(),
      signout: async () => {},
      inbox: async () => ({ branches: [], offers: [offer] }),
      accept: async () => {
        accepted++;
        await wait;
      },
    },
    true,
  );
  await session.login("staff", "fixture");
  await session.accept(crypto.randomUUID());
  assert.equal(accepted, 0);
  const saving = session.accept(offer.id);
  await session.accept(offer.id);
  assert.equal(accepted, 1);
  await session.exit();
  done();
  await saving;
  assert.equal(session.snapshot().kind, "login");
  await assert.rejects(session.offers(), Rejected);
});

test("provider handles passwords and partial revocation cannot report success", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push(url);
    assert.equal(options.credentials, "omit");
    assert.equal(options.redirect, "error");
    if (url.startsWith(cfg.api)) {
      assert.equal(options.body, "{}");
      assert.equal(
        options.headers.Authorization,
        "Bearer signed.test.response",
      );
      assert.equal(options.headers.apikey, undefined);
      return response({}, 503);
    }
    assert.ok(url.startsWith(cfg.identity));
    assert.equal(options.headers.apikey, cfg.publishable);
    if (url.endsWith("/verify")) return response(auth());
    if (url.endsWith("/user")) {
      assert.equal(options.method, "PUT");
      return response({});
    }
    if (url.endsWith("/recover")) return response({}, 422);
    return response(null, 204);
  });
  const api = transport(cfg),
    signal = new AbortController().signal;
  await api.recover("fixture@example.invalid", signal);
  assert.equal(
    await api.reset(
      "fixture@example.invalid",
      "112233",
      "fixture-reset",
      signal,
    ),
    false,
  );
  assert.equal(calls.length, 5);
  assert.ok(calls.includes(cfg.identity + "/auth/v1/logout?scope=global"));
});

test("invalid code stops before password update or session changes", async (t) => {
  const fn = t.mock.method(globalThis, "fetch", async () => response({}, 400));
  await assert.rejects(
    transport(cfg).reset(
      "fixture@example.invalid",
      "112233",
      "fixture",
      new AbortController().signal,
    ),
    Rejected,
  );
  assert.equal(fn.mock.calls.length, 1);
});
test("owner invitation must create a new branch, other roles must reference one", async (t) => {
  const id = crypto.randomUUID();
  t.mock.method(globalThis, "fetch", async () =>
    response({
      staff_id: id,
      branches: [],
      offers: [
        {
          id,
          branch: id,
          role: "owner",
          expires_at: new Date().toISOString(),
          name: "Test",
        },
      ],
    }),
  );
  await assert.rejects(
    transport(cfg).inbox("test", new AbortController().signal),
  );
});
