import { z } from "zod";
import {
  basket,
  draft,
  counterView,
  type CounterAction,
  type CounterQuery,
} from "./counterContract.ts";
import {
  decodeIntake,
  type InputFor,
  type Endpoint,
} from "./receivingContract.ts";
import { parseReport, type Period } from "./reportContract.ts";
import {
  stockSnapshot,
  stockChanges,
  type Snapshot,
  type Changes,
  history,
  stockVersion,
  type StockVersion,
} from "./deskContract.ts";
import {
  queue,
  review,
  receipt,
  type ImportRequest,
} from "./importContract.ts";
import type { Change } from "./deskContract.ts";
import type { components } from "./contract";
const item = z.strictObject({
  variant_id: z.uuid(),
  revision: z.number().int().positive(),
  brand: z.string(),
  colour: z.string(),
  size: z.string(),
});
const pair = z.strictObject({
  shirt: item,
  trousers: item,
  decision: z.enum(["approved", "excluded", "neutral"]),
  version: z.string().regex(/^\d{1,19}$/),
  collection: z.string(),
  category: z.string(),
});
export type Pair = z.infer<typeof pair>;
export type Codes = { shirt_code: string; trousers_code: string };
type Schema = components["schemas"];
export const roles = {
  owner: "Owner",
  catalogue_editor: "Catalogue editor",
  cashier: "Cashier",
} as const;
const role = z.enum(["owner", "cashier", "catalogue_editor"]);
const branch = z.strictObject({
  store_id: z.uuid(),
  name: z
    .string()
    .trim()
    .min(1)
    .max(256)
    .regex(/^[^\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]+$/u),
  staff_role: role,
}) satisfies z.ZodType<Schema["Branch"]>;
export type Branch = z.infer<typeof branch>;
const offer = z
  .strictObject({
    id: z.uuid(),
    name: branch.shape.name,
    branch: z.uuid().nullable(),
    role,
    expires_at: z.iso.datetime({ offset: true }),
  })
  .refine((o) => (o.role === "owner") === (o.branch === null));
const sent = z.array(
  z.strictObject({
    id: z.uuid(),
    recipient: z.uuid(),
    role: z.enum(["cashier", "catalogue_editor"]),
    expires_at: z.iso.datetime({ offset: true }),
  }),
);
export type Sent = z.infer<typeof sent>[number];
export type Invite = Pick<Sent, "recipient" | "role">;
const directory = z
  .strictObject({ branches: z.array(branch).max(500) })
  .refine(
    (r) =>
      new Set(r.branches.map((b) => b.store_id)).size === r.branches.length,
  ) satisfies z.ZodType<Schema["Directory"]>;
const grant = z.strictObject({
  store_id: z.uuid(),
  staff_role: role,
  access_token: z.string().regex(/^[\w-]{43}$/),
  token_type: z.literal("bearer"),
  expires_at: z.iso.datetime({ offset: true }),
}) satisfies z.ZodType<Schema["Grant"]>;
export type Grant = z.infer<typeof grant>;
const inbox = z
  .strictObject({
    staff_id: z.uuid(),
    branches: z.array(branch).max(500),
    offers: z.array(offer),
  })
  .refine((r) => directory.safeParse({ branches: r.branches }).success);
export type Inbox = z.infer<typeof inbox>;
const proof = z.object({
  access_token: z
    .string()
    .min(1)
    .max(4096)
    .regex(/^[\w.-]+$/),
  expires_in: z.number().int().positive(),
});
export class Rejected extends Error {
  status: number;
  constructor(status: number) {
    super("Access request failed");
    this.status = status;
  }
}
export type Config = { api: string; identity: string; publishable: string };
function origin(raw: string) {
  const u = new URL(raw);
  if (u.protocol !== "https:" || u.origin !== raw)
    throw new Error("Bad origin");
  return u.origin;
}
export function configure(input: Config) {
  const api = origin(input.api),
    id = origin(input.identity);
  if (
    api === id ||
    !/^sb_publishable_[a-zA-Z0-9_-]{8,160}$/.test(input.publishable)
  )
    throw new Error("Missing public configuration");
  return { api, identity: id, publishable: input.publishable };
}
export function transport(input: Config) {
  const cfg = configure(input);
  async function request(
    path: string,
    signal: AbortSignal,
    params: {
      token?: string;
      body?: object;
      key?: string;
      provider?: boolean;
      put?: boolean;
    } = {},
  ) {
    const { token, body, key, provider } = params;
    const h: Record<string, string> = { Accept: "application/json" };
    if (provider) h.apikey = cfg.publishable;
    if (token) h.Authorization = "Bearer " + token;
    if (body) h["Content-Type"] = "application/json";
    if (key) h["Idempotency-Key"] = key;
    const res = await fetch((provider ? cfg.identity : cfg.api) + path, {
      method: params.put ? "PUT" : body ? "POST" : "GET",
      body: body ? JSON.stringify(body) : undefined,
      headers: h,
      signal: AbortSignal.any([signal, AbortSignal.timeout(10000)]),
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      referrerPolicy: "no-referrer",
    });
    if (!res.ok) throw new Rejected(res.status);
    if (res.status === 204) return null;
    if (!res.headers.get("content-type")?.startsWith("application/json"))
      throw new Rejected(502);
    return (await res.json()) as unknown;
  }
  return {
    async counterView(token: string, signal: AbortSignal, body: CounterQuery) {
      return counterView.parse(
        await request("/v2/counter/view", signal, { token, body }),
      );
    },
    async basket(token: string, signal: AbortSignal, tags: string[]) {
      const parsed = basket.parse(
        await request("/v2/counter/basket", signal, { token, body: { tags } }),
      );
      if (
        parsed.length !== tags.length ||
        parsed.some(
          (i) =>
            !tags.includes(i.tag) ||
            i.status !== "available" ||
            i.revision === null,
        )
      )
        throw new Rejected(502);
      return parsed;
    },
    async counterAction(
      token: string,
      signal: AbortSignal,
      body: CounterAction,
      key: string,
    ) {
      return draft.parse(
        await request("/v2/counter/action", signal, { token, body, key }),
      );
    },
    async receiving<K extends Endpoint>(
      token: string,
      signal: AbortSignal,
      kind: K,
      body: InputFor<K>,
      key?: string,
    ) {
      const endpoint = {
        search: "search",
        detail: "detail",
        action: "action",
        label: "label",
        differences: "differences",
      }[kind];
      if (!endpoint) throw new Rejected(422);
      const path = "/v2/receiving/" + endpoint;
      const data =
        kind === "differences"
          ? await request(
              path +
                "?page=" +
                encodeURIComponent((body as { page: number }).page),
              signal,
              { token },
            )
          : await request(path, signal, {
              token,
              body,
              ...(kind === "action" ? { key } : {}),
            });
      return decodeIntake(kind, data);
    },
    async catalogue(token: string, signal: AbortSignal, input: ImportRequest) {
      if (input.kind === "queue")
        return {
          kind: input.kind,
          data: queue.parse(
            await request("/v2/imports/queue?page=" + input.page, signal, {
              token,
            }),
          ),
        };
      if (input.kind === "review")
        return {
          kind: input.kind,
          data: review.parse(
            await request(
              "/v2/imports/review?batch=" + encodeURIComponent(input.batch),
              signal,
              { token },
            ),
          ),
        };
      return {
        kind: input.kind,
        data: receipt.parse(
          await request(
            input.kind === "action"
              ? "/v2/imports/action"
              : "/v2/imports/upload",
            signal,
            { token, key: input.key, body: input.body },
          ),
        ),
      };
    },
    async report(token: string, signal: AbortSignal, days: Period) {
      return parseReport(
        await request("/v2/desk/report?days=" + days, signal, { token }),
        days,
      );
    },
    async stockVersion(
      token: string,
      signal: AbortSignal,
    ): Promise<StockVersion> {
      return stockVersion.parse(
        await request("/v2/desk/stock-version", signal, { token }),
      );
    },
    async changes(
      token: string,
      signal: AbortSignal,
      after: string,
    ): Promise<Changes> {
      return stockChanges.parse(
        await request(
          "/v3/stock/changes?after=" + encodeURIComponent(after),
          signal,
          { token },
        ),
      );
    },
    async overview(token: string, signal: AbortSignal) {
      const v: Snapshot = stockSnapshot.parse(
        await request("/v3/stock/snapshot", signal, { token }),
      );
      return { ...v.overview, cursor: v.cursor };
    },
    async history(token: string, signal: AbortSignal, before?: string) {
      return history.parse(
        await request(
          "/v2/desk/history" +
            (before ? "?before=" + encodeURIComponent(before) : ""),
          signal,
          { token },
        ),
      );
    },
    async change(
      token: string,
      signal: AbortSignal,
      body: Change,
      key: string,
    ) {
      if (
        (await request("/v2/desk/change", signal, { token, body, key })) !==
        null
      )
        throw new Rejected(502);
    },
    async inbox(token: string, signal: AbortSignal) {
      return inbox.parse(await request("/v2/setup/inbox", signal, { token }));
    },
    async accept(token: string, id: string, signal: AbortSignal) {
      return z
        .strictObject({ store_id: z.uuid() })
        .parse(
          await request("/v2/setup/accept", signal, { token, body: { id } }),
        );
    },
    async offers(
      token: string,
      signal: AbortSignal,
      action?: Invite | { id: string },
    ) {
      const op = !action ? "offers" : "id" in action ? "cancel" : "invite";
      return sent.parse(
        await request("/v2/setup/" + op, signal, { token, body: action }),
      );
    },
    async recover(email: string, signal: AbortSignal) {
      try {
        await request("/auth/v1/recover", signal, {
          provider: true,
          body: { email },
        });
      } catch (e) {
        if (!(e instanceof Rejected && [400, 404, 422].includes(e.status)))
          throw e;
      }
    },
    async reset(
      email: string,
      code: string,
      password: string,
      signal: AbortSignal,
    ) {
      const { access_token: token } = proof.parse(
        await request("/auth/v1/verify", signal, {
          provider: true,
          body: { type: "recovery", email, token: code },
        }),
      );
      let updated = false;
      try {
        await request("/auth/v1/user", signal, {
          provider: true,
          put: true,
          token,
          body: { password },
        });
        updated = true;
      } finally {
        // Complete revocation even if the recovery form closes during the update.
        const cleanup = new AbortController().signal;
        const closed = await Promise.allSettled([
          request("/v2/setup/end-access", cleanup, { token, body: {} }),
          request("/auth/v1/logout?scope=global", cleanup, {
            provider: true,
            token,
            body: {},
          }),
        ]);
        if (updated && closed.some((x) => x.status === "rejected"))
          return false;
      }
      return true;
    },
    async inspect(token: string, codes: Codes, signal: AbortSignal) {
      return z
        .array(pair)
        .max(40)
        .parse(
          await request("/v2/outfit-pairs/inspect", signal, {
            token,
            body: codes,
          }),
        );
    },
    async publish(
      token: string,
      codes: Codes,
      row: Pair,
      decision: Pair["decision"],
      signal: AbortSignal,
    ) {
      const ref = ({ variant_id, revision }: Pair["shirt"]) => ({
        variant_id,
        revision,
      });
      const body = {
        ...codes,
        shirt: ref(row.shirt),
        trousers: ref(row.trousers),
        expected_version: row.version,
        decision,
      };
      const saved = pair.parse(
        await request("/v2/outfit-pairs/publish", signal, { token, body }),
      );
      if (
        saved.decision !== decision ||
        (["shirt", "trousers"] as const).some(
          (k) =>
            saved[k].variant_id !== row[k].variant_id ||
            saved[k].revision !== row[k].revision,
        )
      )
        throw new Rejected(502);
      return saved;
    },
    async login(email: string, password: string, signal: AbortSignal) {
      return proof.parse(
        await request("/auth/v1/token?grant_type=password", signal, {
          provider: true,
          body: { email, password },
        }),
      );
    },
    async list(token: string, signal: AbortSignal) {
      return directory.parse(
        await request("/v2/memberships", signal, { token }),
      ).branches;
    },
    async select(token: string, b: Branch, key: string, signal: AbortSignal) {
      const body: Schema["Choice"] = { store_id: b.store_id };
      return grant.parse(
        await request("/v2/sessions/select-store", signal, {
          token,
          key,
          body,
        }),
      );
    },
    async check(token: string, signal: AbortSignal) {
      return branch.parse(
        await request("/v2/sessions/current", signal, { token }),
      );
    },
    async end(token: string, signal: AbortSignal) {
      try {
        if (
          (await request("/v2/sessions/end", signal, { token, body: {} })) !==
          null
        )
          throw new Rejected(502);
      } catch (e) {
        if (!(e instanceof Rejected && e.status === 401)) throw e;
      }
    },
    async signout(token: string, signal: AbortSignal) {
      await request("/auth/v1/logout?scope=local", signal, {
        provider: true,
        token,
        body: {},
      });
    },
  };
}
export type Api = ReturnType<typeof transport>;
