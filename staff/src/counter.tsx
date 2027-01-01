import { useEffect, useRef, useState } from "react";
import { Rejected } from "./http.ts";
import type { Session } from "./session.ts";
import type {
  CounterAction,
  CounterQuery,
  Piece,
  View,
  Kind,
} from "./counterContract.ts";
import "./counter.css";
import { samePieces, watchStock } from "./stockWatch.ts";
import { DeskIcon } from "./deskIcon.tsx";

const titles: Record<Kind, string> = {
  sale: "Sale",
  return: "Restock",
  hold: "Inspection hold",
  release: "Release to stock",
  write_off: "Write-off",
};
const statuses: Record<Piece["status"], string> = {
  available: "Available",
  eligible: "Sold",
  returned: "Restocked",
  hold: "On hold",
  release: "Released",
  write_off: "Written off",
};
function pieceText(p: Piece) {
  return [p.code || p.sku, p.colour, p.size].filter(Boolean).join(" · ");
}
function Pieces({
  items,
  showPrior = true,
  remove,
}: {
  items: Piece[];
  showPrior?: boolean;
  remove?: (tag: string) => void;
}) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {remove ? (
              <>
                <th scope="col">Item and tag</th>
                <th scope="col">Basket</th>
              </>
            ) : (
              <>
                <th scope="col">Tag</th>
                <th scope="col">Item</th>
                {showPrior && <th scope="col">Before change</th>}
              </>
            )}
          </tr>
        </thead>
        <tbody>
          {items.map((p) => (
            <tr key={p.tag}>
              {remove ? (
                <td>
                  <b>{pieceText(p)}</b>
                  <small className="sale-number">
                    <bdi>{p.tag}</bdi>
                  </small>
                </td>
              ) : (
                <>
                  <td>
                    <bdi>{p.tag}</bdi>
                  </td>
                  <td>{pieceText(p)}</td>
                  {showPrior && <td>{statuses[p.status]}</td>}
                </>
              )}
              {remove && (
                <td>
                  <button
                    onClick={() => remove(p.tag)}
                    aria-label={"Remove " + p.tag}
                  >
                    Remove
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Inspection({
  sale,
  items,
  owner,
  submit,
}: {
  sale: string;
  items: Piece[];
  owner: boolean;
  submit: (v: CounterAction) => void;
}) {
  const canReturn = items.some((p) => p.status === "eligible");
  const canResolve = owner && items.some((p) => p.status === "hold");
  const [kind, setKind] = useState<Kind>(
      !canReturn && canResolve ? "release" : "return",
    ),
    [tags, setTags] = useState<string[]>([]),
    [reason, setReason] = useState(""),
    [checked, setChecked] = useState(false);
  const decision = kind === "release" || kind === "write_off";
  const valid =
    tags.length > 0 && checked && (kind === "return" || !!reason.trim());
  return (
    <>
      <h2>
        {canReturn || canResolve ? "Inspect returned pieces" : "Piece status"}
      </h2>
      {canReturn || canResolve ? (
        <>
          <div className="fields">
            <label>
              Disposition
              <select
                aria-label="Disposition"
                value={kind}
                onChange={(e) => {
                  setKind(e.target.value as Kind);
                  setTags([]);
                  setReason("");
                  setChecked(false);
                }}
              >
                {canReturn && (
                  <>
                    <option value="return">Restock after inspection</option>
                    <option value="hold">Hold for inspection</option>
                  </>
                )}
                {canResolve && (
                  <>
                    <option value="release">Release held pieces</option>
                    <option value="write_off">Write off held pieces</option>
                  </>
                )}
              </select>
            </label>
          </div>
        </>
      ) : (
        <small>
          No pieces eligible for your role. Held items require an owner
          decision.
        </small>
      )}
      {items.map((p) => (
        <div className="desk-row" key={p.tag}>
          <label>
            <input
              type="checkbox"
              checked={tags.includes(p.tag)}
              disabled={p.status !== (decision ? "hold" : "eligible")}
              onChange={(e) => {
                setChecked(false);
                setTags(
                  e.target.checked
                    ? [...tags, p.tag]
                    : tags.filter((t) => t !== p.tag),
                );
              }}
            />
            <bdi>{p.tag}</bdi> · {pieceText(p)}
          </label>
          <div>
            <b>{statuses[p.status]}</b>
            {p.reason && <small>{p.reason}</small>}
            {p.resolution && <small>{p.resolution}</small>}
          </div>
        </div>
      ))}
      {(canReturn || canResolve) && (
        <>
          {kind !== "return" && (
            <label>
              Inspection reason
              <input
                value={reason}
                maxLength={160}
                placeholder="Condition only, no customer details"
                onChange={(e) => {
                  setChecked(false);
                  setReason(e.target.value);
                }}
              />
            </label>
          )}
          <label className="attest">
            <input
              type="checkbox"
              disabled={!tags.length}
              checked={checked}
              onChange={(e) => setChecked(e.target.checked)}
            />
            I checked the selected tags and condition against this sale.
          </label>
          <button
            className="apply"
            disabled={!valid}
            onClick={() =>
              submit({
                action: "prepare",
                kind,
                sale,
                tags,
                inspected: true,
                reason: kind === "return" ? null : reason.trim(),
              })
            }
          >
            Review disposition
          </button>
        </>
      )}
    </>
  );
}
export function Counter({
  session: s,
  owner,
  stamp,
}: {
  stamp: (value: string) => string;
  session: Session;
  owner: boolean;
}) {
  const [view, setView] = useState<View>(),
    [query, setQuery] = useState<CounterQuery>({
      page: 0,
      held: false,
      tag: "",
    }),
    [items, setItems] = useState<Piece[]>([]),
    [scan, setScan] = useState(""),
    [filter, setFilter] = useState(""),
    [forceTag, setForceTag] = useState(false);
  const [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [offline, setOffline] = useState(!navigator.onLine);
  const alive = useRef(false),
    gate = useRef(false),
    confirmed = useRef<NonNullable<View["pending"]> | null>(null),
    retry = useRef<{ body: CounterAction; key: string } | null>(null),
    input = useRef<HTMLInputElement>(null);
  const pending = view?.pending;
  const [stockIssue, setStockIssue] = useState<"changed" | "unverified" | null>(
    null,
  );
  const review =
    pending?.kind === "sale" && pending.state === "prepared"
      ? pending.items
      : undefined;
  const watched = review ?? items;
  useEffect(() => {
    if (!view || !watched.length || busy || offline || retry.current) {
      if (!watched.length) setStockIssue(null);
      return;
    }
    let active = true;
    let checking = false;
    async function check(current: () => boolean, resumed: boolean) {
      if (checking || gate.current) return;
      checking = true;
      if (resumed) setStockIssue("unverified");
      try {
        const rows = await s.basket(watched.map((p) => p.tag));
        if (active && current() && !gate.current)
          setStockIssue(samePieces(watched, rows) ? null : "changed");
      } catch (e) {
        if (active && current() && !gate.current)
          setStockIssue(
            e instanceof Rejected && e.status === 409
              ? "changed"
              : "unverified",
          );
      } finally {
        checking = false;
      }
    }
    if (review || stockIssue)
      void check(() => navigator.onLine && !document.hidden, true);
    const stop = watchStock(check, () => setStockIssue("unverified"));
    return () => {
      active = false;
      stop();
    };
  }, [s, view, watched, busy, offline]);
  const stockMessage =
    stockIssue === "changed"
      ? review
        ? "Stock changed. Cancel this review and scan again."
        : "Stock changed. Remove unavailable pieces or clear the basket and rescan."
      : stockIssue
        ? "Checking availability before checkout…"
        : "";

  function recorded(receipt: NonNullable<View["pending"]>) {
    return (
      titles[receipt.kind] +
      " recorded. Transaction ID " +
      receipt.operation +
      "."
    );
  }

  async function load(params: Partial<CounterQuery> = {}) {
    const q: CounterQuery = { tag: "", page: 0, held: false, ...params };
    const data = await s.counterView(q);
    if (!alive.current) return;
    // A different terminal may already have closed this receipt. The latest
    // pending review must never become the receipt for the previous request.
    const receipt = confirmed.current;
    if (receipt) {
      if (data.pending?.id === receipt.id) {
        if (
          data.pending.operation !== receipt.operation ||
          data.pending.stock_no !== receipt.stock_no ||
          data.pending.kind !== receipt.kind ||
          data.pending.state !== "committed"
        )
          throw Error();
      } else {
        setNotice(recorded(receipt));
      }
      confirmed.current = null;
    }
    setView(data);
    setQuery(q);
    setFilter(q.tag ?? "");
    if (
      (data.pending?.kind === "sale" && data.pending.state === "prepared") ||
      (items.length && !data.pending)
    )
      setStockIssue("unverified");
    if (data.pending || q.sale) {
      setItems([]);
      setScan("");
    }
  }
  async function run(fn: () => Promise<void>) {
    if (gate.current || !navigator.onLine) return;
    gate.current = true;
    setBusy(true);
    setNotice("");
    try {
      await fn();
    } catch (e) {
      if (!alive.current) return;
      const code = e instanceof Rejected ? e.status : 0;
      if (confirmed.current) {
        // The write is known to have succeeded. A failed follow-up read
        // must only offer another read, never another write.
        setNotice(
          recorded(confirmed.current) + " Refresh to check current stock.",
        );
        setView(undefined);
      } else if ([404, 409, 422].includes(code)) {
        retry.current = null;
        setNotice(
          code === 422
            ? "Check the tags and inspection details."
            : "Item unavailable or changed. Verify this branch and all tags before continuing.",
        );
        setItems([]);
        try {
          await load();
        } catch {
          setView(undefined);
        }
      } else {
        setNotice(
          retry.current
            ? "Result unconfirmed. Recover the same request before continuing."
            : "Connection unavailable. Refresh to check the ledger.",
        );
        setView(undefined);
      }
    } finally {
      gate.current = false;
      if (alive.current) setBusy(false);
    }
  }
  function save(body: CounterAction, key: string = crypto.randomUUID()) {
    void run(async () => {
      retry.current = { body, key };
      const result = await s.counterAction(body, key);
      if (!alive.current) return;
      if (
        body.action === "prepare"
          ? result.kind !== body.kind || result.state !== "prepared"
          : result.id !== body.job ||
            result.state !==
              (
                {
                  confirm: "committed",
                  cancel: "cancelled",
                  close: "closed",
                } as const
              )[body.action]
      )
        throw Error();
      if (body.action === "confirm") confirmed.current = result;
      retry.current = null;
      setItems([]);
      setScan("");
      await load();
      if (result.state === "closed")
        setNotice("Receipt closed. The stock record stays in history.");
      if (result.state === "cancelled")
        setNotice("Review cancelled. Stock unchanged.");
    });
  }
  function add() {
    const t = scan.trim();
    if (!t || items.length >= 100 || stockIssue) return;
    if (items.some((i) => i.tag === t)) {
      setNotice("This tag is already in the basket.");
      return;
    }
    void run(async () => {
      const rows = await s.basket([...items.map((i) => i.tag), t]);
      setItems(rows);
      setScan("");
      requestAnimationFrame(() => input.current?.focus());
    });
  }
  useEffect(() => {
    alive.current = true;
    void run(() => load());
    const disconnected = () => {
      setOffline(true);
      setView(undefined);
    };
    const refresh = () => {
      if (document.hidden || !navigator.onLine) return;
      setOffline(false);
      if (!gate.current && !retry.current) void run(() => load());
    };
    window.addEventListener("offline", disconnected);
    window.addEventListener("online", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      alive.current = false;
      window.removeEventListener("offline", disconnected);
      window.removeEventListener("online", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, []);
  return (
    <fieldset className="counter" disabled={busy || offline}>
      <div
        className="counter-note"
        role="status"
        data-alert={offline || !!notice || !!stockMessage}
      >
        {offline
          ? "Offline. Stock changes are paused."
          : busy
            ? "Checking branch stock…"
            : (view && stockMessage) ||
              notice ||
              "Inventory only. Payments and refunds are handled separately."}
      </div>
      {retry.current && !busy ? (
        <button
          className="apply"
          onClick={() => {
            const r = retry.current;
            if (r) save(r.body, r.key);
          }}
        >
          Recover transaction
        </button>
      ) : !view ? (
        <button onClick={() => void run(() => load())}>
          Refresh transactions
        </button>
      ) : pending ? (
        <div className="review-ticket" data-state={pending.state}>
          <span className="status-icon">
            <DeskIcon name={pending.state === "prepared" ? "Bag" : "Done"} />
          </span>
          <small>
            {pending.state === "prepared"
              ? review
                ? stockIssue === "changed"
                  ? "SALE BLOCKED"
                  : "SALE REVIEW"
                : "REVIEW · NO STOCK CHANGE YET"
              : "RECORDED · STOCK REVISION " + pending.stock_no}
          </small>
          <h2>
            {titles[pending.kind]} · {pending.items.length}{" "}
            {pending.items.length === 1 ? "piece" : "pieces"}
          </h2>
          {pending.sale && (
            <p>
              Original sale · <bdi>{pending.sale}</bdi>
            </p>
          )}
          {pending.operation && (
            <p>
              Transaction ID · <bdi>{pending.operation}</bdi>
            </p>
          )}
          <Pieces items={pending.items} showPrior={!review} />
          {pending.reason && <p>Condition · {pending.reason}</p>}
          {pending.state === "prepared" ? (
            <>
              {!(review && stockIssue) && (
                <p>
                  {pending.kind === "sale"
                    ? "Confirm only after checking every piece in the basket."
                    : pending.kind === "hold"
                      ? "These pieces will stay unavailable until the owner decides."
                      : pending.kind === "write_off"
                        ? "These held pieces will remain permanently unavailable. This action is final."
                        : "The inspected pieces will become available again."}
                </p>
              )}
              <div className="fields">
                <button
                  className={pending.kind === "write_off" ? "danger" : "apply"}
                  disabled={
                    (!!review && !!stockIssue) ||
                    (!owner && ["release", "write_off"].includes(pending.kind))
                  }
                  onClick={() => save({ action: "confirm", job: pending.id })}
                >
                  Confirm {titles[pending.kind].toLowerCase()}
                </button>
                <button
                  onClick={() => save({ action: "cancel", job: pending.id })}
                >
                  Cancel review
                </button>
              </div>
            </>
          ) : (
            <button
              className="apply"
              onClick={() => save({ action: "close", job: pending.id })}
            >
              Close transaction
            </button>
          )}
        </div>
      ) : query.sale ? (
        <div className="counter-detail">
          <button onClick={() => void run(() => load())}>Back to sales</button>
          <h2>
            Sale · <bdi>{query.sale}</bdi>
          </h2>
          <Inspection
            key={query.sale}
            sale={query.sale}
            items={view.items}
            owner={owner}
            submit={save}
          />
          <h2>Transaction history</h2>
          {view.events.map((e) => (
            <article key={e.id} className="desk-row">
              <div>
                <b>
                  {titles[e.kind]} · {e.tags.join(", ")}
                </b>
                <small>
                  {stamp(e.at)} · {e.id}
                </small>
              </div>
              {e.reason && <span>{e.reason}</span>}
            </article>
          ))}
        </div>
      ) : (
        <div className="counter-grid">
          <section className="basket-panel">
            <div className="desk-head">
              <h2>
                <DeskIcon name="Scan" />
                Checkout
              </h2>
              <small>{items.length} / 100 pieces</small>
            </div>
            <form
              className="fields"
              onSubmit={(e) => {
                e.preventDefault();
                add();
              }}
            >
              <label>
                Scan or type a piece tag
                <input
                  ref={input}
                  placeholder="Enter tag and press Enter"
                  autoComplete="off"
                  value={scan}
                  maxLength={128}
                  onChange={(e) => setScan(e.target.value)}
                />
              </label>
              <button
                className="apply"
                disabled={!!stockIssue || !scan.trim() || items.length >= 100}
              >
                Add piece
              </button>
            </form>
            {!items.length && (
              <div className="empty-basket">
                <DeskIcon name="Bag" />
                <b>Basket is empty</b>
                <span>Scan the first tag to check availability.</span>
              </div>
            )}
            {items.length > 0 && (
              <>
                <Pieces
                  items={items}
                  remove={(tag) => setItems(items.filter((i) => i.tag !== tag))}
                />
                <div className="fields">
                  <button
                    className="apply"
                    disabled={!!scan.trim() || !!stockIssue}
                    onClick={() =>
                      save({
                        action: "prepare",
                        kind: "sale",
                        inspected: false,
                        tags: items.map((i) => i.tag),
                      })
                    }
                  >
                    Review sale
                  </button>
                  <button
                    onClick={() => {
                      setItems([]);
                      setScan("");
                    }}
                  >
                    Clear basket
                  </button>
                </div>
              </>
            )}
          </section>
          <section className="history-panel">
            <div className="desk-head">
              <h2>
                <DeskIcon name="History" />
                {query.held ? "On hold" : "Sales history"}
              </h2>
              <button
                disabled={!!items.length}
                onClick={() => void run(() => load({ held: !query.held }))}
              >
                {query.held ? "All sales" : "Inspection queue"}
              </button>
            </div>
            <form
              className="fields"
              onSubmit={(e) => {
                e.preventDefault();
                const t = filter.trim();
                void run(() =>
                  load(
                    !forceTag &&
                      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(
                        t,
                      )
                      ? { sale: t }
                      : { tag: t, held: query.held },
                  ),
                );
              }}
            >
              <label>
                Sale ID or exact piece tag
                <input
                  value={filter}
                  placeholder="Search this branch"
                  maxLength={128}
                  onChange={(e) => setFilter(e.target.value)}
                />
              </label>
              <button disabled={!!items.length}>Find sale</button>
              <label className="tag-only">
                <input
                  type="checkbox"
                  checked={forceTag}
                  onChange={(e) => setForceTag(e.target.checked)}
                />
                Search as tag only
              </label>
            </form>
            {items.length > 0 && (
              <small>
                Complete or clear this basket before opening another sale.
              </small>
            )}
            {view.recent.length === 0 && (
              <p className="no-matches">No matching sales in this branch.</p>
            )}
            {view.recent.map((row) => (
              <div className="desk-row" key={row.id}>
                <div>
                  <b>
                    {stamp(row.created)} · {row.pieces}{" "}
                    {row.pieces === 1 ? "piece" : "pieces"}
                  </b>
                  {row.held > 0 && <strong> · {row.held} on hold</strong>}
                  <small className="sale-number">
                    <bdi>{row.id}</bdi>
                  </small>
                </div>
                <button
                  disabled={!!items.length}
                  onClick={() => void run(() => load({ sale: row.id }))}
                >
                  Open sale
                </button>
              </div>
            ))}
            {query.page || view.more ? (
              <div className="fields">
                <button
                  disabled={!query.page || !!items.length}
                  onClick={() =>
                    void run(() =>
                      load({ ...query, page: (query.page ?? 0) - 1 }),
                    )
                  }
                >
                  Previous
                </button>
                <button
                  disabled={!view.more || !!items.length}
                  onClick={() =>
                    void run(() =>
                      load({ ...query, page: (query.page ?? 0) + 1 }),
                    )
                  }
                >
                  Next
                </button>
              </div>
            ) : null}
          </section>
        </div>
      )}
    </fieldset>
  );
}
