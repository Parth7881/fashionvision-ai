import { useState, useRef, useEffect } from "react";
import { z } from "zod";
import type { components } from "./api";
import { Looks, visit } from "./pieces";

const id = z.uuid(),
  date = z.iso.datetime({ offset: true });
const session = z.strictObject({
  stage: z.enum(["signed_out", "code", "verified"]),
  label: z.string().nullable(),
  expires: date.nullable(),
  csrf: z
    .string()
    .regex(/^[a-f0-9]{64}$/)
    .nullable(),
  automatic: z.boolean(),
});
const summary = z.strictObject({
  id,
  saved_at: date,
  brand: z.string(),
  garment: z.string(),
  items: z.number().int().positive(),
  favourite: z.boolean(),
  version: z.number().int().positive(),
});
const page = z.strictObject({
  visits: z.array(summary).max(10),
  next_cursor: z.string().regex(/^\d+$/).nullable(),
});
const detail = z.strictObject({
  id,
  saved_at: date,
  looks: visit.shape.looks,
  stock_revision: visit.shape.stock_revision,
  note: z.string().max(400),
  version: z.number().int().positive(),
  favourite: z.boolean(),
});
const removed = z.strictObject({ removed: z.boolean() });
type Session = components["schemas"]["Session"];
type Detail = components["schemas"]["Detail"];
type Page = components["schemas"]["Page"];
type Mode = components["schemas"]["Scope"]["mode"];
const itemPath = "/account/visits/";
const rid = location.pathname.startsWith(itemPath)
  ? location.pathname.slice(itemPath.length)
  : "";
const channel =
  "BroadcastChannel" in window ? new BroadcastChannel("fv-account") : null;
const format = (value: string) =>
  new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
class Status extends Error {
  constructor(readonly code: number) {
    super();
  }
}
async function request(
  path: string,
  signal: AbortSignal,
  s?: Session,
  body?: unknown,
  key?: string,
) {
  const res = await fetch(
    "/v3/" + (path.startsWith("reservations/") ? path : "account/" + path),
    {
      method: body ? "POST" : "GET",
      credentials: "same-origin",
      mode: "same-origin",
      redirect: "error",
      cache: "no-store",
      referrerPolicy: "no-referrer",
      signal: AbortSignal.any([signal, AbortSignal.timeout(9000)]),
      headers: {
        "X-FV-Guest": "1",
        ...(s?.csrf ? { "X-FV-CSRF": s.csrf } : {}),
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...(key ? { "Idempotency-Key": key } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    },
  );
  if (!res.ok) throw new Status(res.status);
  return res.json();
}

export function Account({ guest }: { guest?: string }) {
  const [s, set] = useState<Session>();
  const [list, setList] = useState<Page>();
  const [record, setRecord] = useState<Detail>();
  const [message, say] = useState("");
  const [form, show] = useState<"login" | "register" | null>(
    guest ? null : location.pathname === "/account/access" ? "login" : null,
  );
  const [email, address] = useState("");
  const [waiting, busy] = useState(false);
  const [confirm, ask] = useState<string>();
  const [opt, toggle] = useState(false);
  const [cursor, move] = useState("");
  const [changed, conflict] = useState(false);
  const [retry, uncertain] = useState(false);
  const [note, write] = useState("");
  const [star, mark] = useState(false);
  const operation = useRef<{ id: string; key: string; version: number } | null>(
    null,
  );
  const lock = useRef(false);
  const polling = useRef(false);
  const controller = useRef(new AbortController());
  const automatic = useRef(false);
  const pageRef = useRef("");
  const current = useRef<Session | undefined>(undefined);
  function reset() {
    controller.current.abort();
    controller.current = new AbortController();
    setRecord(undefined);
    setList(undefined);
    set(undefined);
    current.current = undefined;
    lock.current = false;
    address("");
    write("");
    mark(false);
    ask(undefined);
    operation.current = null;
    busy(false);
    toggle(false);
    uncertain(false);
    conflict(false);
  }
  function update(next: Session) {
    current.current = next;
    set(next);
  }
  function valid(signal: AbortSignal) {
    return !signal.aborted && !document.hidden;
  }
  async function task(
    action: (signal: AbortSignal) => Promise<void>,
    quiet = false,
  ) {
    if (document.hidden) return;
    // A background refresh must never consume the shopper's next click.
    if (lock.current) {
      if (quiet || !polling.current) return;
      controller.current.abort();
      controller.current = new AbortController();
    }
    polling.current = quiet;
    const signal = controller.current.signal;
    lock.current = true;
    if (!quiet) {
      busy(true);
      say("");
    }
    try {
      await action(signal);
    } catch (e) {
      if (!valid(signal)) return;
      if (
        e instanceof Status &&
        (e.code === 403 || e.code === 401) &&
        current.current?.stage !== "code"
      ) {
        reset();
        say("Session changed. Reload to sign in again.");
        return;
      }
      if (quiet || e instanceof z.ZodError) {
        setRecord(undefined);
        setList(undefined);
      }
      say(
        e instanceof Status
          ? e.code === 429
            ? "Request limit reached. Please wait before trying again."
            : e.code === 401
              ? "Code incorrect or expired. Check the email and code."
              : e.code === 404
                ? "Visit unavailable. Return to your saved visits."
                : e.code === 409
                  ? "This visit changed or is unavailable. Refresh before continuing."
                  : e.code === 422
                    ? "Check the information you entered."
                    : "Unable to confirm this action. Please refresh."
          : "Connection interrupted. Check your saved visits before trying again.",
      );
    } finally {
      if (!signal.aborted) {
        lock.current = false;
        busy(false);
      }
    }
  }
  async function load(
    a: Session,
    signal: AbortSignal,
    c = "",
    refresh = false,
  ) {
    if (guest || a.stage !== "verified") return;
    if (rid) {
      if (!id.safeParse(rid).success) throw new Status(404);
      const v: Detail = detail.parse(await request("visits/" + rid, signal, a));
      if (v.id !== rid) throw new Status(404);
      if (!valid(signal)) return;
      if (!refresh) {
        write(v.note);
        mark(v.favourite);
        conflict(false);
      } else if (record && record.version !== v.version) conflict(true);
      setRecord(v);
    } else {
      const p: Page = page.parse(
        await request("visits" + (c ? "?cursor=" + c : ""), signal, a),
      );
      if (valid(signal)) {
        setList(p);
        move(c);
        pageRef.current = c;
      }
    }
  }
  async function initialize(signal: AbortSignal) {
    const a: Session = session.parse(await request("session", signal));
    if (!valid(signal)) return;
    update(a);
    await load(a, signal);
  }
  useEffect(() => {
    void task(initialize);
    function change() {
      reset();
      say("Account updated in another tab. Reload to continue.");
    }
    channel?.addEventListener("message", change);
    return () => {
      controller.current.abort();
      channel?.removeEventListener("message", change);
    };
  }, []);
  useEffect(() => {
    if (!s || s.stage === "signed_out") return;
    const timer = setInterval(
      () =>
        void task(async (signal) => {
          const next = session.parse(await request("session", signal));
          if (!valid(signal)) return;
          if (next.csrf !== s.csrf) {
            reset();
            say("Session ended. Reload to continue.");
            return;
          }
          if (next.automatic !== s.automatic) update(next);
          if (!operation.current)
            await load(next, signal, pageRef.current, true);
        }, true),
      5000,
    );
    return () => clearInterval(timer);
  }, [s, record, confirm]);
  async function save(a: Session, mode: Mode, signal: AbortSignal) {
    if (!guest || a.stage !== "verified") return;
    const key = crypto.randomUUID();
    const post = () =>
      request("reservations/" + guest + "/save", signal, a, { mode }, key);
    let result;
    try {
      result = await post();
    } catch (e) {
      if (!valid(signal) || (e instanceof Status && e.code < 500)) throw e;
      result = await post();
    }
    if (z.strictObject({ visit_id: id }).parse(result).visit_id !== guest)
      throw new Status(409);
    if (valid(signal)) location.replace(itemPath + guest);
  }
  useEffect(() => {
    if (guest && s?.automatic && !automatic.current) {
      automatic.current = true;
      void task((signal) => save(s, "automatic", signal));
    }
  }, [s, guest]);
  function logout() {
    if (!s) return;
    void task(async (signal) => {
      const result = session.parse(await request("logout", signal, s, {}));
      if (!valid(signal) || result.stage !== "signed_out") return;
      channel?.postMessage("end");
      reset();
      location.replace("/account/access");
    });
  }
  async function remove(signal: AbortSignal, tryRecovery = false) {
    if (!s) return;
    const op = operation.current;
    if (!op) return;
    const path = "visits/" + op.id;
    const check = async () =>
      removed.parse(await request(path + "/deletions/" + op.key, signal, s))
        .removed;
    setRecord(undefined);
    setList(undefined);
    ask(undefined);
    write("");
    uncertain(true);
    let done = false;
    if (tryRecovery) done = await check();
    else {
      try {
        done = removed.parse(
          await request(
            path + "/delete",
            signal,
            s,
            { confirm: "delete", version: op.version },
            op.key,
          ),
        ).removed;
      } catch {
        if (valid(signal)) done = await check();
      }
    }
    if (!valid(signal)) return;
    if (done) {
      channel?.postMessage("removed");
      location.replace("/account");
      return;
    }
    say(
      "Deletion is not confirmed. Check again or open saved visits to review.",
    );
  }
  const notice = message ? (
    <p className="notice" role="status">
      {message}
    </p>
  ) : null;
  const reload = (
    <button className="plain" onClick={() => location.reload()}>
      Reload
    </button>
  );
  if (!s)
    return (
      <div className="account">
        {notice}
        {message ? reload : <small>Checking account…</small>}
      </div>
    );
  const link = <a href="/account">Saved visits</a>;
  const signed = s.stage === "verified";
  const disabled = waiting || !signed;
  const signout = (
    <button className="plain" disabled={waiting} onClick={logout}>
      Sign out
    </button>
  );
  if (!signed) {
    const verify = s.stage === "code";
    return (
      <div className={"account " + (guest ? "inline" : "")}>
        {guest ? <h2>Keep your looks</h2> : <h1>Saved visits</h1>}
        {notice}
        {!form && !verify ? (
          <>
            <p>Sign in to keep your looks and sizes after this visit ends.</p>
            <div className="actions">
              <button onClick={() => show("login")}>Sign in</button>
              <button className="plain" onClick={() => show("register")}>
                Register
              </button>
            </div>
          </>
        ) : (
          <form
            key={s.csrf || form}
            onSubmit={(e) => {
              e.preventDefault();
              const data = new FormData(e.currentTarget);
              void task(async (signal) => {
                const next = session.parse(
                  await request(
                    verify ? "verify" : "code",
                    signal,
                    s,
                    verify
                      ? { email, code: data.get("code") }
                      : { email, purpose: form },
                  ),
                );
                if (!valid(signal)) return;
                update(next);
                if (next.stage === "verified") {
                  channel?.postMessage("signed-in");
                  address("");
                  if (!guest) {
                    location.replace("/account");
                    return;
                  }
                  say("Signed in. Choose whether to save this visit.");
                }
              });
            }}
          >
            <p>
              {verify
                ? "Enter the six-digit code for " +
                  s.label +
                  ". It expires within five minutes."
                : form === "register"
                  ? "Create an account with an email code."
                  : "Sign in with a code sent to your email."}
            </p>
            <label>
              Email
              <input
                name="email"
                type="email"
                required
                autoComplete="email"
                maxLength={254}
                value={email}
                onChange={(e) => address(e.target.value)}
              />
            </label>
            {verify && (
              <label>
                Email code
                <input
                  name="code"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  required
                />
              </label>
            )}
            <button disabled={waiting}>
              {verify ? "Verify code" : "Send code"}
            </button>
            {verify ? (
              <button
                type="button"
                className="plain"
                disabled={waiting}
                onClick={() => {
                  show("login");
                  update({ stage: "signed_out", automatic: false });
                  say("Wait at least one minute between codes.");
                }}
              >
                Request a new code
              </button>
            ) : (
              <button
                className="plain"
                type="button"
                disabled={waiting}
                onClick={() => show(form === "login" ? "register" : "login")}
              >
                {form === "login" ? "Register" : "Sign in"}
              </button>
            )}
          </form>
        )}
      </div>
    );
  }
  const preference = s.automatic ? (
    <button
      className="plain"
      disabled={waiting}
      onClick={() =>
        void task(async (signal) => {
          const next = session.parse(
            await request("disable-auto-save", signal, s, {}),
          );
          if (valid(signal)) {
            update(next);
            say("Automatic saving is off.");
          }
        })
      }
    >
      Turn off automatic saving
    </button>
  ) : null;
  if (guest)
    return (
      <div className="account inline">
        <h2>Save to {s.label}</h2>
        <p>
          Keep the items and size advice in your account. Photos are excluded.
        </p>
        {notice}
        {!s.automatic && (
          <label className="check">
            <input
              type="checkbox"
              checked={opt}
              onChange={(e) => toggle(e.target.checked)}
            />
            Also save future approved visits during this sign-in
          </label>
        )}
        <button
          disabled={disabled}
          onClick={() =>
            void task((signal) => save(s, opt ? "also_future" : "once", signal))
          }
        >
          Save this visit
        </button>
        {preference}
        <div className="line">
          {link}
          {signout}
        </div>
      </div>
    );

  const deleteButton = (v: { id: string; version: number }) =>
    confirm === v.id ? (
      <div className="danger">
        <p>Delete this visit and its private note? This cannot be undone.</p>
        <div className="actions">
          <button
            className="plain"
            disabled={waiting}
            onClick={() => ask(undefined)}
          >
            Cancel
          </button>
          <button
            disabled={waiting}
            onClick={() => {
              operation.current = {
                id: v.id,
                version: v.version,
                key: crypto.randomUUID(),
              };
              void task((signal) => remove(signal));
            }}
          >
            Confirm delete
          </button>
        </div>
      </div>
    ) : (
      <button
        className="plain danger"
        disabled={disabled}
        onClick={() => ask(v.id)}
      >
        Delete visit
      </button>
    );
  return (
    <div className="account">
      <div className="line">
        <small>{s.label}</small>
        {signout}
      </div>
      {rid ? <div>{link}</div> : <h1>Saved visits</h1>}
      {notice}
      {retry ? (
        <>
          <p>Your visit is hidden while deletion is checked.</p>
          <button
            disabled={disabled}
            onClick={() => void task((signal) => remove(signal, true))}
          >
            Check deletion
          </button>
          {link}
        </>
      ) : rid ? (
        record ? (
          <>
            <h1>Saved looks</h1>
            <p>{format(record.saved_at)} · Stock updates while open</p>
            <Looks v={record} />
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void task(async (signal) => {
                  const data = z
                    .strictObject({ version: z.number().int() })
                    .parse(
                      await request("visits/" + rid + "/edit", signal, s, {
                        note,
                        favourite: star,
                        version: record.version,
                      }),
                    );
                  if (!valid(signal)) return;
                  setRecord({
                    ...record,
                    note: note.trim(),
                    favourite: star,
                    version: data.version,
                  });
                  write(note.trim());
                  say("Changes saved.");
                });
              }}
            >
              <label>
                Private note
                <textarea
                  value={note}
                  maxLength={400}
                  rows={3}
                  onChange={(e) => write(e.target.value)}
                />
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={star}
                  onChange={(e) => mark(e.target.checked)}
                />
                Favourite visit
              </label>
              {changed && <p>This visit has changed. Reload before editing.</p>}
              <button
                disabled={
                  disabled ||
                  changed ||
                  !!confirm ||
                  (record.note === note && star === record.favourite)
                }
              >
                Save changes
              </button>
            </form>
            {changed ? reload : deleteButton(record)}
          </>
        ) : message ? (
          reload
        ) : (
          <p>Checking availability…</p>
        )
      ) : (
        <>
          {preference}
          {list ? (
            <>
              {list.visits.length === 0 ? (
                <p>
                  No saved visits yet. Approve a store QR and choose Save this
                  visit to keep your looks here.
                </p>
              ) : (
                list.visits.map((v) => (
                  <section className="entry" key={v.id}>
                    <small>
                      {format(v.saved_at)} · {v.items}{" "}
                      {v.items === 1 ? "look" : "looks"}
                      {v.favourite ? " · Favourite" : ""}
                    </small>
                    <h3>
                      <a href={itemPath + v.id}>
                        {v.brand} {v.garment.replaceAll("_", " ")}
                      </a>
                    </h3>
                    {deleteButton(v)}
                  </section>
                ))
              )}
              <div className="actions">
                {cursor && (
                  <button
                    className="plain"
                    disabled={disabled}
                    onClick={() => void task((signal) => load(s, signal))}
                  >
                    Newest visits
                  </button>
                )}
                {list.next_cursor && (
                  <button
                    disabled={disabled}
                    onClick={() =>
                      void task((signal) => load(s, signal, list.next_cursor!))
                    }
                  >
                    Older visits
                  </button>
                )}
              </div>
            </>
          ) : message ? (
            reload
          ) : (
            <p>Checking history…</p>
          )}
        </>
      )}
    </div>
  );
}
