import { z } from "zod";
import type { components } from "./api";
const id = z.uuid(),
  time = z.iso.datetime({ offset: true });
const item = z.strictObject({
  variant_id: id,
  revision: z.number().int(),
  brand: z.string(),
  garment_type: z.string(),
  colour: z.string(),
  size_label: z.string(),
  size_system: z.string(),
  display_code: z.string().nullable(),
  role: z.enum(["requested", "suggested", "set"]),
  fit_status: z.enum(["chart_match", "label_match", "fit_unconfirmed"]),
  recommended_size: z.string().nullable(),
  reason: z.string(),
  caption: z.string().nullable(),
  available: z.boolean(),
});
export const visit = z.strictObject({
  reservation_id: id,
  expires: time,
  stock_revision: z.string().regex(/^\d{1,19}$/),
  looks: z
    .array(
      z.strictObject({
        look_id: id,
        rank: z.number().int().min(1).max(10),
        preview_status: z.literal("unavailable"),
        items: z.array(item).min(1).max(10),
      }),
    )
    .min(1)
    .max(10),
});
type Visit = components["schemas"]["Visit"];
type Piece = z.infer<typeof item>;
function Garment({ piece: p }: { piece: Piece }) {
  const advice =
    p.available && p.fit_status !== "fit_unconfirmed" && p.recommended_size;
  const why = !p.available
    ? "This item is out of stock or no longer listed."
    : p.fit_status === "chart_match"
      ? "Based on the store’s size chart. Fit may vary."
      : p.fit_status === "label_match"
        ? "Matches the size label you chose."
        : p.reason === "chart_no_longer_verified"
          ? "Size chart changed. Check with the store."
          : "Fit unconfirmed. Check with the store.";
  return (
    <div className="piece">
      <div className="line">
        <span className="tag">
          {p.role === "suggested"
            ? "Suggested pairing"
            : p.role === "set"
              ? "Part of set"
              : "Your selection"}
        </span>
        <span className={p.available ? "available" : "sold"}>
          {p.available ? "In stock" : "Unavailable"}
        </span>
      </div>
      <h3>{p.brand}</h3>
      <div className="type">
        {p.colour} {p.garment_type.replaceAll("_", " ")}
      </div>
      <div className="details">
        {advice ? (
          <b>Suggested size · {advice}</b>
        ) : p.available ? (
          <b>Label · {p.size_label}</b>
        ) : null}
        {p.display_code && <span>Item {p.display_code}</span>}
      </div>
      <small>{why}</small>
    </div>
  );
}
export function Looks({ v }: { v: Pick<Visit, "looks"> }) {
  return (
    <>
      {v.looks.map((l) => (
        <section key={l.look_id}>
          <h2>Look {String(l.rank).padStart(2, "0")}</h2>
          {l.items.map((i) => (
            <Garment key={i.variant_id} piece={i} />
          ))}
        </section>
      ))}
    </>
  );
}
