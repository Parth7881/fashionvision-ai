import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { Session } from "./session.ts";
import { Rejected } from "./http.ts";
import type { ResponseFor, InputFor } from "./receivingContract.ts";
import "./receiving.css";

type Action = InputFor<"action">;
type List = ResponseFor<"search">;
type Detail = ResponseFor<"detail">;
type Label = ResponseFor<"label">;
function Pager({
  page,
  more,
  go,
}: {
  page: number;
  more: boolean;
  go: (n: number) => void;
}) {
  return page > 0 || more ? (
    <div className="fields">
      <button disabled={!page} onClick={() => go(page - 1)}>
        Previous
      </button>
      Page {page + 1}
      <button disabled={!more} onClick={() => go(page + 1)}>
        Next
      </button>
    </div>
  ) : null;
}
function Ticket({ label: l }: { label: Label }) {
  return (
    <div className="piece-label">
      <img alt="Piece code" src={"data:image/png;base64," + l.png} />
      <div>
        <strong>{l.item.code || l.item.sku}</strong>
        <div>
          {l.item.colour} · {l.item.size} {l.item.market}
        </div>
        <bdi>{l.tag}</bdi>
      </div>
    </div>
  );
}
export function Receiving({
  session: s,
  owner,
  review,
}: {
  session: Session;
  owner: boolean;
  review: (id?: string) => void;
}) {
  const [list, setList] = useState<List>(),
    [detail, setDetail] = useState<Detail>(),
    [audit, setAudit] = useState<ResponseFor<"differences">>(),
    [label, setLabel] = useState<Label>();
  const [page, setPage] = useState(0),
    [query, setQuery] = useState(""),
    [filter, setFilter] = useState(""),
    [tag, setTag] = useState(""),
    [count, setCount] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false);
  const gate = useRef(false),
    alive = useRef(false),
    last = useRef({ query: "", filter: "" }),
    retry = useRef<{ key: string; body: Action } | undefined>(undefined);
  const pending = detail ? detail.pending : list?.pending;
  const item = detail?.item;
  const target = item && { variant: item.variant, revision: item.revision };
  async function run(fn: () => Promise<void>) {
    if (gate.current) return;
    gate.current = true;
    setBusy(true);
    setMessage("");
    setLabel(undefined);
    try {
      await fn();
    } catch (e) {
      if (!alive.current) return;
      const status = e instanceof Rejected ? e.status : 0;
      if ([409, 422, 404].includes(status)) retry.current = undefined;
      setList(undefined);
      setDetail(undefined);
      setAudit(undefined);
      setMessage(
        status === 409
          ? "Stock, tag or edition conflict. Refresh and check the pending piece before continuing."
          : status === 422
            ? "Check the tag and quantity, then refresh."
            : retry.current
              ? "Request unconfirmed. Recover the same request before starting another."
              : "Unavailable. Refresh the branch or try the same label again.",
      );
    } finally {
      gate.current = false;
      if (alive.current) setBusy(false);
    }
  }
  async function search(n = 0, q = query) {
    const result = await s.receiving("search", { query: q, page: n });
    last.current.query = q;
    setList(result);
    setDetail(undefined);
    setAudit(undefined);
    setPage(n);
    setFilter("");
    setTag("");
    setCount("");
  }
  async function open(variant: string, n = 0, q = "") {
    const result = await s.receiving("detail", { variant, page: n, tag: q });
    if (result.item.variant !== variant) throw Error();
    last.current.filter = q;
    setFilter(q);
    setList(undefined);
    setAudit(undefined);
    setDetail(result);
    setPage(n);
    setTag("");
    setCount("");
  }
  function differences(n = 0) {
    void run(async () => {
      const result = await s.receiving("differences", { page: n });
      setList(undefined);
      setDetail(undefined);
      setPage(n);
      setAudit(result);
    });
  }
  function save(body: Action, key = crypto.randomUUID() as string) {
    void run(async () => {
      retry.current = { body, key };
      const result = await s.receiving("action", body, key);
      if (!alive.current || result.action !== body.action) throw Error();
      retry.current = undefined;
      if (body.action === "correct") {
        review(result.id);
        return;
      }
      if (item) await open(item.variant);
      else await search();
      if (body.action === "count")
        setMessage(
          result.difference === 0
            ? "Count matches the ledger."
            : "Difference recorded for owner review. Stock unchanged.",
        );
      if (body.action === "receive")
        setMessage("One piece received. Check the tag before attaching it.");
      if (body.action === "close")
        setMessage("Receipt closed. The same tag is available for reprint.");
    });
  }
  function print(tag: string) {
    if (!target) return;
    void run(async () => {
      const result = await s.receiving("label", { ...target, tag });
      if (
        !alive.current ||
        result.tag !== tag ||
        result.item.variant !== target.variant ||
        result.item.revision !== target.revision
      )
        throw Error();
      flushSync(() => setLabel(result));
      const img = document.querySelector<HTMLImageElement>(".piece-label img");
      if (!img) throw Error();
      await img.decode();
      if (
        !alive.current ||
        !img.isConnected ||
        document.hidden ||
        !navigator.onLine
      )
        return;
      document.body.classList.add("printing-piece");
      try {
        window.print();
      } finally {
        document.body.classList.remove("printing-piece");
      }
      setMessage(
        "Check the printed label. If cancelled or misprinted, reprint this tag.",
      );
    });
  }
  useEffect(() => {
    alive.current = true;
    void run(() => search());
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    const refresh = () => {
      if (!document.hidden && !retry.current && !gate.current)
        void run(() => search(0, last.current.query));
    };
    const regained = () => {
      if (!document.hidden && !gate.current && !retry.current) {
        if (item) void run(() => open(item.variant));
        else if (audit) differences(page);
        else refresh();
      }
    };
    window.addEventListener("online", refresh);
    document.addEventListener("visibilitychange", regained);
    return () => {
      window.removeEventListener("online", refresh);
      document.removeEventListener("visibilitychange", regained);
    };
  }, [item, audit, page]);
  return (
    <fieldset className="receiving" disabled={busy}>
      <div role="status">{busy ? "Checking stock…" : message}</div>
      {retry.current && !busy ? (
        <button
          onClick={() => {
            const r = retry.current;
            if (r) save(r.body, r.key);
          }}
        >
          Recover request
        </button>
      ) : (
        <>
          <div className="fields">
            {list ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void run(() => search());
                }}
              >
                <label>
                  SKU, style, colour or tag
                  <input
                    maxLength={128}
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                </label>
                <button className="apply">Search stock</button>
              </form>
            ) : (
              <button onClick={() => void run(() => search())}>
                All variants
              </button>
            )}
            <button
              onClick={() =>
                audit
                  ? differences(page)
                  : void run(() => (item ? open(item.variant) : search()))
              }
            >
              Refresh stock
            </button>
            {owner && !audit && (
              <button onClick={() => differences()}>Count differences</button>
            )}
          </div>
          {pending && (
            <div className="intake-banner">
              <strong>
                {pending.state === "prepared"
                  ? "Awaiting confirmation"
                  : "Received"}{" "}
                · {pending.code || pending.variant} · {pending.colour} ·{" "}
                {pending.size}
              </strong>
              <p>
                Piece tag <bdi>{pending.tag}</bdi>
                {pending.stock_no && " · Stock revision " + pending.stock_no}
              </p>
              <div className="fields">
                {pending.variant !== item?.variant ? (
                  <button onClick={() => void run(() => open(pending.variant))}>
                    Open pending piece
                  </button>
                ) : pending.state === "prepared" ? (
                  <>
                    <button
                      className="apply"
                      disabled={pending.revision !== item.revision}
                      onClick={() =>
                        save({ action: "receive", intent: pending.id })
                      }
                    >
                      Confirm receipt
                    </button>
                    {pending.revision !== item.revision && (
                      <span>
                        Edition changed. Cancel this preparation and review the
                        new edition.
                      </span>
                    )}
                  </>
                ) : (
                  <button className="apply" onClick={() => print(pending.tag)}>
                    Print label
                  </button>
                )}
                {pending.state === "prepared" ? (
                  <button
                    onClick={() =>
                      save({ action: "cancel", intent: pending.id })
                    }
                  >
                    Cancel preparation
                  </button>
                ) : (
                  <button
                    onClick={() =>
                      save({ action: "close", intent: pending.id })
                    }
                  >
                    Finish receipt
                  </button>
                )}
              </div>
            </div>
          )}
          {label && <Ticket label={label} />}
          {list && (
            <>
              <h2>Published variants</h2>
              {list.items.length ? (
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Item and SKU</th>
                        <th>Brand and style</th>
                        <th>Colour</th>
                        <th>Size</th>
                        <th>Available</th>
                        <th>Stock</th>
                      </tr>
                    </thead>
                    <tbody>
                      {list.items.map((i) => (
                        <tr key={i.variant}>
                          <td>
                            <b>{i.code || "—"}</b>
                            <small>{i.sku}</small>
                          </td>
                          <td>
                            {i.brand} · {i.style}
                          </td>
                          <td>{i.colour}</td>
                          <td>
                            {i.size} {i.market}
                          </td>
                          <td>{i.quantity}</td>
                          <td>
                            <button
                              aria-label={"Open " + (i.code || i.sku)}
                              onClick={() => void run(() => open(i.variant))}
                            >
                              Open
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>No matching published items.</p>
              )}
              <Pager
                page={page}
                more={list.more}
                go={(n) => void run(() => search(n, last.current.query))}
              />
            </>
          )}
          {detail && item && target && (
            <>
              <h2>
                {item.code || item.sku} · {item.brand} {item.style} ·{" "}
                {item.colour} · {item.size} {item.market}
              </h2>
              <p>
                <b>{item.quantity} available</b> · Stock revision{" "}
                {item.snapshot} · SKU {item.sku} · {item.system}
              </p>
              {!pending && (
                <div className="fields">
                  <label>
                    Piece tag
                    <input
                      value={tag}
                      maxLength={40}
                      onChange={(e) => setTag(e.target.value)}
                    />
                  </label>
                  <button
                    onClick={() =>
                      setTag(
                        "FV" +
                          crypto
                            .randomUUID()
                            .replaceAll("-", "")
                            .slice(0, 22)
                            .toUpperCase(),
                      )
                    }
                  >
                    Generate tag
                  </button>
                  <button
                    className="apply"
                    disabled={!/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}$/.test(tag)}
                    onClick={() => save({ ...target, action: "prepare", tag })}
                  >
                    Prepare one piece
                  </button>
                </div>
              )}
              <details className="intake-history">
                <summary>
                  Size chart and publication history · r{item.revision}
                </summary>
                {detail.history.map((h) => (
                  <article key={h.revision}>
                    <b>
                      r{h.revision} · {h.code} ·{" "}
                      {new Date(h.published).toLocaleString()}
                    </b>{" "}
                    ·{" "}
                    {h.retired
                      ? "Retired"
                      : h.reviewed
                        ? "Body range reviewed"
                        : "Fit unknown"}
                    {h.chart.map((v, i) => (
                      <p key={i}>
                        {v.dimension} · {v.landmark} · {v.basis} ·{" "}
                        {v.source_value} {v.source_unit}{" "}
                        {v.minimum &&
                          v.maximum &&
                          "(" + v.minimum + "–" + v.maximum + " cm)"}
                        <small>Source · {v.source_ref}</small>
                      </p>
                    ))}
                  </article>
                ))}
                {item.sourced ? (
                  <button
                    onClick={() => save({ ...target, action: "correct" })}
                  >
                    Start correction
                  </button>
                ) : (
                  <button onClick={() => review()}>
                    Find supplier evidence
                  </button>
                )}
              </details>
              <h2>Available tags</h2>
              <form
                className="fields"
                onSubmit={(e) => {
                  e.preventDefault();
                  void run(() => open(item.variant, 0, filter));
                }}
              >
                <label>
                  Find tag
                  <input
                    value={filter}
                    maxLength={128}
                    onChange={(e) => setFilter(e.target.value)}
                  />
                </label>
                <button>Filter tags</button>
              </form>
              {detail.tags.map((t) => (
                <div className="desk-row" key={t}>
                  <bdi>{t}</bdi>
                  <button aria-label={"Reprint " + t} onClick={() => print(t)}>
                    Reprint
                  </button>
                </div>
              ))}
              {!detail.tags.length && <p>No available tags on this page.</p>}
              <Pager
                page={page}
                more={detail.more}
                go={(n) =>
                  void run(() => open(item.variant, n, last.current.filter))
                }
              />
              <h2>Physical count</h2>
              <div className="fields">
                <label>
                  Pieces counted
                  <input
                    type="number"
                    min="0"
                    max="2147483647"
                    value={count}
                    onChange={(e) => setCount(e.target.value)}
                  />
                </label>
                <button
                  disabled={!/^\d+$/.test(count) || Number(count) > 2147483647}
                  onClick={() =>
                    save({
                      ...target,
                      action: "count",
                      observed: Number(count),
                      snapshot: item.snapshot,
                    })
                  }
                >
                  Record count
                </button>
              </div>
              <small>
                Differences go to the owner. This never adjusts inventory.
              </small>
            </>
          )}
          {audit && (
            <>
              <h2>Count differences</h2>
              {audit.rows.length === 0 && <p>No discrepancies on this page.</p>}
              {audit.rows.map((r, i) => (
                <article className="desk-row" key={i}>
                  <div>
                    <b>
                      {r.code || r.variant} · {r.observed} counted ·{" "}
                      {r.expected} expected
                    </b>
                    <small>
                      Revision {r.snapshot} ·{" "}
                      {new Date(r.happened).toLocaleString()} · Staff {r.actor}
                    </small>
                  </div>
                  <button onClick={() => void run(() => open(r.variant))}>
                    Inspect item
                  </button>
                </article>
              ))}
              <Pager page={page} more={audit.more} go={differences} />
            </>
          )}
        </>
      )}
    </fieldset>
  );
}
