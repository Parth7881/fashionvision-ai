import { z } from "zod";
import type { paths } from "./desk-api";

const id = z.uuid();
const time = z.iso.datetime({ offset: true });
const count = z.number().int().nonnegative();
const role = z.enum(["owner", "cashier", "catalogue_editor"]);
export const stockVersion = z.strictObject({
  store_id: id,
  revision: z.string().regex(/^(0|[1-9][0-9]{0,18})$/),
});
export type StockVersion = Checked<
  ResponseAt<"/v2/desk/stock-version">,
  z.infer<typeof stockVersion>
>;
const member = z.strictObject({
  id,
  staff_id: id.nullable(),
  self: z.boolean(),
  active: z.boolean(),
  role,
  publish: z.boolean(),
  version: id,
});
const device = z.strictObject({
  id,
  state: z.enum(["active", "expired", "revoked"]),
  expires: time,
  renew: time.nullable(),
  limit: time.nullable(),
  revoked: time.nullable(),
});
export const overview = z
  .strictObject({
    store_id: id,
    role,
    zone: z.string().min(1),
    version: id,
    revision: z.string().regex(/^\d+$/),
    observed_at: time,
    available: count,
    published: count,
    empty: count,
    unreceived: count,
    drafts: count.nullable(),
    sales: count.nullable(),
    sold: count.nullable(),
    returned: count.nullable(),
    recent: z
      .array(
        z.strictObject({
          code: z.string().nullable(),
          variant: id,
          size: z.string(),
          quantity: count,
          published: time,
        }),
      )
      .max(5),
    roster: z
      .strictObject({ members: z.array(member), devices: z.array(device) })
      .nullable(),
  })
  .refine(
    (v) =>
      v.empty <= v.published &&
      v.unreceived <= v.empty &&
      (v.roster !== null) === (v.role === "owner") &&
      (v.role === "cashier") === (v.drafts === null) &&
      [v.sales, v.sold, v.returned].every(
        (n) => (n === null) === (v.role === "catalogue_editor"),
      ),
  );
const position = z.string().regex(/^(0|[1-9]\d{0,18})\.[a-f0-9]{64}$/);
export const stockSnapshot = z
  .strictObject({ overview, cursor: position })
  .refine((v) => v.cursor.startsWith(v.overview.revision + "."));
export const stockChanges = stockVersion.extend({
  revisions: z.array(stockVersion.shape.revision).max(100),
  cursor: position,
  more: z.boolean(),
});
export type Snapshot = Checked<
  ResponseAt<"/v3/stock/snapshot">,
  z.infer<typeof stockSnapshot>
>;
export type Changes = Checked<
  ResponseAt<"/v3/stock/changes">,
  z.infer<typeof stockChanges>
>;
const cursor = z.string().regex(/^[1-9]\d{0,18}$/);
export const history = z.strictObject({
  before: cursor.nullable(),
  events: z
    .array(
      z.strictObject({
        id: cursor,
        actor: id,
        target: id.nullable(),
        action: z.enum(["access", "zone", "revoke", "limit"]),
        previous: z.string().nullable(),
        value: z.string().nullable(),
        result: z.enum(["saved", "conflict", "denied"]),
        happened_at: time,
      }),
    )
    .max(25),
});
type Checked<T, V extends T> = V;
type ResponseAt<
  P extends
    | "/v3/stock/snapshot"
    | "/v3/stock/changes"
    | "/v2/desk/overview"
    | "/v2/desk/history"
    | "/v2/desk/stock-version",
> = paths[P]["get"]["responses"][200]["content"]["application/json"];
export type Overview = Checked<
  ResponseAt<"/v2/desk/overview">,
  z.infer<typeof overview>
>;
export type Member = z.infer<typeof member>;
export type Device = z.infer<typeof device>;
export type History = Checked<
  ResponseAt<"/v2/desk/history">,
  z.infer<typeof history>
>;
export type Change =
  paths["/v2/desk/change"]["post"]["requestBody"]["content"]["application/json"];
