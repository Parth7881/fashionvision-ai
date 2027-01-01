import { Account } from "./account";
import { visit, Looks } from "./pieces";
import { createRoot } from "react-dom/client";
import { z } from "zod";
import type { components } from "./api";
let fragment = location.hash;
const claim = location.pathname === "/claim";
history.replaceState(null, "", location.pathname);
const root = createRoot(document.getElementById("root")!);
const id = z.uuid(),
  time = z.iso.datetime({ offset: true });
const bound = z.strictObject({ reservation_id: id });
const status = z.strictObject({
  stage: z.enum(["pending", "approved"]),
  match_code: z
    .string()
    .regex(/^\d{6}$/)
    .nullable(),
  reservation_id: id,
  expires: time,
});
type Visit = components["schemas"]["Visit"];
const accounts = document.body.dataset.accounts === "on";
const accountPage = accounts && location.pathname.startsWith("/account");
function Results({ v }: { v: Visit }) {
  return (
    <>
      <div className="line">
        <h1>Your looks</h1>
        <span className="timer" id="time" />
      </div>
      <p>Stock updates while this page is open. Items are not reserved.</p>
      <Looks v={v} />
      {accounts ? <Account guest={v.reservation_id} /> : null}
      <p className="foot">
        Photo previews aren’t available in this visit. Access ends
        automatically.
      </p>
    </>
  );
}
let token = claim && /^#[a-f0-9]{64}$/.test(fragment) ? fragment.slice(1) : "";
let key = "",
  reservation = claim ? "" : location.pathname.slice(8),
  approved = false;
let generation = 0,
  running = false,
  closed = false,
  timer = 0,
  deadline = Infinity,
  watermark = -1n;
let controller = new AbortController();
class Denied extends Error {}
function blank() {
  generation++;
  controller.abort();
  controller = new AbortController();
  clearTimeout(timer);
  running = false;
  document.body.classList.add("masked");
  root.render(null);
}
function draw(node: React.ReactNode) {
  root.render(node);
  document.body.classList.remove("masked");
}
function stop() {
  blank();
  closed = true;
  token = key = reservation = "";
  history.replaceState(null, "", "/claim");
  draw(
    <article>
      <h1>Visit unavailable</h1>
      <p>
        This link may have expired, been used or been cancelled. Ask for a new
        QR on the store phone.
      </p>
      {accounts && (
        <a className="resume" href="/account">
          Open saved visits
        </a>
      )}
    </article>,
  );
}
function intro() {
  draw(
    <article>
      <div className="symbol" aria-hidden="true">
        01 / 02
      </div>
      <h1>View your looks privately</h1>
      <p>
        Connect this browser to the store phone. Compare the codes before
        approving.
      </p>
      <button onClick={() => void run(true)}>
        Connect this phone <span aria-hidden="true">→</span>
      </button>
      <small>
        Temporary access for up to 10 minutes. No account or photo needed.
      </small>
    </article>,
  );
}
function check(ok: boolean) {
  if (!ok) throw new Denied();
}
async function api(path: string, post = false) {
  const res = await fetch("/v3/guest/" + path, {
    method: post ? "POST" : "GET",
    headers: {
      "X-FV-Guest": "1",
      ...(post
        ? { "Content-Type": "application/json", "Idempotency-Key": key }
        : {}),
    },
    body: post ? JSON.stringify({ token }) : undefined,
    signal: AbortSignal.any([controller.signal, AbortSignal.timeout(6500)]),
    credentials: "same-origin",
    redirect: "error",
    cache: "no-store",
    referrerPolicy: "no-referrer",
  });
  if (res.status >= 500 || res.status === 429) throw new Error();
  check(res.ok);
  const now = Date.parse(res.headers.get("date") || "");
  return {
    data: await res.json(),
    now: Number.isFinite(now) ? now : Date.now(),
  };
}
function expires(at: string, now: number, t0: number) {
  deadline = Math.min(
    deadline,
    t0 + Math.min(600000, Date.parse(at) - now - 1000),
  );
  check(deadline > performance.now());
}
function tick() {
  if (closed || deadline === Infinity) return;
  const left = Math.ceil((deadline - performance.now()) / 1000);
  if (left <= 0) {
    stop();
    return;
  }
  const el = document.getElementById("time");
  if (el)
    el.textContent =
      Math.floor(left / 60) +
      "m " +
      String(left % 60).padStart(2, "0") +
      "s left";
}
async function run(connect = false) {
  if (closed || running || document.hidden) return;
  running = true;
  clearTimeout(timer);
  const epoch = generation;
  const current = () => generation === epoch && !document.hidden;
  try {
    if (connect) {
      key ||= crypto.randomUUID();
      draw(
        <article>
          <h1>Connecting…</h1>
        </article>,
      );
      const res = await api("reservations", true);
      if (!current()) return;
      reservation = bound.parse(res.data).reservation_id;
      token = key = "";
      history.replaceState(null, "", "/visits/" + reservation);
    }
    if (!approved) {
      const start = performance.now(),
        res = await api("status");
      if (!current()) return;
      const s = status.parse(res.data);
      check(s.reservation_id === reservation);
      reservation = s.reservation_id;
      expires(s.expires, res.now, start);
      if (s.stage === "pending") {
        check(s.match_code !== null);
        draw(
          <article>
            <div className="symbol">02 / 02</div>
            <h1>Compare the codes</h1>
            <output>{s.match_code}</output>
            <p>
              If the store phone shows these six digits, approve there. If they
              differ, choose Reject.
            </p>
            <small role="status">Waiting for approval…</small>
          </article>,
        );
        timer = window.setTimeout(() => void run(), 2000);
        return;
      }
      approved = true;
      history.replaceState(null, "", "/visits/" + reservation);
    }
    const start = performance.now(),
      res = await api(
        "visit?reservation_id=" + encodeURIComponent(reservation),
      );
    if (!current()) return;
    const v: Visit = visit.parse(res.data);
    check(
      v.reservation_id === reservation && BigInt(v.stock_revision) >= watermark,
    );
    expires(v.expires, res.now, start);
    watermark = BigInt(v.stock_revision);
    draw(<Results v={v} />);
    tick();
    timer = window.setTimeout(() => void run(), 4000);
  } catch (e) {
    if (!current()) return;
    if (e instanceof Denied || e instanceof z.ZodError) {
      stop();
      return;
    }
    blank();
    draw(
      <article>
        <h1>Connection interrupted</h1>
        <p>
          Reconnect to check access. Your original time limit still applies.
        </p>
        <button onClick={() => void run(!!token)}>Try again</button>
      </article>,
    );
  } finally {
    if (epoch === generation) running = false;
  }
}
function restore() {
  if (document.hidden || running) return;
  if (closed) {
    stop();
    return;
  }
  if (accountPage) {
    draw(<Account />);
    return;
  }
  if (token) intro();
  else if (reservation) void run();
  else stop();
}
window.setInterval(tick, 500);
window.addEventListener("pagehide", blank);
window.addEventListener("pageshow", (e) => {
  if (e.persisted) restore();
});
window.addEventListener("offline", () => {
  if (closed) return;
  blank();
  draw(
    <article>
      <h1>Offline</h1>
      <p>Reconnect to check access.</p>
    </article>,
  );
});
window.addEventListener("online", restore);
document.addEventListener("visibilitychange", () => {
  if (document.hidden) blank();
  else restore();
});
if (
  !accountPage &&
  (claim ? !token : !!fragment || !id.safeParse(reservation).success)
)
  stop();
else restore();

fragment = "";
