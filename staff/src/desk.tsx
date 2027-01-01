import { useEffect, useRef, useState } from "react";
import type { Branch } from "./http.ts";
import { roles, Rejected } from "./http.ts";
import type {
  Change,
  Member,
  History,
  Overview,
  Device,
} from "./deskContract.ts";
import type { Session } from "./session.ts";
import { Manage } from "./setup.tsx";
import { PairReview } from "./pairReview.tsx";
import "./desk.css";
import { DeskIcon } from "./deskIcon.tsx";
import "./workspace.css";
import { Reports } from "./reports.tsx";
import { WeeklyActivity } from "./activity.tsx";
import { classifyStock, watchStock } from "./stockWatch.ts";
import { Counter } from "./counter.tsx";
import { Catalogue } from "./catalogue.tsx";
import { Receiving } from "./receiving.tsx";

type Panel =
  | "Overview"
  | "Reports"
  | "Team"
  | "Devices"
  | "History"
  | "Pairing"
  | "Settings"
  | "Sales & returns"
  | "Receiving"
  | "Catalogue";
type Prompt = { change: Change; title: string; detail: string };
type Confirm = (value: Prompt) => void;
const labels = { ...roles, disabled: "Disabled" };
function stamp(date: string, zone: string, precise = false) {
  try {
    return new Date(date).toLocaleString("en-GB", {
      timeZone: zone,
      dateStyle: "medium",
      timeStyle: precise ? "medium" : "short",
    });
  } catch {
    return Number.isFinite(Date.parse(date))
      ? new Date(date).toISOString()
      : "Time unavailable";
  }
}
const actionLabels = {
  access: "Staff access",
  limit: "Earlier expiry",
  revoke: "Phone revocation",
  zone: "Reporting time zone",
};
function auditValue(
  action: keyof typeof actionLabels,
  value: string | null,
  zone: string,
) {
  if (!value) return "—";
  if (action === "access")
    return value.replace("catalogue_editor", "catalogue editor");
  if (action === "zone") return value;
  return stamp(
    value.replace(" ", "T").replace(/([+-]\d\d)$/, "$1:00"),
    zone,
    true,
  );
}
function OverviewTable({
  data: d,
  session,
  openReport,
}: {
  data: Overview;
  session: Session;
  openReport: () => void;
}) {
  return (
    <>
      <div className="overview-top">
        <div className="metrics">
          {(
            [
              ["Available pieces", d.available, "In published stock"],
              ["Published variants", d.published, d.empty + " with zero stock"],
              ["Never received", d.unreceived, "Published variants"],
              ["Unpublished drafts", d.drafts, "Not available to customers"],
            ] as const
          ).map(
            ([label, n, hint], i) =>
              n !== null && (
                <div key={label}>
                  <DeskIcon
                    name={
                      i === 0
                        ? "Bag"
                        : i === 1
                          ? "Catalogue"
                          : i === 2
                            ? "Receiving"
                            : "History"
                    }
                  />
                  <span>{label}</span>
                  <b>{n.toLocaleString()}</b>
                  <small>{hint}</small>
                </div>
              ),
          )}
        </div>
        {d.role === "owner" && (
          <WeeklyActivity
            key={d.observed_at}
            snapshot={d}
            session={session}
            openReport={openReport}
          />
        )}
      </div>
      {d.sales !== null && (
        <div className="today">
          <b>Today · {d.zone}</b>
          <span>
            {d.sales} {d.sales === 1 ? "sale" : "sales"}
          </span>
          <span>{d.sold} pieces sold</span>
          <span>{d.returned} returned</span>
        </div>
      )}
      <div className="overview-bottom">
        <section className="recent-stock">
          <h2>Recently published</h2>
          {!d.recent.length ? (
            <p>No published variants in this branch.</p>
          ) : (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Item code</th>
                    <th>Size</th>
                    <th>Published · {d.zone}</th>
                    <th>Available</th>
                  </tr>
                </thead>
                <tbody>
                  {d.recent.map((r) => (
                    <tr key={r.variant}>
                      <td>
                        <bdi>{r.code || r.variant}</bdi>
                      </td>
                      <td>{r.size}</td>
                      <td>{stamp(r.published, d.zone)}</td>
                      <td>
                        <b>{r.quantity}</b>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {d.published > d.recent.length && (
            <small>
              Showing the latest {d.recent.length} of {d.published} variants.
            </small>
          )}
        </section>
      </div>
    </>
  );
}
function EditMember({
  member: m,
  confirm,
}: {
  member: Member;
  confirm: Confirm;
}) {
  const current = m.active ? m.role : "disabled";
  const [role, setRole] = useState<keyof typeof labels>(current);
  const [publish, setPublish] = useState(m.publish);
  const who = m.staff_id ?? m.id;
  const changed = role !== current || publish !== m.publish;
  return (
    <article className="desk-row">
      <div>
        <b>
          {labels[current]}
          {m.self ? " · You" : ""}
          {m.publish ? " · Publish enabled" : ""}
        </b>
        <small>
          {m.staff_id ? "Staff ID" : "Account ID"} · {who}
        </small>
      </div>
      {!m.self && (
        <div className="fields">
          <select
            aria-label={"Access for " + who}
            value={role}
            onChange={(e) => {
              setRole(e.target.value as typeof role);
              setPublish(false);
            }}
          >
            {(Object.keys(labels) as (keyof typeof labels)[]).map((k) => (
              <option
                key={k}
                value={k}
                disabled={
                  (k === "owner" && (!m.staff_id || !m.active)) ||
                  (!m.staff_id && !m.active && k !== "disabled")
                }
              >
                {labels[k]}
              </option>
            ))}
          </select>
          {role === "catalogue_editor" && (
            <label>
              <input
                type="checkbox"
                checked={publish}
                onChange={(e) => setPublish(e.target.checked)}
              />
              Publish grant
            </label>
          )}
          <button
            disabled={!changed}
            onClick={() =>
              confirm({
                title: "Change branch access?",
                detail:
                  who +
                  " → " +
                  labels[role] +
                  (publish ? " with publication rights" : "") +
                  ". Current branch sessions will end.",
                change: {
                  action: "access",
                  target: m.id,
                  version: m.version,
                  role,
                  publish,
                },
              })
            }
          >
            Review change
          </button>
        </div>
      )}
    </article>
  );
}
function Phone({
  device: p,
  zone,
  confirm,
}: {
  device: Device;
  zone: string;
  confirm: Confirm;
}) {
  const ref = { target: p.id, expires: p.expires, limit: p.limit };
  return (
    <article className="desk-row">
      <div>
        <b>Store phone · {p.state}</b>
        <small>{p.id}</small>
        <small>
          {p.revoked
            ? "Revoked " + stamp(p.revoked, zone)
            : "Session ends " + stamp(p.expires, zone)}{" "}
          · {zone}
        </small>
        {p.renew && (
          <small>
            Renewal deadline ·{" "}
            {stamp(
              p.limit && Date.parse(p.limit) < Date.parse(p.renew)
                ? p.limit
                : p.renew,
              zone,
            )}
          </small>
        )}
      </div>
      {p.state !== "revoked" && (
        <div className="fields">
          {p.state === "active" && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const minutes = Number(
                  new FormData(e.currentTarget).get("minutes"),
                );
                const until = new Date(
                  Date.now() + minutes * 60000,
                ).toISOString();
                confirm({
                  title: "Shorten phone access?",
                  detail:
                    p.id +
                    " · End by " +
                    stamp(until, zone) +
                    " " +
                    zone +
                    ". A later deadline will be refused.",
                  change: { ...ref, action: "limit", until },
                });
              }}
            >
              <label>
                Minutes left
                <input
                  type="number"
                  name="minutes"
                  min="1"
                  max="480"
                  defaultValue="5"
                  required
                />
              </label>
              <button>Set earlier expiry</button>
            </form>
          )}
          <button
            className="danger"
            onClick={() =>
              confirm({
                title: "Revoke this phone?",
                detail:
                  p.id +
                  " · Active fittings will close and unsaved handoffs will be cancelled. Replacement requires enrolment with a fresh key.",
                change: { ...ref, action: "revoke" },
              })
            }
          >
            Revoke phone
          </button>
        </div>
      )}
    </article>
  );
}
function Settings({ data, confirm }: { data: Overview; confirm: Confirm }) {
  const [zone, setZone] = useState(data.zone);
  return (
    <form
      className="zone"
      onSubmit={(e) => {
        e.preventDefault();
        confirm({
          title: "Change reporting day?",
          detail:
            "Daily totals will use midnight in " +
            zone +
            ". Recorded transactions stay unchanged.",
          change: { action: "zone", zone, version: data.version },
        });
      }}
    >
      <label>
        Reporting time zone
        <input
          required
          maxLength={80}
          value={zone}
          list="zones"
          onChange={(e) => setZone(e.target.value)}
        />
      </label>
      <datalist id="zones">
        {[
          "UTC",
          "Asia/Kolkata",
          "Asia/Dubai",
          "Europe/London",
          "America/New_York",
        ].map((z) => (
          <option key={z}>{z}</option>
        ))}
      </datalist>
      <p>Enter an IANA time zone such as Asia/Kolkata for branch totals.</p>
      <button disabled={zone === data.zone}>Review time zone</button>
    </form>
  );
}

export function Desk({
  session: s,
  branch,
  until,
}: {
  session: Session;
  branch: Branch;
  until: number;
}) {
  const [panel, setPanel] = useState<Panel>("Overview");
  const [data, setData] = useState<Overview & { cursor: string }>();
  const [events, setEvents] = useState<History>();
  const [prompt, setPrompt] = useState<Prompt>();
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [failure, setFailure] = useState(false);
  const gate = useRef(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const owner = branch.staff_role === "owner";
  const tabs: Panel[] = ["Overview"];
  if (
    import.meta.env.VITE_FV_COUNTER === "1" &&
    branch.staff_role !== "catalogue_editor"
  )
    tabs.push("Sales & returns");
  if (
    import.meta.env.VITE_FV_CATALOGUE_IMPORT === "1" &&
    branch.staff_role !== "cashier"
  )
    tabs.push("Catalogue");
  if (import.meta.env.VITE_FV_RECEIVING === "1" && tabs.includes("Catalogue"))
    tabs.push("Receiving");
  const [correction, setCorrection] = useState<string>();

  if (
    import.meta.env.VITE_FV_OUTFIT_REVIEWS === "1" &&
    branch.staff_role !== "cashier"
  )
    tabs.push("Pairing");
  if (owner) tabs.push("Reports", "Team", "Devices", "History", "Settings");

  async function load(next: Panel, change?: Change, before?: string) {
    if (gate.current) return;
    gate.current = true;
    setBusy(true);
    setStatus("");
    setFailure(false);
    let message = "";
    try {
      if (change) {
        try {
          await s.change(change, crypto.randomUUID());
          message = "Change saved.";
        } catch (e) {
          message =
            e instanceof Rejected && e.status === 409
              ? "No change saved. Check the latest values and expiry."
              : "Save unconfirmed. Check history before trying again.";
        }
      }
      const view = await s.overview();
      const log = next === "History" ? await s.history(before) : undefined;
      if (
        !navigator.onLine ||
        (data && BigInt(view.revision) < BigInt(data.revision))
      )
        throw new Rejected(503);
      setData(view);
      setEvents(log);
      setStatus(message);
      setPanel(next);
    } catch {
      setData(undefined);
      setEvents(undefined);
      setFailure(true);
      setStatus(message + " Branch data unavailable. Refresh to check access.");
    } finally {
      gate.current = false;
      setBusy(false);
    }
  }
  useEffect(() => {
    void load("Overview");
  }, []);
  useEffect(() => {
    heading.current?.focus();
  }, [panel]);
  useEffect(() => {
    if (prompt) dialog.current?.showModal();
    if (prompt || panel !== "Overview" || busy) return;
    const started = performance.now();
    const unavailable = () => {
      if (gate.current) return;
      setData(undefined);
      setFailure(true);
      setStatus("Stock unavailable. Reconnecting…");
    };
    return watchStock(async (current, resumed) => {
      if (gate.current) return;
      // Full periodic refresh covers publication, permissions and day rollover
      // even when no piece changed. A revision read never reserves stock.
      if (!data || resumed || performance.now() - started >= 60000) {
        await load("Overview");
        return;
      }
      try {
        const page = await s.changes(data.cursor);
        if (
          current() &&
          !gate.current &&
          classifyStock(data.revision, page) !== "same"
        )
          await load("Overview");
      } catch (error) {
        if (!current() || gate.current) return;
        if (error instanceof Rejected && error.status === 409)
          await load("Overview");
        else unavailable();
      }
    }, unavailable);
  }, [s, panel, prompt, data, busy]);
  useEffect(() => {
    // Verify while a form or confirmation is open without resetting edits.
    if (failure || (panel === "Overview" && !prompt)) return;
    let current = true;
    const tick = setInterval(() => {
      if (gate.current) return;
      void s.checkDeskAccess().catch(() => {
        if (current)
          void s.exit("Branch access could not be verified. Sign in again.");
      });
    }, 60000);
    return () => {
      current = false;
      clearInterval(tick);
    };
  }, [s, panel === "Overview" && !prompt, failure]);
  const roster = data?.roster;
  return (
    <section className="desk-page">
      <div className="desk-bar">
        <div className="branch-title">
          <DeskIcon name="Store" />
          <div>
            <bdi>{branch.name}</bdi>
            <small>
              {roles[branch.staff_role]} ·{" "}
              {branch.store_id.slice(-8).toUpperCase()} · Session until{" "}
              {new Date(until).toLocaleTimeString()}
            </small>
          </div>
        </div>
        <div className="fields">
          <button onClick={() => s.branches()}>
            <DeskIcon name="Switch" />
            Switch branch
          </button>
          <button onClick={() => s.exit()}>
            <DeskIcon name="Exit" />
            Sign out
          </button>
        </div>
      </div>
      <nav aria-label="Branch workspace">
        <div className="workspace-logo">
          <i>
            F<span>V</span>
          </i>
          Fashion Vision
        </div>
        <span className="nav-label">Workspace</span>
        {tabs.map((t) => (
          <button
            key={t}
            className={t === "Team" ? "administration" : undefined}
            disabled={busy}
            aria-current={panel === t ? "page" : undefined}
            onClick={() => {
              setCorrection(undefined);
              void load(t);
            }}
          >
            <DeskIcon name={t} />
            {t}
          </button>
        ))}
      </nav>
      <div className="desk-body">
        <div className="desk-head">
          <h1 ref={heading} tabIndex={-1}>
            {panel === "Overview" ? "Branch overview" : panel}
          </h1>
          <div className="fields">
            {data && panel !== "Reports" && panel !== "Sales & returns" && (
              <small>
                As of {stamp(data.observed_at, data.zone)} · {data.zone}
              </small>
            )}
            {panel !== "Reports" &&
              panel !== "Catalogue" &&
              panel !== "Receiving" &&
              panel !== "Sales & returns" && (
                <button disabled={busy} onClick={() => void load(panel)}>
                  Refresh
                </button>
              )}
          </div>
        </div>
        <div role="status">{busy ? "Checking the branch…" : status}</div>
        {data && !failure && (
          <fieldset disabled={busy}>
            {panel === "Overview" && (
              <OverviewTable
                data={data}
                session={s}
                openReport={() => void load("Reports")}
              />
            )}
            <div className="workspace-actions">
              {panel === "Overview" &&
                tabs.includes("Catalogue") &&
                !!data.drafts && (
                  <p>
                    <button onClick={() => void load("Catalogue")}>
                      Review supplier imports
                    </button>
                  </p>
                )}
              {panel === "Overview" && tabs.includes("Receiving") && (
                <button onClick={() => void load("Receiving")}>
                  Receive pieces
                </button>
              )}
            </div>
            {panel === "Catalogue" && (
              <Catalogue session={s} initial={correction} />
            )}
            {panel === "Sales & returns" && (
              <Counter
                session={s}
                owner={owner}
                stamp={(value) =>
                  stamp(value, data.zone, true) + " · " + data.zone
                }
              />
            )}
            {panel === "Receiving" && (
              <Receiving
                session={s}
                owner={owner}
                review={(batch) => {
                  setCorrection(batch);
                  void load("Catalogue");
                }}
              />
            )}
            {panel === "Team" && roster && (
              <>
                {s.setup && <Manage session={s} />}
                <h2>Branch members</h2>
                <p>
                  Changes end this branch’s sessions for the affected person.
                  You cannot change your own role.
                </p>
                {roster.members.map((m) => (
                  <EditMember key={m.version} member={m} confirm={setPrompt} />
                ))}
              </>
            )}
            {panel === "Devices" && roster && (
              <>
                <p>
                  Access status reflects the server’s records. Enrol replacement
                  phones through the store app.
                </p>
                {!roster.devices.length && <p>No phones registered.</p>}
                {roster.devices.map((p) => (
                  <Phone
                    key={p.id + p.expires}
                    device={p}
                    zone={data.zone}
                    confirm={setPrompt}
                  />
                ))}
              </>
            )}
            {panel === "Settings" && roster && (
              <Settings key={data.version} data={data} confirm={setPrompt} />
            )}
            {panel === "Pairing" && <PairReview session={s} />}
            {owner && panel === "Reports" && <Reports session={s} />}
            {panel === "History" && events && (
              <>
                <p>
                  Desktop access, device and time zone changes · {data.zone}
                </p>
                {!events.events.length && <p>No changes recorded.</p>}
                {events.events.map((e) => (
                  <article className="desk-row" key={e.id}>
                    <div>
                      <b>
                        {actionLabels[e.action]} · {e.result}
                      </b>
                      <small>By {e.actor}</small>
                      <small>
                        {e.target ?? branch.name} ·{" "}
                        {auditValue(e.action, e.previous, data.zone)} →{" "}
                        {e.action === "revoke"
                          ? "Revoke access"
                          : auditValue(e.action, e.value, data.zone)}
                      </small>
                    </div>
                    <small>{stamp(e.happened_at, data.zone)}</small>
                  </article>
                ))}
                {events.before && (
                  <button
                    onClick={() =>
                      void load(
                        "History",
                        undefined,
                        events.before ?? undefined,
                      )
                    }
                  >
                    Older changes
                  </button>
                )}
              </>
            )}
          </fieldset>
        )}
      </div>
      {prompt && (
        <dialog
          aria-labelledby="prompt"
          ref={dialog}
          onCancel={() => setPrompt(undefined)}
        >
          <h2 id="prompt">{prompt.title}</h2>
          <p>{prompt.detail}</p>
          <div className="fields">
            <button autoFocus onClick={() => setPrompt(undefined)}>
              Cancel
            </button>
            <button
              className="apply"
              onClick={() => {
                setPrompt(undefined);
                void load(panel, prompt.change);
              }}
            >
              Confirm change
            </button>
          </div>
        </dialog>
      )}
    </section>
  );
}
