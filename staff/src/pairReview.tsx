import { useState } from "react";
import type { Session } from "./session.ts";
import { Rejected } from "./http.ts";
import type { Codes, Pair } from "./http.ts";

const labels = {
  approved: "Approved",
  neutral: "Neutral",
  excluded: "Excluded",
};

export function PairReview({ session }: { session: Session }) {
  const [codes, setCodes] = useState<Codes>({
    shirt_code: "",
    trousers_code: "",
  });
  const [busy, setBusy] = useState(false);
  const [rows, setRows] = useState<Pair[]>([]);
  const [message, setMessage] = useState("");
  async function submit(change?: { row: Pair; decision: Pair["decision"] }) {
    if (busy) return;
    setBusy(true);
    setMessage(change ? "Saving…" : "Checking both codes…");
    try {
      const found = await session.review(codes, change);
      setRows(found);
      setMessage(
        change
          ? "Saved for this branch."
          : found.length
            ? "Check both sizes and editions before saving."
            : "No matching pair in this branch. Check both codes.",
      );
    } catch (error) {
      setRows([]);
      setMessage(
        error instanceof Rejected && error.status === 409
          ? change
            ? "This pair changed. Find it again before saving."
            : "Too many matches. Use more specific catalogue codes."
          : "Could not confirm the result. Find the pair again before making changes.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="pair-review" aria-labelledby="pair-heading">
      <h2 id="pair-heading">Outfit pairing</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <div className="codes">
          {(["shirt_code", "trousers_code"] as const).map((k) => (
            <label key={k}>
              {k === "shirt_code" ? "Shirt code" : "Trouser code"}
              <input
                required
                maxLength={128}
                autoComplete="off"
                disabled={busy}
                value={codes[k]}
                onChange={(e) => {
                  setCodes({ ...codes, [k]: e.target.value });
                  setRows([]);
                  setMessage("");
                }}
              />
            </label>
          ))}
        </div>
        <button
          disabled={
            busy || !codes.shirt_code.trim() || !codes.trousers_code.trim()
          }
        >
          Find pair
        </button>
      </form>
      <small role="status">{message}</small>
      {rows.map((row, i) => (
        <Decision
          key={row.shirt.variant_id + row.trousers.variant_id + row.version}
          row={row}
          index={i}
          busy={busy}
          save={(decision) => void submit({ row, decision })}
        />
      ))}
    </section>
  );
}
function Decision({
  row,
  index,
  busy,
  save,
}: {
  row: Pair;
  index: number;
  busy: boolean;
  save: (d: Pair["decision"]) => void;
}) {
  const [value, setValue] = useState(row.decision);
  return (
    <article>
      <small>
        {row.collection} · {row.category}
      </small>
      {(["shirt", "trousers"] as const).map((k) => (
        <div key={k} className="pair-line">
          <b>{k === "shirt" ? "Shirt" : "Trousers"}</b>
          <span>
            {row[k].brand} · {row[k].colour} · {row[k].size}
            <small>
              Edition {row[k].revision} · {row[k].variant_id.slice(-8)}
            </small>
          </span>
        </div>
      ))}
      <strong>Current decision · {labels[row.decision]}</strong>
      <div className="codes">
        <select
          aria-label={"Decision for pair " + (index + 1)}
          disabled={busy}
          value={value}
          onChange={(e) => setValue(e.target.value as Pair["decision"])}
        >
          {Object.entries(labels).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
        <button
          disabled={busy || value === row.decision}
          onClick={() => save(value)}
        >
          Save decision
        </button>
      </div>
      {value !== row.decision && (
        <small>
          {value === "excluded"
            ? "Hides this combination from recommendations and affected saved lists."
            : value === "approved"
              ? "Prefers this pair when fit and item preferences allow."
              : "Removes this pair’s special treatment."}
        </small>
      )}
    </article>
  );
}
