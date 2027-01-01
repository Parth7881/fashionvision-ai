import { z } from "zod";
import type { paths } from "./desk-api";
const id = z.uuid(),
  time = z.iso.datetime({ offset: true }),
  num = z.number().int().nonnegative(),
  text = z.string().nullable(),
  revision = z.string().regex(/^[0-9]{1,19}$/),
  kind = z.enum(["sale", "return", "hold", "release", "write_off"]);
const tags = z.array(z.string().min(1).max(128)).min(1).max(100);
const line = z.strictObject({
  tag: z.string(),
  sku: z.string(),
  code: text,
  size: text,
  colour: text,
  revision: num.nullable(),
  movement: revision,
  status: z.enum([
    "available",
    "eligible",
    "returned",
    "hold",
    "release",
    "write_off",
  ]),
  reason: text,
  resolution: text,
});
export const basket = z
  .array(line)
  .min(1)
  .max(100)
  .refine((items) => new Set(items.map((i) => i.tag)).size === items.length);
export const draft = z
  .strictObject({
    id,
    state: z.enum(["prepared", "committed", "closed", "cancelled"]),
    kind,
    sale: id.nullable(),
    created: time,
    items: basket,
    reason: text,
    operation: id.nullable(),
    stock_no: revision.nullable(),
  })
  .refine(
    (v) =>
      (v.kind === "sale") === (v.sale === null) &&
      (v.state === "committed" || v.state === "closed") ===
        (v.operation !== null) &&
      (v.operation === null) === (v.stock_no === null),
  );
export const counterView = z.strictObject({
  pending: draft.nullable(),
  recent: z
    .array(z.strictObject({ id, created: time, pieces: num, held: num }))
    .max(25),
  more: z.boolean(),
  items: z.array(line).max(100),
  events: z.array(z.strictObject({ id, at: time, kind, tags, reason: text })),
});
export type CounterAction =
  paths["/v2/counter/action"]["post"]["requestBody"]["content"]["application/json"];
export type CounterQuery =
  paths["/v2/counter/view"]["post"]["requestBody"]["content"]["application/json"];
export type View = z.infer<typeof counterView>;
export type Piece = z.infer<typeof line>;
export type Kind = z.infer<typeof kind>;
