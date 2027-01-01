import { Rejected } from "./http.ts";
import type { Change } from "./deskContract.ts";
import type { Api, Branch, Grant, Pair, Codes, Inbox, Invite } from "./http.ts";

export type View =
  | { kind: "login"; message?: string }
  | { kind: "busy"; message: string }
  | { kind: "branches"; list: Branch[]; inbox?: Inbox; message?: string }
  | { kind: "retry"; branch: Branch }
  | { kind: "locked" }
  | { kind: "active"; branch: Branch; until: number };

export const signedOut = "Signed out on this computer.";
const expired = "Session ended. Sign in again.";
const offline =
  "The service couldn’t confirm access. Check your connection and sign in again.";

export class Session {
  #api: Api;
  #proof = "";
  #grant?: Grant;
  #generation = 0;
  #operation = new AbortController();
  #key = "";
  #timer?: ReturnType<typeof setTimeout>;
  #deadline = 0;
  #listeners = new Set<() => void>();
  #view: View = { kind: "login" };
  readonly setup: boolean;
  constructor(api: Api, setup = false) {
    this.#api = api;
    this.setup = setup;
  }
  async #desk<T>(
    owner: boolean,
    call: (grant: Grant, signal: AbortSignal) => Promise<T>,
  ) {
    const grant = this.#grant,
      signal = this.#operation.signal;
    if (
      !grant ||
      this.#view.kind !== "active" ||
      Date.now() >= this.#deadline ||
      (owner && grant.staff_role !== "owner")
    )
      throw new Rejected(403);
    try {
      const value = await call(grant, signal);
      if (
        signal.aborted ||
        grant !== this.#grant ||
        Date.now() >= this.#deadline
      )
        throw new Rejected(403);
      return value;
    } catch (e) {
      if (
        !signal.aborted &&
        e instanceof Rejected &&
        [401, 403].includes(e.status)
      )
        this.#fail(e);
      throw e;
    }
  }
  counterView(body: import("./counterContract.ts").CounterQuery) {
    return this.#desk(false, (g, signal) => {
      if (g.staff_role === "catalogue_editor") throw new Rejected(403);
      return this.#api.counterView(g.access_token, signal, body);
    });
  }
  basket(tags: string[]) {
    return this.#desk(false, (g, signal) => {
      if (g.staff_role === "catalogue_editor") throw new Rejected(403);
      return this.#api.basket(g.access_token, signal, tags);
    });
  }
  counterAction(
    body: import("./counterContract.ts").CounterAction,
    key: string,
  ) {
    return this.#desk(false, (g, signal) => {
      if (
        g.staff_role === "catalogue_editor" ||
        (body.action === "prepare" &&
          ["release", "write_off"].includes(body.kind) &&
          g.staff_role !== "owner")
      )
        throw new Rejected(403);
      return this.#api.counterAction(g.access_token, signal, body, key);
    });
  }
  receiving<K extends import("./receivingContract.ts").Endpoint>(
    kind: K,
    body: import("./receivingContract.ts").InputFor<K>,
    key?: string,
  ) {
    return this.#desk(false, async (g, signal) => {
      if (
        g.staff_role === "cashier" ||
        (kind === "differences" && g.staff_role !== "owner")
      )
        throw new Rejected(403);
      return this.#api.receiving(g.access_token, signal, kind, body, key);
    });
  }
  catalogue(input: import("./importContract.ts").ImportRequest) {
    return this.#desk(false, async (g, signal) => {
      if (g.staff_role === "cashier") throw new Rejected(403);
      return this.#api.catalogue(g.access_token, signal, input);
    });
  }
  checkDeskAccess() {
    return this.#desk(false, async (g, signal) => {
      const current = await this.#api.check(g.access_token, signal);
      if (
        current.store_id !== g.store_id ||
        current.staff_role !== g.staff_role
      )
        throw new Rejected(403);
    });
  }
  report(days: import("./reportContract.ts").Period) {
    return this.#desk(true, async (g, s) => {
      const r = await this.#api.report(g.access_token, s, days);
      if (r.store_id !== g.store_id) throw new Rejected(403);
      return r;
    });
  }
  changes(after: string) {
    return this.#desk(false, async (g, signal) => {
      const page = await this.#api.changes(g.access_token, signal, after);
      if (page.store_id !== g.store_id) throw new Rejected(403);
      return page;
    });
  }
  stockVersion() {
    return this.#desk(false, async (g, signal) => {
      const v = await this.#api.stockVersion(g.access_token, signal);
      if (v.store_id !== g.store_id) throw new Rejected(403);
      return v.revision;
    });
  }
  overview() {
    return this.#desk(false, async (g, s) => {
      const v = await this.#api.overview(g.access_token, s);
      if (v.store_id !== g.store_id || v.role !== g.staff_role)
        throw new Rejected(403);
      return v;
    });
  }
  history(before?: string) {
    return this.#desk(true, (g, s) =>
      this.#api.history(g.access_token, s, before),
    );
  }
  change(body: Change, key: string) {
    return this.#desk(true, (g, s) =>
      this.#api.change(g.access_token, s, body, key),
    );
  }
  async offers(action?: Invite | { id: string }) {
    const g = this.#grant,
      signal = this.#operation.signal;
    if (
      !this.setup ||
      this.#view.kind !== "active" ||
      g?.staff_role !== "owner" ||
      Date.now() >= this.#deadline
    )
      throw new Rejected(403);
    try {
      const result = await this.#api.offers(g.access_token, signal, action);
      if (signal.aborted || this.#grant !== g || Date.now() >= this.#deadline)
        throw new Rejected(403);
      return result;
    } catch (e) {
      if (
        !signal.aborted &&
        e instanceof Rejected &&
        [401, 403].includes(e.status)
      )
        this.#fail(e);
      throw e;
    }
  }
  recover(email: string, signal: AbortSignal) {
    if (!this.setup || this.#view.kind !== "login") throw new Rejected(403);
    return this.#api.recover(email, signal);
  }
  reset(email: string, code: string, password: string, signal: AbortSignal) {
    if (!this.setup || this.#view.kind !== "login") throw new Rejected(403);
    return this.#api.reset(email, code, password, signal);
  }
  async accept(id: string) {
    const v = this.#view;
    if (
      !this.setup ||
      v.kind !== "branches" ||
      !v.inbox?.offers.some((o) => o.id === id) ||
      !this.#proof
    )
      return;
    if (this.#deadline <= Date.now()) return this.exit(expired);
    const op = this.#begin({ kind: "busy", message: "Confirming invitation…" });
    let message = "Access confirmed. Select your branch to continue.";
    try {
      await this.#api.accept(this.#proof, id, op.signal);
    } catch {
      message =
        "Check the refreshed list. This invitation could not be confirmed.";
    }
    if (op.current()) await this.branches(message);
  }
  subscribe = (fn: () => void) => {
    this.#listeners.add(fn);
    return () => {
      this.#listeners.delete(fn);
    };
  };
  snapshot = () => this.#view;
  async review(
    codes: Codes,
    change?: { row: Pair; decision: Pair["decision"] },
  ) {
    const grant = this.#grant,
      signal = this.#operation.signal;
    if (
      this.#view.kind !== "active" ||
      !grant ||
      grant.staff_role === "cashier" ||
      this.#deadline <= Date.now()
    )
      throw new Rejected(403);
    try {
      const result = change
        ? [
            await this.#api.publish(
              grant.access_token,
              codes,
              change.row,
              change.decision,
              signal,
            ),
          ]
        : await this.#api.inspect(grant.access_token, codes, signal);
      if (
        signal.aborted ||
        grant !== this.#grant ||
        this.#deadline <= Date.now()
      )
        throw new Rejected(403);
      return result;
    } catch (e) {
      if (
        !signal.aborted &&
        e instanceof Rejected &&
        [401, 403].includes(e.status)
      )
        this.#fail(e);
      throw e;
    }
  }
  #show(view: View) {
    this.#view = view;
    for (const fn of this.#listeners) fn();
  }
  #begin(view: View) {
    const generation = ++this.#generation;
    this.#operation.abort();
    this.#operation = new AbortController();
    this.#show(view);
    return {
      signal: this.#operation.signal,
      current: () => generation === this.#generation,
    };
  }
  #limit(until: number) {
    clearTimeout(this.#timer);
    this.#deadline = until;
    this.#timer = setTimeout(
      () => this.exit(expired),
      Math.max(0, until - Date.now()),
    );
  }
  #fail(e: unknown) {
    const msg =
      e instanceof Rejected && [400, 401, 403].includes(e.status)
        ? "Sign-in or branch access was denied. Check your account with the store owner."
        : offline;
    void this.exit(msg);
  }
  async login(email: string, password: string) {
    if (this.#view.kind !== "login") return;
    const op = this.#begin({ kind: "busy", message: "Checking your account…" });
    try {
      const start = Date.now();
      const result = await this.#api.login(email.trim(), password, op.signal);
      if (!op.current()) return;
      this.#proof = result.access_token;
      this.#limit(start + 1000 * Math.min(result.expires_in, 900));
      await this.branches();
    } catch (e) {
      if (op.current()) this.#fail(e);
    }
  }
  async branches(message?: string) {
    if (!this.#proof) return;
    const op = this.#begin({
      kind: "busy",
      message: "Checking available branches…",
    });
    this.#key = "";
    try {
      if (this.#grant) {
        await this.#api.end(this.#grant.access_token, op.signal);
        if (!op.current()) return;
        this.#grant = undefined;
      }
      if (this.setup) {
        const inbox = await this.#api.inbox(this.#proof, op.signal);
        if (op.current())
          this.#show({
            kind: "branches",
            list: inbox.branches,
            inbox,
            message,
          });
        return;
      }
      const list = await this.#api.list(this.#proof, op.signal);
      if (op.current()) this.#show({ kind: "branches", list });
    } catch (e) {
      if (op.current()) this.#fail(e);
    }
  }
  async choose(id: string) {
    const v = this.#view;
    const branch =
      v.kind === "branches"
        ? v.list.find((b) => b.store_id === id)
        : v.kind === "retry" && v.branch.store_id === id
          ? v.branch
          : null;
    if (!branch || !this.#proof) return;
    if (this.#deadline <= Date.now()) return this.exit(expired);
    const op = this.#begin({ kind: "busy", message: "Verifying your branch…" });
    if (v.kind === "branches") this.#key = crypto.randomUUID();
    try {
      const grant = await this.#api.select(
        this.#proof,
        branch,
        this.#key,
        op.signal,
      );
      if (!op.current()) {
        if (this.#grant?.access_token !== grant.access_token)
          void this.#api
            .end(grant.access_token, new AbortController().signal)
            .catch(() => {});
        return;
      }
      this.#grant = grant;
      const until = Date.parse(grant.expires_at);
      if (
        grant.store_id !== id ||
        grant.staff_role !== branch.staff_role ||
        !Number.isFinite(until) ||
        until <= Date.now() ||
        until > Date.now() + 900000
      )
        return this.exit(expired);
      this.#limit(Math.min(until, this.#deadline));
      await this.#verify();
    } catch (e) {
      if (!op.current()) return;
      if (
        e instanceof TypeError ||
        (e instanceof DOMException && e.name === "TimeoutError") ||
        (e instanceof Rejected && e.status >= 500)
      )
        this.#show({ kind: "retry", branch });
      else this.#fail(e);
    }
  }
  async #verify() {
    const g = this.#grant;
    if (!g || Date.now() >= this.#deadline) return this.exit(expired);
    const op = this.#begin({
      kind: "busy",
      message: "Checking current permissions…",
    });
    try {
      const b = await this.#api.check(g.access_token, op.signal);
      if (!op.current()) return;
      if (
        b.store_id !== g.store_id ||
        b.staff_role !== g.staff_role ||
        Date.now() >= this.#deadline
      )
        return this.exit(expired);
      this.#show({ kind: "active", branch: b, until: this.#deadline });
    } catch (e) {
      if (op.current()) this.#fail(e);
    }
  }
  hide() {
    if (this.#view.kind === "active") this.#begin({ kind: "locked" });
    else if (!["login", "locked"].includes(this.#view.kind))
      void this.exit(expired);
  }
  resume() {
    if (this.#view.kind === "locked") return this.#verify();
  }
  async exit(message = signedOut) {
    const g = this.#grant,
      p = this.#proof;
    clearTimeout(this.#timer);
    this.#deadline = 0;
    this.#key = "";
    this.#grant = undefined;
    this.#proof = "";
    const op = this.#begin({ kind: "login", message });
    const stop = new AbortController();
    const attempts = await Promise.allSettled([
      g ? this.#api.end(g.access_token, stop.signal) : null,
      p ? this.#api.signout(p, stop.signal) : null,
    ]);
    if (op.current() && attempts.some((x) => x.status === "rejected"))
      this.#show({
        kind: "login",
        message:
          "Local access cleared. Remote sign-out could not be confirmed.",
      });
  }
}
