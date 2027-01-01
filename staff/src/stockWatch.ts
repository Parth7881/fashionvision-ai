import type { Changes } from "./deskContract.ts";

// A page invalidates a view. Never apply a unit delta or advance the checkpoint
// without replacing the whole branch view from a checked snapshot.
export function classifyStock(before: string, page: Changes) {
  const start = BigInt(before),
    head = BigInt(page.revision);
  if (head < start) return "reset";
  let at = start;
  for (const version of page.revisions) {
    const next = BigInt(version);
    if (next === at) continue;
    if (next !== at + 1n || next > head) return "reset";
    at = next;
  }
  if (
    !page.cursor.startsWith(at.toString() + ".") ||
    page.more !== head > at ||
    (at === start && head !== start)
  )
    return "reset";
  return at === start ? "same" : "refresh";
}

import type { Piece } from "./counterContract.ts";

// A return and resale can leave the same count but a different movement.
export function samePieces(before: Piece[], current: Piece[]) {
  const rows = new Map(current.map((p) => [p.tag, p]));
  return (
    before.length === current.length &&
    rows.size === before.length &&
    before.every((p) => {
      const now = rows.get(p.tag);
      return (
        now?.status === "available" &&
        now.revision !== null &&
        now.revision === p.revision &&
        now.movement === p.movement &&
        now.sku === p.sku
      );
    })
  );
}

// One foreground reader per visible surface. Ignore late results after navigation
// or network changes, and collapse simultaneous resume events into one follow-up.
export function watchStock(
  check: (current: () => boolean, resumed: boolean) => Promise<void>,
  offline: () => void,
) {
  let disposed = false,
    running = false,
    again = false,
    generation = 0;
  async function read(resumed: boolean) {
    if (disposed || document.hidden || !navigator.onLine) return;
    if (running) {
      again ||= resumed;
      return;
    }
    running = true;
    const ticket = generation;
    try {
      await check(
        () =>
          !disposed &&
          generation === ticket &&
          !document.hidden &&
          navigator.onLine,
        resumed,
      );
    } finally {
      running = false;
      if (again) {
        again = false;
        void read(true);
      }
    }
  }
  function resume() {
    void read(true);
  }
  function disconnect() {
    generation++;
    offline();
  }
  function visibility() {
    if (document.hidden) generation++;
    else resume();
  }
  const timer = window.setInterval(() => void read(false), 5000);
  window.addEventListener("focus", resume);
  window.addEventListener("online", resume);
  window.addEventListener("offline", disconnect);
  document.addEventListener("visibilitychange", visibility);
  if (!navigator.onLine) disconnect();
  return () => {
    disposed = true;
    window.clearInterval(timer);
    window.removeEventListener("focus", resume);
    window.removeEventListener("online", resume);
    window.removeEventListener("offline", disconnect);
    document.removeEventListener("visibilitychange", visibility);
  };
}
