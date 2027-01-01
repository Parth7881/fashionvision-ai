import { z } from "zod";
import type { paths } from "./desk-api";
const id = z.uuid(),
  str = z.string(),
  code = str.nullable(),
  rev = z.number().int().positive(),
  num = z.number().int().nonnegative(),
  stamp = z.iso.datetime({ offset: true }),
  stock = z.string().regex(/^[0-9]{1,19}$/);
const identity = { variant: id, revision: rev, code, size: str, colour: str };
const item = z.strictObject({
  ...identity,
  sku: str,
  brand: str,
  style: str,
  system: str,
  market: code,
  garment: str,
  quantity: num,
  snapshot: stock,
  sourced: z.boolean(),
});
const pending = z
  .strictObject({
    ...identity,
    id,
    tag: str,
    state: z.enum(["prepared", "received"]),
    piece: id.nullable(),
    stock_no: stock.nullable(),
  })
  .nullable();
const chart = z.strictObject({
  dimension: str,
  landmark: str,
  basis: str,
  source_unit: str,
  source_value: str,
  source_ref: str,
  minimum: code,
  maximum: code,
});
const edition = z.strictObject({
  revision: rev,
  code,
  published: stamp,
  retired: stamp.nullable(),
  reviewed: z.boolean(),
  chart: z.array(chart),
});
const more = z.boolean();
export const intake = {
  search: z.strictObject({ items: z.array(item).max(25), more, pending }),
  detail: z.strictObject({
    item,
    tags: z.array(str).max(50),
    more,
    pending,
    history: z.array(edition).min(1),
  }),
  action: z.strictObject({
    action: z.enum([
      "prepare",
      "receive",
      "cancel",
      "close",
      "correct",
      "count",
    ]),
    id,
    piece: id.nullable(),
    stock_no: stock.nullable(),
    difference: z.number().int().nullable(),
    expected: num.nullable(),
  }),
  label: z.strictObject({
    item,
    piece: id,
    tag: str,
    png: str.max(100000).regex(/^iVBORw0KGgo[A-Za-z0-9+/]+=*$/),
  }),
  differences: z.strictObject({
    rows: z
      .array(
        z.strictObject({
          variant: id,
          code,
          actor: id,
          happened: stamp,
          observed: num,
          expected: num,
          snapshot: stock,
        }),
      )
      .max(25),
    more,
  }),
};
export type Endpoint = keyof typeof intake;
export type ResponseFor<K extends Endpoint> = z.infer<(typeof intake)[K]>;
export type InputFor<K extends Endpoint> = K extends "differences"
  ? { page: number }
  : paths[`/v2/receiving/${Exclude<K, "differences">}`]["post"]["requestBody"]["content"]["application/json"];
export function decodeIntake<K extends Endpoint>(
  kind: K,
  data: unknown,
): ResponseFor<K> {
  return intake[kind].parse(data) as ResponseFor<K>;
}
