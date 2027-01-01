import test from "node:test";
import assert from "node:assert/strict";
import { classifyStock, watchStock } from "../src/stockWatch.ts";

test("the foreground stock reader coalesces reads and discards stale completions", async (t) => {
  let tick,
    stopped = false,
    disconnects = 0;
  const screen = Object.assign(new EventTarget(), {
    setInterval(fn, ms) {
      assert.equal(ms, 5000);
      tick = fn;
      return 3;
    },
    clearInterval(id) {
      assert.equal(id, 3);
      stopped = true;
    },
  });
  const doc = Object.assign(new EventTarget(), { hidden: false });
  const net = { onLine: true };
  for (const [key, value] of Object.entries({
    window: screen,
    document: doc,
    navigator: net,
  })) {
    const previous = Object.getOwnPropertyDescriptor(globalThis, key);
    Object.defineProperty(globalThis, key, { configurable: true, value });
    t.after(() => {
      if (previous) Object.defineProperty(globalThis, key, previous);
      else delete globalThis[key];
    });
  }
  const reads = [];
  const stop = watchStock(
    (current, resumed) =>
      new Promise((resolve) => reads.push({ current, resumed, resolve })),
    () => disconnects++,
  );
  tick();
  tick();
  assert.equal(reads.length, 1);
  doc.hidden = true;
  doc.dispatchEvent(new Event("visibilitychange"));
  assert.equal(reads[0].current(), false);
  doc.hidden = false;
  doc.dispatchEvent(new Event("visibilitychange"));
  screen.dispatchEvent(new Event("focus"));
  reads[0].resolve();
  await new Promise(setImmediate);
  assert.equal(reads.length, 2);
  assert.ok(reads[1].resumed);
  assert.equal(reads[0].current(), false);
  net.onLine = false;
  screen.dispatchEvent(new Event("offline"));
  assert.equal(disconnects, 1);
  reads[1].resolve();
  await new Promise(setImmediate);
  tick();
  assert.equal(reads.length, 2);
  net.onLine = true;
  screen.dispatchEvent(new Event("online"));
  assert.equal(reads[1].current(), false);
  assert.equal(reads[2].current(), true);
  stop();
  assert.ok(stopped);
  assert.equal(reads[2].current(), false);
  reads[2].resolve();
  screen.dispatchEvent(new Event("focus"));
  await new Promise(setImmediate);
  assert.equal(reads.length, 3);
});

test("contiguous page, replay, missing change and rewind above JS safe integer", () => {
  const r = "9007199254740993",
    s = "9007199254740994",
    t = "9007199254740995";
  const check = (revision, revisions, at, more = false) =>
    classifyStock(r, {
      revision,
      revisions,
      cursor: at + "." + "a".repeat(64),
      more,
    });
  assert.equal(check(r, [], r), "same");
  assert.equal(check(r, [r, r], r), "same");
  assert.equal(check(t, [s, s, t], t), "refresh");
  assert.equal(check(t, [s], s, true), "refresh");
  assert.equal(check(t, [t], t), "reset");
  assert.equal(check("0", [], "0"), "reset");
  assert.equal(check(t, [s], t, true), "reset");
  assert.equal(check(t, [], r, true), "reset");
});
