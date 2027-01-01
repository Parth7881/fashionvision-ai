import { chromium } from "playwright-core";
import { readFileSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
import { build } from "vite";
import { overlay } from "../tools/desktop.mjs";
const cfg = JSON.parse(readFileSync(0, "utf8"));
const host = "https://tauri.localhost";
const api = "https://service.example.invalid";
const identity = "https://staff.fv.test.invalid";
const key = "sb_publishable_public_fixture";
await build({
  envFile: false,
  logLevel: "error",
  define: {
    "import.meta.env.VITE_FV_BRANCH_DESK": JSON.stringify("1"),
    "import.meta.env.VITE_FV_CATALOGUE_IMPORT": JSON.stringify("1"),
    "import.meta.env.VITE_FV_RECEIVING": JSON.stringify("1"),
    "import.meta.env.VITE_FV_COUNTER": JSON.stringify("1"),
    "import.meta.env.VITE_FV_STAFF_SETUP": JSON.stringify("1"),
    "import.meta.env.VITE_FV_OUTFIT_REVIEWS": JSON.stringify("1"),
    "import.meta.env.VITE_FV_API": JSON.stringify(api),
    "import.meta.env.VITE_FV_IDENTITY": JSON.stringify(identity),
    "import.meta.env.VITE_FV_PUBLISHABLE": JSON.stringify(key),
  },
  build: { outDir: "dist-test" },
});
mkdirSync("../output/capture", { recursive: true });
const browser = await chromium.launch({
  headless: true,
  executablePath: cfg.browser,
});
try {
  const context = await browser.newContext({
    viewport: { width: 1120, height: 760 },
    serviceWorkers: "block",
  });
  const page = await context.newPage();
  page.setDefaultTimeout(6000);
  const unexpected = [];
  let interruptReport = false;
  let refuseStock = false;
  let refuseBasket = false;
  let basketInterrupted = 0;
  let signals = 0,
    snapshots = 0,
    resetOnce = false;
  let logout = 0;
  let issued = 0;
  const receiptAttempts = [];
  const saleAttempts = [];
  let recordedSale;
  let dropReceiptView = false;
  page.on("pageerror", () => unexpected.push("page error"));
  const csp = overlay({ api, identity, publishable: key }).app.security.csp;
  await context.route("**/*", async (route) => {
    const req = route.request(),
      u = new URL(req.url());
    if (
      u.origin === host &&
      /^\/(assets\/[A-Za-z0-9_-]+\.(css|js))?$/.test(u.pathname)
    ) {
      const path = u.pathname === "/" ? "/index.html" : u.pathname;
      return route.fulfill({
        path: "dist-test" + path,
        headers: { "Content-Security-Policy": csp },
      });
    }
    if (u.origin === identity) {
      const headers = {
        "access-control-allow-origin": host,
        "access-control-allow-methods": "POST,PUT",
        "access-control-allow-headers": "authorization,apikey,content-type",
      };
      if (req.method() === "OPTIONS")
        return route.fulfill({ status: 204, headers });
      if (req.headers().apikey === key) {
        const fixture = {
          headers,
          json: { access_token: cfg.second, expires_in: 300 },
        };
        if (
          u.pathname === "/auth/v1/token" &&
          req.postDataJSON().email === "new@example.invalid" &&
          req.postDataJSON().password === "fixture"
        )
          return route.fulfill(fixture);
        if (
          u.pathname === "/auth/v1/recover" &&
          req.postDataJSON().email === "new@example.invalid"
        )
          return route.fulfill({ headers, json: {} });
        if (
          u.pathname === "/auth/v1/verify" &&
          req.postDataJSON().type === "recovery" &&
          req.postDataJSON().token === "001122"
        )
          return route.fulfill(fixture);
        if (req.headers().authorization === "Bearer " + cfg.second) {
          if (
            u.pathname === "/auth/v1/user" &&
            req.method() === "PUT" &&
            req.postDataJSON().password === "synthetic-reset"
          )
            return route.fulfill({ headers, json: { id: cfg.recipient } });
          if (u.pathname === "/auth/v1/logout")
            return route.fulfill({ headers, status: 204 });
        }
      }
      if (
        req.headers().apikey === key &&
        u.pathname === "/auth/v1/token" &&
        u.search === "?grant_type=password" &&
        req.postDataJSON().email === "test@example.invalid" &&
        req.postDataJSON().password === "fixture"
      ) {
        issued++;
        return route.fulfill({
          headers,
          json: { access_token: cfg.proof, expires_in: 300 },
        });
      }
      if (
        u.pathname === "/auth/v1/logout" &&
        req.headers().authorization === "Bearer " + cfg.proof
      ) {
        logout++;
        return route.fulfill({ headers, status: 204 });
      }
    }
    if (
      u.origin === api &&
      (/^\/v3\/stock\/(snapshot|changes)$/.test(u.pathname) ||
        /^\/v2\/(counter\/(basket|view|action)|receiving\/(search|detail|action|label|differences)|imports\/(queue|review|upload|action)|desk\/(overview|history|change|report|stock-version)|memberships|sessions\/(select-store|current|end)|outfit-pairs\/(inspect|publish)|setup\/(inbox|accept|offers|invite|cancel|end-access))$/.test(
          u.pathname,
        ))
    ) {
      if (dropReceiptView && u.pathname === "/v2/counter/view") {
        dropReceiptView = false;
        return route.abort("connectionreset");
      }
      if (refuseBasket && u.pathname === "/v2/counter/basket") {
        basketInterrupted++;
        return route.abort("connectionreset");
      }
      if (u.pathname === "/v3/stock/snapshot") snapshots++;
      if (u.pathname === "/v3/stock/changes") {
        if (resetOnce) {
          resetOnce = false;
          u.searchParams.set("after","stale");
        }
        signals++;
        if (refuseStock) return route.abort("connectionreset");
      }
      if (interruptReport && u.pathname === "/v2/desk/report") {
        interruptReport = false;
        return route.abort("connectionreset");
      }
      const res = await route.fetch({
        url: "http://127.0.0.1:" + cfg.port + u.pathname + u.search,
        headers: { ...req.headers(), origin: host },
        maxRedirects: 0,
      });
      if (
        u.pathname === "/v2/receiving/action" &&
        req.method() === "POST" &&
        req.postDataJSON().action === "receive"
      ) {
        assert.equal(res.status(), 200);
        receiptAttempts.push(req.headers()["idempotency-key"]);
        if (receiptAttempts.length === 1) return route.abort("connectionreset");
      }
      if (
        u.pathname === "/v2/counter/action" &&
        req.method() === "POST" &&
        req.postDataJSON().action === "confirm" &&
        (saleAttempts.length === 0 ||
          req.postDataJSON().job === recordedSale?.id)
      ) {
        assert.equal(res.status(), 200);
        saleAttempts.push(req.headers()["idempotency-key"]);
        const receipt = await res.json();
        if (saleAttempts.length === 1) {
          recordedSale = receipt;
          return route.abort("connectionreset");
        }
        assert.deepEqual(receipt, recordedSale);
        if (saleAttempts.length === 2) {
          dropReceiptView = true;
          // A second client of the same synthetic operator has acknowledged
          // the receipt before this UI reloads. Only use the loopback host.
          const closed = await fetch(
            "http://127.0.0.1:" + cfg.port + "/v2/counter/action",
            {
              method: "POST",
              redirect: "error",
              headers: {
                Authorization: req.headers().authorization,
                "Content-Type": "application/json",
                "Idempotency-Key": crypto.randomUUID(),
              },
              body: JSON.stringify({ action: "close", job: receipt.id }),
            },
          );
          assert.equal(closed.status, 200);
          assert.equal((await closed.json()).operation, receipt.operation);
        }
      }
      return route.fulfill({ response: res });
    }
    unexpected.push("outside fixture");
    return route.abort();
  });
  await page.goto(host);
  const button = (name) => page.getByRole("button", { name });
  const heading = (name) => page.getByRole("heading", { name }).waitFor();
  const capture = async (name) =>
    page.screenshot({
      path: "../output/capture/staff-" + name + ".png",
      fullPage: true,
    });
  await heading("Staff sign-in");
  await capture("login");
  await page.keyboard.press("Tab");
  await page.keyboard.type("test@example.invalid");
  await page.keyboard.press("Tab");
  await page.keyboard.type("fixture");
  await page.keyboard.press("Enter");
  await heading("Choose a branch");
  await capture("branches");
  await button(/West Avenue/).click();
  await heading("Branch overview");
  await page.getByText(/Owner ·/).waitFor();
  await page.getByText("2 pieces sold").waitFor();
  assert.equal(await page.locator(".metrics b").first().innerText(), "4");
  await button("Settings").click();
  await page.getByLabel("Reporting time zone").fill("Asia/Kolkata");
  await button("Review time zone").click();
  await button("Confirm change").click();
  await page.getByText("Change saved.").waitFor();
  await button("Overview").click();
  await page.getByText("Today · Asia/Kolkata").waitFor();
  await page.locator(".day-picks button").nth(6).waitFor();
  await capture("overview");
  await button("Catalogue").click();
  const csv =
    "supplier_key,display_code,brand,style_id,collection,category,garment_type,colour,size_label,size_system,size_market,basis,dimension,landmark,source_unit,source_value\n123,OX-17,Willow,Oxford,men,formal,shirt,Blue,L,alpha,IN,body,chest,underarm,cm,98-104\n";
  await page.getByLabel("Supplier file").setInputFiles({
    name: "Oxford.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(csv),
  });
  await button("Import for review").click();
  await page.getByText(/Draft · verify/).waitFor({ timeout: 15000 });
  await capture("review");
  await page.getByLabel("colour", { exact: true }).fill("Navy");
  await page.getByLabel("Correction reason").fill("Matched supplier swatch");
  await button("Save correction").click();
  await button("Approve revision 2").waitFor();
  await page.getByLabel("Retype source range").fill("98-104");
  await button("Approve revision 2").click();
  await button("Review publication").click();
  await button("Publish edition").click();
  await page.getByText(/Published · Stock requires/).waitFor();
  await capture("published");
  await button("Overview").click();
  await heading("Branch overview");
  await page.getByRole("cell", { name: "OX-17" }).waitFor();
  assert.equal(await page.locator(".metrics b").first().innerText(), "4");
  await button("Receive pieces").click();
  await button("Open OX-17").click();
  await page.getByText("0 available", { exact: true }).waitFor();
  await page
    .getByLabel("Piece tag", { exact: true })
    .fill("FV0123456789ABCDEF0123");
  await button("Prepare one piece").click();
  await button("Confirm receipt").waitFor();
  await button("Overview").click();
  await heading("Branch overview");
  await button("Receiving").click();
  await button("Open pending piece").click();
  await button("Confirm receipt").click();
  await button("Recover request").click();
  await button("Open pending piece").click();
  assert.ok(
    receiptAttempts[0] &&
      receiptAttempts.length === 2 &&
      receiptAttempts[0] === receiptAttempts[1],
  );
  await page.getByText("1 available", { exact: true }).waitFor();
  await page.evaluate(() => {
    window.outputs = [];
    window.print = () =>
      window.outputs.push(
        document.querySelector(".piece-label bdi").textContent,
      );
  });
  await button("Print label").click();
  await page.waitForFunction(() => window.outputs.length === 1);
  await capture("receiving");
  await page.emulateMedia({ media: "print" });
  assert.equal((await page.locator("body").innerText()).trim(), "");
  await page.evaluate(() => document.body.classList.add("printing-piece"));
  const printed = await page.locator("body").innerText();
  assert.match(printed, /FV0123456789ABCDEF0123/);
  assert.doesNotMatch(
    printed,
    /Sign out|Stock revision|West Avenue|Count differences/,
  );
  await capture("label");
  await page.evaluate(() => document.body.classList.remove("printing-piece"));
  await page.emulateMedia({ media: "screen" });
  await button("Finish receipt").click();
  await button("Reprint FV").click();
  await page.waitForFunction(() => window.outputs.length === 2);
  assert.deepEqual(
    await page.evaluate(() => window.outputs),
    Array(2).fill("FV0123456789ABCDEF0123"),
  );
  await page.getByLabel("Pieces counted").fill("0");
  await button("Record count").click();
  await page.getByText(/Difference recorded/).waitFor();
  await button("Count differences").click();
  await page.getByText(/0 counted · 1 expected/).waitFor();
  await button("Inspect item").click();
  await page.getByText(/Size chart and publication/).click();
  await button("Start correction").click();
  await page.getByText(/Draft · verify/).waitFor();
  await button("Overview").click();
  await heading("Branch overview");
  assert.equal(await page.locator(".metrics b").first().innerText(), "5");
  await button("Sales & returns").click();
  const scan = page.getByLabel("Scan or type a piece tag");
  const unit = "FV0123456789ABCDEF0123";
  await scan.waitFor();
  await button("Open sale").first().waitFor();
  await capture("counter");
  await scan.fill(unit);
  await scan.press("Enter");
  await button("Review sale").waitFor();
  const remove = button("Remove " + unit);
  for (const width of [1120, 390]) {
    await page.setViewportSize({ width, height: 760 });
    assert.ok(
      await remove.evaluate((b) => {
        const range = document.createRange();
        range.selectNodeContents(b);
        return range.getClientRects().length === 1;
      }),
    );
    assert.ok(
      await page
        .locator(".basket-panel .scroll")
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
    );
    await capture(width === 1120 ? "basket" : "basket-compact");
  }
  await page.setViewportSize({ width: 1120, height: 760 });
  await scan.fill(unit);
  await scan.press("Enter");
  await page.getByText(/already in the basket/).waitFor();
  await scan.fill("");
  await button("Review sale").click();
  await button("Confirm sale").waitFor();
  await capture("checkout");
  await button("Overview").click();
  await heading("Branch overview");
  await button("Sales & returns").click();
  await button("Confirm sale").click();
  await button("Recover transaction").click();
  await button("Refresh transactions").waitFor();
  const recovered = page
    .locator(".counter-note")
    .filter({ hasText: recordedSale.operation });
  await recovered.waitFor();
  await button("Refresh transactions").click();
  await page.getByLabel("Sale ID or exact piece tag").waitFor();
  await recovered.waitFor();
  assert.equal(saleAttempts.length, 2);
  assert.ok(saleAttempts[0] && new Set(saleAttempts).size === 1);
  assert.equal(await button("Close transaction").count(), 0);
  assert.equal(await button("Recover transaction").count(), 0);
  await capture("recovered-sale");
  await page.getByLabel("Sale ID or exact piece tag").fill(unit);
  await button("Find sale").click();
  await page.waitForFunction(
    () =>
      [...document.querySelectorAll("button")].filter(
        (b) => b.innerText === "Open sale",
      ).length === 1,
  );
  await button("Open sale").click();
  const inspect = async (mode, title) => {
    await heading("Inspect returned pieces");
    await page
      .getByRole("combobox", { name: "Disposition" })
      .selectOption(mode);
    await page.getByRole("checkbox", { name: /FV01234/ }).check();
    await page
      .getByLabel("Inspection reason")
      .fill(mode === "hold" ? "Check stitching" : "Repair verified");
    await page.getByLabel(/I checked the selected/).check();
    await button("Review disposition").click();
    await button("Confirm " + title).click();
    await button("Close transaction").click();
  };
  await inspect("hold", "inspection hold");
  await button("Inspection queue").click();
  await button("All sales").waitFor();
  await button("Open sale").click();
  await page.getByText("On hold", { exact: true }).waitFor();
  await heading("Inspect returned pieces");
  await capture("return");
  await inspect("release", "release to stock");
  await button("Inspection queue").waitFor();
  await button("Overview").click();
  await heading("Branch overview");
  assert.equal(await page.locator(".metrics b").first().innerText(), "5");
  await page.getByText("1 returned", { exact: true }).waitFor();
  const chart = page.locator(".day-picks button");
  await chart.nth(6).waitFor();
  assert.equal(await chart.count(), 7);
  await page.locator(".trend-key").getByText("37 units").waitFor();
  await chart.nth(3).focus();
  await page.locator(".trend-key").getByText("9 units").waitFor();
  await chart.nth(3).blur();
  await page.mouse.move(0, 0);
  await capture("dashboard");
  for (const width of [640, 390]) {
    await page.setViewportSize({ width, height: 780 });
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.ok(
      await chart.first().evaluate((button) => button.clientWidth >= 24),
    );
    assert.ok(
      await page
        .locator(".recent-stock .scroll")
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
    );
    if (width === 390) await capture("dashboard-compact");
  }
  await page.setViewportSize({ width: 1120, height: 760 });
  interruptReport = true;
  await button("Refresh").click();
  await page.getByText(/Weekly activity unavailable/).waitFor();
  assert.equal(await chart.count(), 0);
  assert.equal(await page.locator(".metrics b").first().innerText(), "5");
  await button("Refresh").click();
  await page.locator(".trend-key").getByText("37 units").waitFor();
  await page
    .locator(".activity")
    .getByRole("button", { name: "View report" })
    .click();
  await heading("Daily activity");
  const cards = page.locator(".report-totals b");
  assert.deepEqual((await cards.allTextContents()).slice(0, 3), [
    "37",
    "1",
    "36",
  ]);
  await page.getByText(/Incomplete coverage/).waitFor();
  await page.getByText("No starts", { exact: true }).waitFor();
  await capture("reports");
  interruptReport = true;
  await button("Refresh report").click();
  await page.getByText(/Report unavailable/).waitFor();
  assert.equal(await cards.count(), 0);
  assert.equal(interruptReport, false);
  await button("Refresh report").click();
  await heading("Daily activity");
  await button("30 days").click();
  await page.locator(".report-sheet tbody tr").nth(29).waitFor();
  await page.setViewportSize({ width: 390, height: 780 });
  await capture("reports-compact");
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.setViewportSize({ width: 1120, height: 760 });
  await button("Today").click();
  await heading("Daily activity");
  assert.equal(await page.locator(".report-sheet tbody tr").count(), 1);
  // A separate synthetic till sells the last physical unit during owner review.
  // Use only the disposable loopback server, never the desktop application's credentials.
  const otherTill = async (body) => {
    const response = await fetch(
      "http://127.0.0.1:" + cfg.port + "/v2/counter/action",
      {
        method: "POST",
        redirect: "error",
        headers: {
          Authorization: "Bearer " + cfg.cashier,
          "Content-Type": "application/json",
          "Idempotency-Key": crypto.randomUUID(),
        },
        body: JSON.stringify(body),
      },
    );
    assert.equal(response.status, 200, "second till");
    return response.json();
  };
  const transact = async (kind, sale = null) => {
    const job = await otherTill({
      action: "prepare",
      kind,
      tags: [unit],
      sale,
      inspected: kind === "return",
    });
    const confirmed = await otherTill({ action: "confirm", job: job.id });
    await otherTill({ action: "close", job: job.id });
    return confirmed.operation;
  };
  await button("Sales & returns").click();
  await scan.fill(unit);
  await scan.press("Enter");
  await button("Review sale").waitFor();
  refuseBasket = true;
  const unavailable = page.waitForEvent("requestfailed", {
    predicate: (req) => req.url() === api + "/v2/counter/basket",
  });
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await page.getByText(/Checking availability before checkout/).waitFor();
  await unavailable;
  assert.equal(basketInterrupted, 1);
  assert.ok(await button("Review sale").isDisabled());
  refuseBasket = false;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await button("Review sale").click();
  await page.waitForFunction(() =>
    [...document.querySelectorAll("button")].some(
      (b) => b.innerText === "Confirm sale" && !b.disabled,
    ),
  );
  const soldAt = Date.now();
  const soldId = await transact("sale");
  await page
    .getByText(/Stock changed. Cancel this review/)
    .waitFor({ timeout: 14000 });
  const lockDelay = Date.now() - soldAt;
  assert.ok(await button("Confirm sale").isDisabled());
  await page.getByText("SALE BLOCKED").waitFor();
  assert.equal(
    await page
      .locator(".review-ticket")
      .getByText("Available", { exact: true })
      .count(),
    0,
  );
  await capture("stock-conflict");
  await button("Cancel review").click();
  await page.getByText(/Review cancelled/).waitFor();
  await button("Overview").click();
  const qty = page
    .locator(".recent-stock tbody tr")
    .filter({ hasText: "OX-17" })
    .locator("td:last-child b");
  await qty.waitFor();
  assert.equal(await qty.textContent(), "0");
  const start = Date.now();
  const count = signals;
  await transact("return", soldId);
  await page.waitForFunction(
    () =>
      [...document.querySelectorAll(".recent-stock tbody tr")].some(
        (r) =>
          r.innerText.includes("OX-17") &&
          r.querySelector("td:last-child b").textContent === "1",
      ),
    null,
    { timeout: 14000 },
  );
  assert.ok(signals > count);
  console.log(
    "PASS stock conflict ms",
    lockDelay,
    "return visible ms",
    Date.now() - start,
  );
  refuseStock = true;
  await page.getByText(/Stock unavailable/).waitFor({ timeout: 14000 });
  assert.equal(await qty.count(), 0);
  const reconnectAt = snapshots;
  const missed = await transact("sale");
  refuseStock = false;
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await qty.waitFor();
  assert.equal(await qty.textContent(), "0");
  assert.ok(snapshots > reconnectAt);
  resetOnce = true;
  await transact("return", missed);
  await page.waitForFunction(
    () =>
      [...document.querySelectorAll(".recent-stock tbody tr")].some(
        (r) =>
          r.innerText.includes("OX-17") &&
          r.querySelector("td:last-child b").textContent === "1",
      ),
    null,
    { timeout: 14000 },
  );
  assert.equal(resetOnce, false);
  console.log("PASS reconnect after missed sale and reset after return");
  await button("Devices").click();
  await button("Set earlier expiry").first().click();
  await page.getByText("Shorten phone access?").waitFor();
  await button("Confirm change").click();
  await page.getByText("Change saved.").waitFor();
  await capture("devices");
  await button("Revoke phone").first().click();
  await button("Cancel").click();
  await button("Revoke phone").first().click();
  await button("Confirm change").click();
  await page.getByText("Store phone · revoked").waitFor();
  await button("Team").click();
  const cash = page
    .locator(".desk-row")
    .filter({ has: page.locator("b", { hasText: /^Cashier$/ }) });
  await cash.getByRole("combobox").selectOption("catalogue_editor");
  await cash.getByText("Review change").click();
  await button("Confirm change").click();
  await page.getByText("Change saved.").waitFor();
  await button("History").click();
  await page.getByText("Staff access · saved").waitFor();
  await page.getByText("Earlier expiry · saved").waitFor();
  await page.getByText("Phone revocation · saved").waitFor();
  await page.getByText("Reporting time zone · saved").waitFor();
  assert.equal(await page.getByText("Time unavailable").count(), 0);
  await capture("history");
  await button("Pairing").click();
  await page.getByLabel("Shirt code").fill("item-shirt");
  await page.getByLabel("Trouser code").fill("item-trousers");
  await button("Find pair").click();
  await page.getByText("Current decision · Neutral").waitFor();
  await page.getByLabel("Decision for pair 1").selectOption("excluded");
  await button("Save decision").click();
  await page.getByText("Saved for this branch.").waitFor();
  await page.getByText("Current decision · Excluded").waitFor();
  await capture("pairing");
  await button("Team").click();
  await page.getByText("Invite staff", { exact: true }).click();
  await page.getByText("No pending invitations.").waitFor();
  await page.getByLabel("Recipient staff ID").fill(cfg.recipient);
  await page.getByLabel("Branch role").selectOption("catalogue_editor");
  await button("Review invitation").click();
  await button("Confirm invitation").click();
  await button("Cancel invitation").waitFor();
  await button("Switch branch").click();
  await button(/Market Street/).click();
  await heading("Branch overview");
  await page.getByText(/Cashier ·/).waitFor();
  assert.equal(await button("Reports").count(), 0);
  assert.equal(await page.locator(".activity").count(), 0);
  await page.getByText("Available pieces").waitFor();
  assert.equal(await button("Devices").count(), 0);
  assert.equal(await button("Catalogue").count(), 0);
  assert.equal(await button("Receiving").count(), 0);
  assert.equal(await button("Team").count(), 0);
  assert.equal(await button("Find pair").count(), 0);
  assert.equal(
    await page.getByText("Invite staff", { exact: true }).count(),
    0,
  );
  assert.equal(await page.getByText("West Avenue").count(), 0);
  await page.setViewportSize({ width: 640, height: 560 });
  await capture("access");
  await button("Sales & returns").click();
  await page.getByText(/No matching sales/).waitFor();
  assert.equal(await page.getByText(unit).count(), 0);
  await capture("counter-small");
  await page.getByLabel("Scan or type a piece tag").focus();
  await page.keyboard.press("Tab");
  assert.ok(
    await page.evaluate(
      () => document.activeElement?.textContent === "Inspection queue",
    ),
  );
  await page.setViewportSize({ width: 390, height: 780 });
  await capture("counter-compact");
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await page.setViewportSize({ width: 640, height: 560 });
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await button("Sign out").click();
  await heading("Staff sign-in");
  await page.getByText("Signed out on this computer.").waitFor();
  for (let i = 0; i < 25 && logout === 0; i++)
    await new Promise((r) => setTimeout(r, 40));
  await page.waitForLoadState("networkidle");
  assert.equal(issued, 1);
  assert.equal(logout, 1);
  await page.setViewportSize({ width: 1120, height: 760 });
  await page.getByLabel("Work email").fill("new@example.invalid");
  await page.getByLabel("Password", { exact: true }).fill("fixture");
  await button("Sign in").click();
  await heading("Set up branch access");
  await capture("setup");
  await button("Create branch as owner").click();
  await button(/River Road/).waitFor();
  await button("Accept invitation").click();
  await button(/West Avenue/).click();
  await page.getByText(/Catalogue editor ·/).waitFor();
  assert.equal(await button("Sales & returns").count(), 0);
  await page.getByText("Available pieces").waitFor();
  assert.equal(await page.getByText(/pieces sold/).count(), 0);
  await context.setOffline(true);
  await heading("Staff sign-in");
  assert.equal(await page.locator(".desk-page").count(), 0);
  await context.setOffline(false);
  await page.getByText("Forgot password?").click();
  await page.getByLabel("Recovery email").fill("new@example.invalid");
  await button("Request code").click();
  await page.getByLabel("Email code").fill("001122");
  await page.getByLabel("New password").fill("synthetic-reset");
  await button("Reset password").click();
  await page.getByText("Password updated. Sign in again above.").waitFor();
  assert.equal(
    await page.evaluate(() => sessionStorage.length + localStorage.length),
    0,
  );
  assert.equal((await context.cookies()).length, 0);
  assert.deepEqual(unexpected, []);
  console.log(
    "PASS · scoped branches, owner setup, invite, join, recovery, sign-out and empty storage",
  );
} finally {
  await browser.close();
}
