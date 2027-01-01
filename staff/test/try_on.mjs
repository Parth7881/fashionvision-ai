import { chromium } from "playwright-core";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const cfg = JSON.parse(readFileSync(0, "utf8"));
const origin = "http://127.0.0.1:" + cfg.port;
const browser = await chromium.launch({
  headless: true,
  executablePath: cfg.browser,
});
async function step(path, auth, body = {}) {
  const r = await fetch(origin + path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": cfg.key,
      Authorization: "Bearer " + auth,
    },
    body: JSON.stringify(body),
  });
  assert.equal(r.status, 200);
  return r.json();
}
async function review(stage) {
  for (let n = 0; n < 60; n++) {
    const snap = await step("/try-on/review/next", cfg.reviewer);
    if (snap.stage === stage) {
      assert.ok(snap.still && snap.tee);
      if (stage === "review") assert.ok(snap.candidate);
      await step("/try-on/review/decision", cfg.reviewer, {
        id: snap.id,
        binding: snap.binding,
        checks: Object.fromEntries(snap.checks.map((k) => [k, true])),
      });
      return;
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  throw Error("no review");
}
try {
  const a = await browser.newContext({
      viewport: { width: 375, height: 740 },
      serviceWorkers: "block",
    }),
    b = await browser.newContext({ serviceWorkers: "block" });
  const page = await a.newPage(),
    other = await b.newPage();
  for (const p of [page, other]) {
    await p.route("**/*", (r) =>
      r.request().url().startsWith(origin) ||
      r.request().url().startsWith("blob:")
        ? r.continue()
        : r.abort(),
    );
    p.setDefaultTimeout(10000);
  }
  const url = origin + "/try-on#" + cfg.code;
  await page.goto(url);
  await page.waitForFunction(
    () => document.getElementById("match").textContent.length === 6,
  );
  assert.equal(page.url(), origin + "/try-on");
  await other.goto(url);
  await other.getByText("Preview closed").waitFor();
  const match = await page.locator("#match").textContent();
  const command = (action) =>
    step(cfg.path, cfg.device, {
      revision: 1,
      display_version: 2,
      action,
      ...(action === "confirm" ? { match } : {}),
    });
  assert.equal((await command("status")).match, match);
  await command("confirm");
  await page
    .locator("#file")
    .setInputFiles("../output/imagegen/part3-04/person.png");
  await page.locator("#agree").check();
  await page.locator("#start").click();
  await review("intake");
  await review("review");
  await page.locator("#result").waitFor();
  assert.deepEqual(await command("status"), { stage: "connected" });
  assert.ok(
    await page.evaluate(
      () =>
        document.getElementById("result").naturalWidth > 0 &&
        !localStorage.length &&
        !sessionStorage.length,
    ),
  );
  const withdrawn = page.waitForResponse((r) => r.url().endsWith("/withdraw"));
  await page.locator("#close").click();
  assert.equal((await withdrawn).status(), 200);
  assert.equal(await page.locator("#result").getAttribute("src"), null);
  console.log(
    "Two isolated contexts, single claim, supervised private preview and withdrawal passed.",
  );
} finally {
  await browser.close();
}
