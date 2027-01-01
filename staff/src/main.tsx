import { useEffect, useSyncExternalStore, useRef } from "react";
import { createRoot } from "react-dom/client";
import { roles, transport } from "./http.ts";
import { Session } from "./session.ts";
import { PairReview } from "./pairReview.tsx";
import { Desk } from "./desk.tsx";
import { Invitations, Manage, Recovery } from "./setup.tsx";
import "./store.css";
import "./night.css";
function configured() {
  try {
    return new Session(
      transport({
        api: import.meta.env.VITE_FV_API,
        identity: import.meta.env.VITE_FV_IDENTITY,
        publishable: import.meta.env.VITE_FV_PUBLISHABLE,
      }),
      import.meta.env.VITE_FV_STAFF_SETUP === "1",
    );
  } catch {
    return null;
  }
}
const session = configured();
function Shop({ small = false }: { small?: boolean }) {
  return (
    <svg
      aria-hidden="true"
      className={small ? "small" : "shop"}
      fill="none"
      viewBox="0 0 64 64"
      stroke="currentColor"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M10 25v31h44V25M6 20 12 8h40l6 12v4c0 8-13 8-13 0 0 8-13 8-13 0 0 8-13 8-13 0 0 8-13 8-13 0v-4ZM6 20h52M19 20l3-12m10 12V8m13 12L42 8M18 56V37h12v19m7-19h10v10H37z" />
    </svg>
  );
}
function Access({ session: s }: { session: Session }) {
  const v = useSyncExternalStore(s.subscribe, s.snapshot);
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    head.current?.focus();
  }, [v.kind]);
  useEffect(() => {
    function visibility() {
      if (document.hidden) s.hide();
      else void s.resume();
    }
    function offline() {
      void s.exit("Connection lost. Sign in again when you’re online.");
    }
    function close() {
      void s.exit();
    }
    document.addEventListener("visibilitychange", visibility);
    window.addEventListener("offline", offline);
    window.addEventListener("pagehide", close);
    return () => {
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("offline", offline);
      window.removeEventListener("pagehide", close);
    };
  }, [s]);
  if (v.kind === "active" && import.meta.env.VITE_FV_BRANCH_DESK === "1") {
    return (
      <Desk
        session={s}
        key={v.branch.store_id}
        branch={v.branch}
        until={v.until}
      />
    );
  }
  const title = {
    login: "Staff sign-in",
    busy: "One moment",
    branches:
      v.kind === "branches" && !v.list.length
        ? v.inbox?.offers.length
          ? "Set up branch access"
          : "No branches assigned"
        : "Choose a branch",
    active: "Branch access confirmed",
    locked: "Session locked",
    retry: "Connection interrupted",
  }[v.kind];
  return (
    <section className="content">
      <h1 tabIndex={-1} ref={head}>
        {title}
      </h1>
      {v.kind === "login" && (
        <>
          <p>Use the account linked to your store.</p>
          {v.message && (
            <div className="notice" role="status">
              {v.message}
            </div>
          )}
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const data = new FormData(event.currentTarget);
              event.currentTarget.reset();
              void s.login(
                String(data.get("email")),
                String(data.get("password")),
              );
            }}
          >
            <label>
              Work email
              <input
                required
                type="email"
                name="email"
                autoComplete="username"
                maxLength={254}
                placeholder="name@store.com"
              />
            </label>
            <label>
              Password
              <input
                required
                type="password"
                name="password"
                autoComplete="current-password"
                maxLength={512}
              />
            </label>
            <button className="primary">
              Sign in <span aria-hidden="true">→</span>
            </button>
          </form>
          {s.setup ? (
            <Recovery session={s} />
          ) : (
            <small>
              Need access? Ask your store owner to link your account.
            </small>
          )}
        </>
      )}
      {v.kind === "busy" && <p role="status">{v.message}</p>}
      {v.kind === "branches" && (
        <>
          <p>
            {v.list.length
              ? "Select where you’re working today. Your access can vary by branch."
              : v.inbox?.offers.length
                ? "Check the branch and role before accepting."
                : "Ask your store owner to add you to a branch."}
          </p>
          {v.message && (
            <div className="notice" role="status">
              {v.message}
            </div>
          )}
          <div className="list">
            {v.list.map((b) => (
              <button
                className="branch"
                key={b.store_id}
                onClick={() => s.choose(b.store_id)}
              >
                <Shop small />
                <span>
                  <bdi>{b.name}</bdi>
                  <small>
                    {roles[b.staff_role]} · {b.store_id.slice(-8).toUpperCase()}
                  </small>
                </span>
                <span className="arrow" aria-hidden="true">
                  →
                </span>
              </button>
            ))}
          </div>
          {v.inbox && <Invitations session={s} inbox={v.inbox} />}
        </>
      )}
      {v.kind === "active" && (
        <>
          <p>
            Signed in to this branch until{" "}
            {new Date(v.until).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
            .
          </p>
          <div className="branch selected">
            <Shop small />
            <span>
              <bdi>{v.branch.name}</bdi>
              <small>
                {roles[v.branch.staff_role]} ·{" "}
                {v.branch.store_id.slice(-8).toUpperCase()}
              </small>
            </span>
          </div>
          {s.setup && v.branch.staff_role === "owner" && (
            <Manage key={v.branch.store_id} session={s} />
          )}
          {import.meta.env.VITE_FV_OUTFIT_REVIEWS === "1" &&
            v.branch.staff_role !== "cashier" && (
              <PairReview key={v.branch.store_id} session={s} />
            )}
          <button className="primary" onClick={() => s.branches()}>
            Switch branch <span aria-hidden="true">⇄</span>
          </button>
        </>
      )}
      {v.kind === "retry" && (
        <>
          <p>We couldn’t confirm your branch. Retry the same selection.</p>
          <button
            className="primary"
            onClick={() => s.choose(v.branch.store_id)}
          >
            Retry selection
          </button>
        </>
      )}
      {v.kind === "locked" && (
        <button className="primary" onClick={() => s.resume()}>
          Check access
        </button>
      )}
      {v.kind !== "login" && (
        <button className="text" onClick={() => s.exit()}>
          {v.kind === "busy" ? "Cancel and sign out" : "Sign out"}
        </button>
      )}
    </section>
  );
}
function App() {
  return (
    <main>
      <header>
        <div className="logo">
          <i>
            F<span>V</span>
          </i>
          Fashion Vision
        </div>
        <span className="desk">Store workspace</span>
      </header>
      <div className="layout">
        <aside>
          <div className="pattern" />
          <Shop />
          <div className="caption">
            <span>STORE OPERATIONS</span>
            <h2>
              One branch
              <br />
              at a time.
            </h2>
            <p>Check your location and role before working with store stock.</p>
          </div>
        </aside>
        {session ? (
          <Access session={session} />
        ) : (
          <section className="content">
            <h1>Store setup required</h1>
            <p>
              This build has no configured sign-in service. Contact your
              administrator.
            </p>
          </section>
        )}
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
