import { useEffect, useRef, useState } from "react";
import {
  columns,
  type Action,
  type Queue,
  type Review,
} from "./importContract.ts";
import type { Session } from "./session.ts";
import { Rejected } from "./http.ts";
import "./catalogue.css";

type Row = Review["rows"][number];
function Evidence({
  row: r,
  replacing,
  publisher,
  submit,
}: {
  row: Row;
  replacing: boolean;
  publisher: boolean;
  submit: (a: Partial<Action> & { action: Action["action"] }) => void;
}) {
  const [values, setValues] = useState(r.fields),
    [reason, setReason] = useState(""),
    [copy, setCopy] = useState(""),
    [asking, setAsking] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const dirty = columns.some((k) => r.fields[k] !== values[k]);
  const editable = !r.variant;
  const chart = !!r.fields.source_value;
  const fix = () => submit({ action: "correct", fields: values, reason });
  return (
    <div>
      <div className="source-card">
        <strong>{r.location}</strong>
        {r.preview && (
          <details open>
            <summary>Source page</summary>
            <img
              src={"data:image/jpeg;base64," + r.preview}
              alt="Original supplier page rendered for review"
            />
          </details>
        )}
        {r.excerpt && (
          <details>
            <summary>Extracted text · verify against source</summary>
            <pre>{r.excerpt}</pre>
          </details>
        )}
        <p>
          {r.variant
            ? replacing
              ? "Published · Existing pieces retained"
              : "Published · Stock requires a receipt"
            : r.approved
              ? "Approved · not published"
              : "Draft · verify the source before approval"}
        </p>
        {r.variant && <small>Variant ID · {r.variant}</small>}
      </div>
      {r.issues.length > 0 && (
        <p role="alert">Resolve before approval · {r.issues.join(", ")}</p>
      )}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Field</th>
              <th>Source</th>
              <th>Reviewed value</th>
            </tr>
          </thead>
          <tbody>
            {columns.map((k) => (
              <tr key={k}>
                <th scope="row">{k.replaceAll("_", " ")}</th>
                <td>
                  <bdi>{r.original[k] || "—"}</bdi>
                </td>
                <td>
                  {editable ? (
                    <input
                      aria-label={k.replaceAll("_", " ")}
                      readOnly={
                        replacing &&
                        ![
                          "display_code",
                          "dimension",
                          "landmark",
                          "basis",
                          "source_value",
                          "source_unit",
                        ].includes(k)
                      }
                      maxLength={128}
                      value={values[k] ?? ""}
                      onChange={(e) =>
                        setValues({ ...values, [k]: e.target.value })
                      }
                    />
                  ) : (
                    <bdi>{values[k] || "—"}</bdi>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {dirty ? (
        <div className="decision">
          <label>
            Correction reason
            <input
              value={reason}
              maxLength={300}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          <button className="apply" disabled={!reason.trim()} onClick={fix}>
            Save correction
          </button>
          <button onClick={() => setValues(r.fields)}>Discard edits</button>
          <p>Saving removes any previous approval.</p>
        </div>
      ) : (
        <>
          <p>
            {r.bounds
              ? r.bounds.join(" – ") + " cm · " + r.fields.basis
              : "No verified measurement range"}
            {r.fields.basis !== "body" && " · Body fit unconfirmed"}
          </p>
          {editable && !r.approved && !r.issues.length && (
            <div className="decision">
              <label>
                Retype {chart ? "source range" : "supplier key"} to verify
                <input
                  autoComplete="off"
                  value={copy}
                  onChange={(e) => setCopy(e.target.value)}
                />
              </label>
              <button
                className="apply"
                disabled={!copy}
                onClick={() => submit({ action: "approve", confirm: copy })}
              >
                Approve revision {r.version}
              </button>
            </div>
          )}
          {editable &&
            r.approved &&
            !r.issues.length &&
            (publisher ? (
              <button
                className="apply"
                onClick={() => {
                  setAsking(true);
                  dialog.current?.showModal();
                }}
              >
                Review publication
              </button>
            ) : (
              <p>Owner or editor with publication access required.</p>
            ))}
        </>
      )}
      <dialog
        ref={dialog}
        aria-labelledby="publish-title"
        onClose={() => setAsking(false)}
      >
        <h2 id="publish-title">Publish this edition?</h2>
        <p>
          {r.fields.display_code} · {r.fields.brand} · {r.fields.colour} ·{" "}
          {r.fields.size_label} · Revision {r.version}
        </p>
        <p>
          Publish the reviewed edition. Corrections replace the current edition
          and preserve its pieces. No stock is received.
        </p>
        <div className="fields">
          <button autoFocus onClick={() => dialog.current?.close()}>
            Cancel
          </button>
          <button
            className="apply"
            disabled={!asking || dirty}
            onClick={() => {
              dialog.current?.close();
              submit({ action: "publish" });
            }}
          >
            Publish edition
          </button>
        </div>
      </dialog>
    </div>
  );
}
function fileData(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = reader.onabort = () => reject(new Error());
    reader.readAsDataURL(file);
  });
}
export function Catalogue({
  session: s,
  initial,
}: {
  session: Session;
  initial?: string;
}) {
  const [queue, setQueue] = useState<Queue>(),
    [result, setResult] = useState<Review>(),
    [index, setIndex] = useState(0);
  const [page, setPage] = useState(0),
    [busy, setBusy] = useState(false),
    [msg, setMsg] = useState("");
  const [parent, setParent] = useState<string>();
  const running = useRef(false),
    alive = useRef(false),
    file = useRef<HTMLInputElement>(null);
  const b = result?.batch,
    r = result?.rows[index];
  async function load(
    options: {
      batch?: string;
      page?: number;
      file?: File;
      action?: Action;
    } = {},
  ) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setMsg("");
    let batch = options.batch;
    try {
      if (options.file) {
        if (!options.file.size || options.file.size > 4194304) {
          setMsg("Choose a file between 1 byte and 4 MB.");
          return;
        }
        const content = await fileData(options.file);
        if (!alive.current) return;
        const res = await s.catalogue({
          kind: "upload",
          key: crypto.randomUUID(),
          body: { name: options.file.name, content, parent: parent ?? null },
        });
        if (res.kind !== "upload") throw Error();
        batch = res.data.batch;
        setParent(undefined);
      }
      if (options.action) {
        const res = await s.catalogue({
          kind: "action",
          key: crypto.randomUUID(),
          body: options.action,
        });
        if (res.kind !== "action") throw Error();
        batch = res.data.batch;
      }
      if (batch) {
        const res = await s.catalogue({ kind: "review", batch });
        if (res.kind !== "review" || res.data.batch.id !== batch) throw Error();
        if (b?.id !== batch) setIndex(0);
        setResult(res.data);
      } else {
        const next = options.page ?? page;
        const res = await s.catalogue({ kind: "queue", page: next });
        if (res.kind !== "queue") throw Error();
        setPage(next);
        setQueue(res.data);
        setResult(undefined);
      }
    } catch (e) {
      const code = e instanceof Rejected ? e.status : 0;
      setMsg(
        code === 422
          ? "Check the file, fields or verification text."
          : code === 409
            ? "The revision changed or the item already exists. Reopen the batch before continuing."
            : "Request unconfirmed. Refresh the queue before retrying.",
      );
      if (code !== 422) {
        setResult(undefined);
        setQueue(undefined);
      }
    } finally {
      running.current = false;
      setBusy(false);
    }
  }
  useEffect(() => {
    alive.current = true;
    void load(initial ? { batch: initial } : {});
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    if (b && (b.state === "queued" || (b.state === "processing" && !b.retry))) {
      const tick = setTimeout(() => void load({ batch: b.id }), 2000);
      return () => clearTimeout(tick);
    }
  }, [b]);
  const action = (a: Partial<Action> & { action: Action["action"] }) =>
    b &&
    load({ action: { batch: b.id, line: r?.line, version: r?.version, ...a } });
  return (
    <div className="catalogue">
      <div role="status">{busy ? "Checking supplier records…" : msg}</div>
      <fieldset disabled={busy}>
        {!b ? (
          <>
            <div className="source-card">
              <h2>Import supplier file</h2>
              <p>CSV or XLSX · One item per PDF page or image · 4 MB maximum</p>
              <details>
                <summary>Column names and document labels</summary>
                <p>
                  Include every header. Leave the last five cells blank for
                  unknown sizing. Use cm or in. For a document use one label and
                  value per line separated by a colon.
                </p>
                <code>{columns.join(",")}</code>
              </details>
              {parent && (
                <p>
                  Correction to {parent}{" "}
                  <button onClick={() => setParent(undefined)}>Unlink</button>
                </p>
              )}
              <div className="fields">
                <input
                  aria-label="Supplier file"
                  ref={file}
                  type="file"
                  accept=".csv,.xlsx,.pdf,.png,.jpg,.jpeg"
                />
                <button
                  className="apply"
                  onClick={() => {
                    const f = file.current?.files?.[0];
                    if (f) void load({ file: f });
                    else setMsg("Choose a supplier file first.");
                  }}
                >
                  Import for review
                </button>
              </div>
            </div>
            <div className="desk-head">
              <h2>Import history</h2>
              <button onClick={() => void load()}>Refresh queue</button>
            </div>
            {queue && !queue.batches.length && <p>No imports on this page.</p>}
            {queue?.batches.map((x) => (
              <article className="desk-row" key={x.id}>
                <div>
                  <b>{x.name}</b>
                  <small>
                    {new Date(x.created).toLocaleString()} · {x.state} ·{" "}
                    {x.remaining} outstanding
                  </small>
                </div>
                <button onClick={() => void load({ batch: x.id })}>
                  Open batch
                </button>
              </article>
            ))}
            <div className="fields">
              {page > 0 && (
                <button onClick={() => void load({ page: page - 1 })}>
                  Newer
                </button>
              )}
              {queue?.more && (
                <button onClick={() => void load({ page: page + 1 })}>
                  Older
                </button>
              )}
            </div>
          </>
        ) : (
          <>
            <div className="fields">
              <button onClick={() => void load({ page: 0 })}>
                All imports
              </button>
              <button
                onClick={() => {
                  setParent(b.id);
                  void load({ page: 0 });
                }}
              >
                Upload corrected file
              </button>
              {b.retry && (
                <button onClick={() => action({ action: "retry" })}>
                  Resume processing
                </button>
              )}
              {b.state !== "cancelled" &&
                b.state !== "published" &&
                b.total === b.remaining && (
                  <button
                    className="danger"
                    onClick={() => {
                      if (
                        window.confirm("Cancel this entire unpublished batch?")
                      )
                        action({ action: "cancel" });
                    }}
                  >
                    Cancel batch
                  </button>
                )}
            </div>
            <h2>
              {b.name} · {b.state}
            </h2>
            <small>
              {b.total} {b.total === 1 ? "row" : "rows"} · {b.remaining}{" "}
              outstanding · {b.parser} · {b.id}
            </small>
            {b.parent && <small>Corrects {b.parent}</small>}
            {b.issue && (
              <p role="alert">
                Reader stopped · {b.issue.replaceAll("_", " ")}. Check the
                source or upload a corrected file.
              </p>
            )}
            {b.state === "queued" && (
              <p>Waiting for the reader. Resume if no reader was available.</p>
            )}
            {b.state !== "cancelled" && result && r && (
              <>
                <label>
                  Supplier row
                  <select
                    value={index}
                    onChange={(e) => setIndex(Number(e.target.value))}
                  >
                    {result.rows.map((entry, i) => (
                      <option key={i} value={i}>
                        {entry.line} · {entry.fields.display_code || "No code"}{" "}
                        ·{" "}
                        {entry.variant
                          ? "Published"
                          : entry.approved
                            ? "Approved"
                            : "Draft"}
                      </option>
                    ))}
                  </select>
                </label>
                {b.correction && (
                  <p>
                    Verify the original source. Only the display code and chart
                    can change. A different size or colour needs its own SKU.
                  </p>
                )}
                <Evidence
                  replacing={b.correction}
                  row={r}
                  key={b.id + "-" + r.line + "-" + r.version}
                  publisher={result.publisher}
                  submit={action}
                />
              </>
            )}
          </>
        )}
      </fieldset>
    </div>
  );
}
