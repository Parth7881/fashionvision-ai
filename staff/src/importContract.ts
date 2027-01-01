import { z } from "zod";
import type { paths } from "./desk-api";
export const columns =
  "supplier_key display_code brand style_id collection category garment_type colour size_label size_system size_market basis dimension landmark source_unit source_value".split(
    " ",
  );
const id = z.uuid(),
  count = z.number().int().nonnegative();
const batch = z.strictObject({
  id,
  correction: z.boolean(),
  name: z.string(),
  parent: id.nullable(),
  state: z.enum([
    "queued",
    "processing",
    "failed",
    "review",
    "cancelled",
    "published",
  ]),
  created: z.iso.datetime({ offset: true }),
  attempt: count,
  issue: z.string().nullable(),
  parser: z.string().nullable(),
  retry: z.boolean(),
  total: count,
  remaining: count,
});
const fields = z
  .record(z.string(), z.string().max(128))
  .refine(
    (row) =>
      Object.keys(row).length === columns.length &&
      columns.every((k) => Object.hasOwn(row, k)),
  );
export const queue = z.strictObject({
  batches: z.array(batch).max(25),
  more: z.boolean(),
  publisher: z.boolean(),
});
export const receipt = z.strictObject({ batch: id, variant: id.nullable() });
export const review = z.strictObject({
  batch,
  publisher: z.boolean(),
  fingerprint: z.string().regex(/^[0-9a-f]{64}$/),
  rows: z
    .array(
      z.strictObject({
        line: count,
        version: count,
        original: fields,
        fields,
        location: z.string(),
        preview: z
          .string()
          .regex(/^[a-zA-Z0-9+/]+=*$/)
          .nullable(),
        excerpt: z.string(),
        issues: z.array(z.string()),
        bounds: z.array(z.string()).length(2).nullable(),
        approved: z.boolean(),
        variant: id.nullable(),
      }),
    )
    .max(200),
});
export type Review = z.infer<typeof review>;
export type Queue = z.infer<typeof queue>;
export type Action =
  paths["/v2/imports/action"]["post"]["requestBody"]["content"]["application/json"];
export type ImportRequest =
  | { kind: "queue"; page: number }
  | { kind: "review"; batch: string }
  | { kind: "action"; body: Action; key: string }
  | {
      kind: "upload";
      body: paths["/v2/imports/upload"]["post"]["requestBody"]["content"]["application/json"];
      key: string;
    };
