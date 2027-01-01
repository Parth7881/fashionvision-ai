import { z } from "zod";
import type { paths } from "./desk-api";
export type Period = 1 | 7 | 30 | 90;
const count = z.number().int().nonnegative();
const row = z
  .strictObject({
    day: z.iso.date(),
    fittings: count,
    linked_fittings: count,
    sales: count,
    linked_sales: count,
    sold: count,
    returned: count,
    held: count,
    released: count,
    written_off: count,
  })
  .refine(
    (d) =>
      d.linked_fittings <= d.fittings &&
      d.linked_sales <= d.sales &&
      d.sales <= d.sold &&
      d.held <= d.returned &&
      d.sales > 0 === d.sold > 0,
  );
const schema = z.strictObject({
  store_id: z.uuid(),
  zone: z.string().min(1),
  revision: z.string().regex(/^\d+$/),
  observed_at: z.iso.datetime({ offset: true }),
  days: z.array(row).min(1).max(90),
});
export type Report =
  paths["/v2/desk/report"]["get"]["responses"][200]["content"]["application/json"];
export type Day = Report["days"][number];
const metrics = [
  "sales",
  "sold",
  "returned",
  "held",
  "released",
  "written_off",
  "fittings",
  "linked_sales",
  "linked_fittings",
] as const;
export function totals(days: Day[]) {
  const total = {
    sales: 0,
    sold: 0,
    returned: 0,
    held: 0,
    released: 0,
    written_off: 0,
    fittings: 0,
    linked_sales: 0,
    linked_fittings: 0,
  };
  for (const d of days)
    for (const k of metrics) {
      total[k] += d[k];
      if (!Number.isSafeInteger(total[k])) throw Error("Invalid report total");
    }
  if (total.linked_fittings > total.linked_sales)
    throw Error("Invalid attribution");
  return total;
}
export function parseReport(input: unknown, period: Period): Report {
  const r = schema.parse(input);
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: r.zone,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).formatToParts(new Date(r.observed_at));
  const part = (key: string) => parts.find((p) => p.type === key)?.value;
  const today = Date.parse(
    part("year") + "-" + part("month") + "-" + part("day") + "T00:00:00Z",
  );
  if (
    r.days.length !== period ||
    r.days.some((d, i) => Date.parse(d.day) !== today - i * 86400000)
  )
    throw Error("Invalid report dates");
  totals(r.days);
  return r;
}
