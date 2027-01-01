import { useEffect, useState, useRef } from "react";
import { roles } from "./http.ts";
import type { Inbox, Invite, Sent } from "./http.ts";
import type { Session } from "./session.ts";

type Props = { session: Session };
export function Invitations({ session, inbox }: { inbox: Inbox } & Props) {
  return (
    <section className="pair-review setup" aria-label="Branch invitations">
      <h2>Branch invitations</h2>
      {inbox.offers.map((o) => (
        <article key={o.id}>
          <bdi>{o.name}</bdi>
          <small>
            {roles[o.role]} ·{" "}
            {o.branch ? o.branch.slice(-8).toUpperCase() : "New branch"}
          </small>
          <small>Expires {new Date(o.expires_at).toLocaleString()}</small>
          <button onClick={() => session.accept(o.id)}>
            {o.branch ? "Accept invitation" : "Create branch as owner"}
          </button>
        </article>
      ))}
      <small>
        Share this staff ID only with your store owner or setup administrator.
      </small>
      <code>{inbox.staff_id}</code>
      <button onClick={() => session.branches()}>Refresh invitations</button>
    </section>
  );
}

export function Manage({ session }: Props) {
  const [pending, setPending] = useState<Sent[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState<Invite>();
  async function send(action?: Invite | { id: string }) {
    if (busy) return;
    setBusy(true);
    setMessage("Checking invitations…");
    try {
      const list = await session.offers(action);
      setPending(list);
      setMessage(
        action
          ? "id" in action
            ? "Invitation cancelled."
            : "Invitation ready in the staff member’s account."
          : list.length
            ? "Pending invitations"
            : "No pending invitations.",
      );
    } catch {
      setPending([]);
      setMessage(
        "Could not confirm this change. Refresh invitations before trying again.",
      );
    } finally {
      setDraft(undefined);
      setBusy(false);
    }
  }
  return (
    <details
      className="pair-review setup"
      onToggle={(event) => {
        if (event.currentTarget.open) void send();
        else setDraft(undefined);
      }}
    >
      <summary>Invite staff</summary>
      {draft ? (
        <article>
          <strong>Invite as {roles[draft.role]}?</strong>
          <code>{draft.recipient}</code>
          <small>
            Confirm this staff ID with the recipient. The invitation expires
            after 24 hours.
          </small>
          <button disabled={busy} onClick={() => send(draft)}>
            Confirm invitation
          </button>
          <button disabled={busy} onClick={() => setDraft(undefined)}>
            Back
          </button>
        </article>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            const data = new FormData(event.currentTarget);
            setDraft({
              recipient: String(data.get("recipient")).trim(),
              role:
                data.get("role") === "cashier" ? "cashier" : "catalogue_editor",
            });
          }}
        >
          <label>
            Recipient staff ID
            <input
              required
              name="recipient"
              autoComplete="off"
              disabled={busy}
              pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
              placeholder="Paste the ID from Branch invitations"
            />
          </label>
          <label>
            Branch role{" "}
            <select name="role" disabled={busy}>
              <option value="cashier">Cashier</option>
              <option value="catalogue_editor">Catalogue editor</option>
            </select>
          </label>
          <button disabled={busy}>Review invitation</button>
          <button type="button" disabled={busy} onClick={() => send()}>
            Refresh invitations
          </button>
        </form>
      )}
      <small role="status">{message}</small>
      {pending.map((o) => (
        <article key={o.id}>
          <strong>{roles[o.role]}</strong>
          <code>{o.recipient}</code>
          <small>Expires {new Date(o.expires_at).toLocaleString()}</small>
          <button disabled={busy} onClick={() => send({ id: o.id })}>
            Cancel invitation
          </button>
        </article>
      ))}
    </details>
  );
}

export function Recovery({ session }: Props) {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const holder = useRef<HTMLDetailsElement>(null);
  const request = useRef<AbortController | null>(null);
  function clear() {
    request.current?.abort();
    holder.current?.querySelector("form")?.reset();
    setBusy(false);
    setMessage("");
    setEmail("");
  }
  useEffect(() => {
    function hide() {
      if (document.hidden && holder.current) holder.current.open = false;
    }
    document.addEventListener("visibilitychange", hide);
    return () => {
      request.current?.abort();
      document.removeEventListener("visibilitychange", hide);
    };
  }, []);
  return (
    <details
      ref={holder}
      className="pair-review setup"
      onToggle={(e) => {
        if (!e.currentTarget.open) clear();
      }}
    >
      <summary>Forgot password?</summary>
      <form
        key={email}
        onSubmit={async (e) => {
          e.preventDefault();
          if (busy) return;
          const form = e.currentTarget,
            data = new FormData(form);
          const op = new AbortController();
          request.current = op;
          setBusy(true);
          setMessage("Please wait…");
          form.reset();
          try {
            if (!email) {
              const address = String(data.get("address")).trim();
              const existing =
                (e.nativeEvent as SubmitEvent).submitter?.getAttribute(
                  "value",
                ) === "existing";
              if (!existing) await session.recover(address, op.signal);
              if (!op.signal.aborted) {
                setEmail(address);
                setMessage(
                  existing
                    ? "Enter your existing email code."
                    : "If this account exists, enter the code sent to your email.",
                );
              }
            } else {
              const complete = await session.reset(
                email,
                String(data.get("code")),
                String(data.get("newPassword")),
                op.signal,
              );
              if (!op.signal.aborted) {
                setEmail("");
                setMessage(
                  complete
                    ? "Password updated. Sign in again above."
                    : "Password updated. Ask your administrator to check session revocation before signing in.",
                );
              }
            }
          } catch {
            if (!op.signal.aborted)
              setMessage(
                email
                  ? "Reset unconfirmed. Check your code and password or request a new code."
                  : "Could not request a code. Try again later.",
              );
          } finally {
            if (!op.signal.aborted) setBusy(false);
          }
        }}
      >
        <small role="status">{message}</small>
        {!email ? (
          <label>
            Recovery email
            <input
              required
              name="address"
              type="email"
              autoComplete="off"
              maxLength={254}
            />
          </label>
        ) : (
          <>
            <label>
              Email code
              <input
                required
                name="code"
                inputMode="numeric"
                autoComplete="off"
                pattern="[0-9]{6,10}"
              />
            </label>
            <label>
              New password
              <input
                required
                name="newPassword"
                type="password"
                minLength={12}
                maxLength={512}
                autoComplete="new-password"
              />
            </label>
          </>
        )}
        <button disabled={busy}>
          {email ? "Reset password" : "Request code"}
        </button>
        {!email && (
          <button disabled={busy} value="existing">
            Use existing code
          </button>
        )}
        {email && (
          <button type="button" disabled={busy} onClick={clear}>
            Start over
          </button>
        )}
      </form>
    </details>
  );
}
