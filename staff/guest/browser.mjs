import { execFileSync } from "node:child_process";
import { chromium, request } from "playwright-core";
import { readFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
const cfg = JSON.parse(readFileSync(0, "utf8"));
assert.match(cfg.origin, /^https:\/\/(127\.0\.0\.1|localhost):\d+$/);
const deviceOrigin = cfg.deviceOrigin ?? cfg.origin;
assert.match(deviceOrigin, /^https:\/\/127\.0\.0\.1:\d+$/);
const browser = await chromium.launch({
  executablePath: cfg.browser,
  headless: true,
});
const api = await request.newContext({
  baseURL: deviceOrigin,
  ignoreHTTPSErrors: true,
});
const call = async (path, data, who = cfg.device) => {
  if (who === cfg.device) {
    const key = data
      ? path.endsWith("/handoffs")
        ? cfg.issue
        : randomUUID()
      : undefined;
    const result = execFileSync(
      "../tmp/flutter/bin/cache/dart-sdk/bin/dart.exe",
      ["../mobile/tool/guest_transport.dart"],
      {
        timeout: 14000,
        input: JSON.stringify({
          origin: deviceOrigin,
          device: who,
          cert: cfg.cert,
          path,
          data,
          key,
        }),
        encoding: "utf8",
      },
    );
    return JSON.parse(result);
  }
  const r = await api.fetch(path, {
    method: data ? "POST" : "GET",
    data,
    headers: {
      authorization: "Bearer " + who,
      "Idempotency-Key": randomUUID(),
    },
  });
  assert.ok(r.ok(), path + " " + r.status());
  return r.status() === 204 ? null : await r.json();
};
const check = () =>
  call(
    "/v3" + cfg.path + "/handoffs/" + cfg.pid + "?revision=1&display_version=1",
  );
try {
  assert.equal((await call("/v3/capabilities")).guest, true);
  const ticket = await call("/v3" + cfg.path + "/handoffs", {
    revision: 1,
    display_version: 1,
  });
  assert.equal(ticket.pass_id, cfg.pid);
  assert.ok(ticket.qr.startsWith("iVBORw0KGgo"));
  const ctx = await browser.newContext({
    ignoreHTTPSErrors: true,
    viewport: { width: 390, height: 844 },
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.name));
  const token = cfg.url.split("#")[1];
  // Keep a single route owner, including when another tab is active.
  // Arm each lost reply before its user action and check it was exercised.
  let dropReply = "reserve";
  const dropped = [];
  const endpoints = {
    reserve: /^\/v3\/guest\/reservations$/,
    save: /^\/v3\/reservations\/[^/]+\/save$/,
    delete: /^\/v3\/account\/visits\/[^/]+\/delete$/,
  };
  await ctx.route("**/*", async (r) => {
    const u = new URL(r.request().url());
    if (
      u.origin !== cfg.origin ||
      u.href.includes(token) ||
      JSON.stringify(r.request().headers()).includes(token)
    ) {
      errors.push("unexpected destination or token");
      return r.abort();
    }
    if (
      dropReply &&
      endpoints[dropReply].test(u.pathname) &&
      r.request().frame().page() === page
    ) {
      const fault = dropReply;
      dropReply = null;
      const committed = await r.fetch();
      assert.equal(committed.status(), 200);
      if (fault === "reserve") await ctx.clearCookies();
      dropped.push(fault);
      return r.abort("failed");
    }
    return r.continue();
  });
  page.setDefaultTimeout(12000);
  mkdirSync("../output/capture", { recursive: true });
  async function shot(name) {
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      ),
      false,
    );
    await page.screenshot({
      path: "../output/capture/guest-" + name + ".png",
      fullPage: true,
    });
  }
  await page.goto(cfg.url);
  await page.getByRole("button", { name: /Connect this phone/ }).waitFor();
  assert.equal(page.url(), cfg.origin + "/claim");
  assert.equal((await check()).stage, "issued");
  await shot("claim");
  await page.getByRole("button", { name: /Connect this phone/ }).click();
  await page.getByText("Connection interrupted").waitFor();
  const first = await check();
  assert.equal(first.stage, "pending");
  await page.getByRole("button", { name: "Try again" }).click();
  await page.locator("output").waitFor();
  const pending = await check();
  assert.ok(
    first.reservation_id === pending.reservation_id &&
      first.expires === pending.expires,
  );
  assert.equal(await page.locator("output").innerText(), pending.match_code);
  assert.equal(await page.getByText("Test", { exact: true }).count(), 0);
  assert.equal(await page.evaluate(() => document.cookie), "");
  await page.reload();
  await page.locator("output").waitFor();
  const decision = "/v3/reservations/" + pending.reservation_id + "/decision";
  const body = {
    pass_id: cfg.pid,
    fitting_id: cfg.fid,
    revision: 1,
    display_version: 1,
  };
  await call(decision, { ...body, action: "approve" });
  await page.getByText("Your looks", { exact: true }).waitFor();
  await page.getByText("Suggested size · M").waitFor();
  if (cfg.accounts) {
    const button = (name) => page.getByRole("button", { name, exact: true });
    await button("Register").click();
    await page
      .getByLabel("Email", { exact: true })
      .fill("case@example.invalid");
    await button("Send code").click();
    const code = page.getByLabel("Email code");
    await code.fill("999999");
    await button("Verify code").click();
    await page.getByText(/Code incorrect/).waitFor();
    await code.fill("164802");
    await code.press("Enter");
    await button("Save this visit").waitFor();
    assert.equal(await page.getByRole("checkbox").isChecked(), false);
    await shot("account-save");
    await page.getByRole("checkbox").check();
    dropReply = "save";
    await button("Save this visit").click();
    await page.getByText("Saved looks").waitFor();
    await page.getByLabel("Private note").fill("Saturday outfit");
    await page.getByLabel("Favourite visit").check();
    await button("Save changes").click();
    await page.getByText("Changes saved.").waitFor();
    await page.reload();
    await page.getByText("Saved looks").waitFor();
    assert.equal(
      await page.getByLabel("Private note").inputValue(),
      "Saturday outfit",
    );
    await shot("account-detail");
    const privateUrl = page.url();
    const outsider = await browser.newPage({ ignoreHTTPSErrors: true });
    await outsider.goto(privateUrl);
    await outsider
      .getByRole("button", { name: "Sign in", exact: true })
      .waitFor();
    assert.equal(await outsider.locator(".piece").count(), 0);
    await outsider
      .getByRole("button", { name: "Sign in", exact: true })
      .click();
    await outsider
      .getByLabel("Email", { exact: true })
      .fill("other@example.invalid");
    await outsider.getByRole("button", { name: "Send code" }).click();
    await outsider.getByLabel("Email code").fill("164802");
    await outsider.getByRole("button", { name: "Verify code" }).click();
    await outsider.getByText(/No saved visits/).waitFor();
    await outsider.goto(privateUrl);
    await outsider.getByText(/Visit unavailable/).waitFor();
    assert.equal(await outsider.locator(".piece").count(), 0);
    await outsider.close();
    await page.getByRole("link", { name: "Saved visits" }).click();
    await page.getByText(/Favourite/).waitFor();
    await button("Turn off automatic saving").click();
    await page.getByText("Automatic saving is off.").waitFor();
    await page.setViewportSize({ width: 320, height: 740 });
    await shot("account-history");
    await page.locator(".entry a").click();
    await page.getByText("Saved looks").waitFor();
    await button("Delete visit").click();
    await button("Cancel").click();
    await button("Delete visit").click();
    dropReply = "delete";
    const sibling = await ctx.newPage();
    await sibling.goto(privateUrl);
    await sibling.getByText("Saved looks").waitFor();
    await button("Confirm delete").click();
    await sibling.getByText(/Account updated in another tab/).waitFor();
    assert.equal(await sibling.locator(".piece").count(), 0);
    await sibling.close();
    await page.getByText(/No saved visits/).waitFor();
    await button("Sign out").click();
    await button("Send code").waitFor();
    assert.equal(await page.evaluate(() => document.cookie), "");
    assert.equal(
      await page.evaluate(() => localStorage.length + sessionStorage.length),
      0,
    );
    console.log(
      "PASS signed test OTP, explicit save, notes, favourite, reload, other session denied, disable, delete recovery and logout",
    );
  } else {
    await shot("looks");
    const bare = await ctx.newPage();
    let privateRequests = 0;
    bare.on("request", (r) => {
      if (r.url().includes("/v3/guest/")) privateRequests++;
    });
    for (const path of ["/claim", "/claim#invalid"]) {
      await bare.goto(cfg.origin + path);
      await bare.getByText("Visit unavailable").waitFor();
      assert.equal(await bare.locator(".piece").count(), 0);
    }
    assert.equal(privateRequests, 0);
    await bare.goto(page.url());
    await bare.getByText("Your looks", { exact: true }).waitFor();
    await bare.evaluate(() => {
      const original = performance.now.bind(performance);
      performance.now = () => original() + 601000;
    });
    await bare.getByText("Visit unavailable").waitFor({ timeout: 2500 });
    assert.equal(await bare.locator(".piece").count(), 0);
    await bare.close();
    await page.reload();
    await page.getByText("Your looks", { exact: true }).waitFor();
    await ctx.setOffline(true);
    await page.getByText("Offline", { exact: true }).waitFor();
    assert.equal(await page.locator(".piece").count(), 0);
    await ctx.setOffline(false);
    await page.getByText("Your looks", { exact: true }).waitFor();
    const other = await browser.newPage({ ignoreHTTPSErrors: true });
    await other.goto(cfg.url);
    await other.getByRole("button", { name: /Connect this phone/ }).click();
    await other.getByText("Visit unavailable").waitFor();
    assert.equal(await other.locator(".piece").count(), 0);
    await other.goto(page.url());
    await other.getByText("Visit unavailable").waitFor();
    await other.close();
    await page.setViewportSize({ width: 320, height: 680 });
    await shot("compact");
    await call("/v1/sales", { piece_tags: ["unit"] }, cfg.cashier);
    await page.getByText("Unavailable", { exact: true }).waitFor();
    assert.equal(await page.getByText("Suggested size · M").count(), 0);
    await call(decision, { ...body, action: "reject" });
    await page.getByText("Visit unavailable").waitFor();
    assert.equal(await page.locator(".piece").count(), 0);
    assert.equal(
      await page.evaluate(() => localStorage.length + sessionStorage.length),
      0,
    );
    console.log(
      "PASS Dart TLS issue, lost reply, reload, approval, offline recovery, timer, other browser denied, sale, revoke and no web storage",
    );
  }
  assert.deepEqual(
    dropped,
    cfg.accounts ? ["reserve", "save", "delete"] : ["reserve"],
  );
  assert.deepEqual(errors, []);
} finally {
  await api.dispose();
  await browser.close();
}
