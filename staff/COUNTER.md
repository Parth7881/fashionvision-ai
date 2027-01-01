# Sales and returns · 5.06

## 6.03 · Confirmations across counters

A sale affects inventory once. When a confirmation response is lost, use **Recover transaction**. The open screen retries the original action with its original request ID. Once the server confirms, a failed stock read keeps the transaction ID visible and offers **Refresh transactions**. This only reads current branch state. Check history for that ID if another terminal has already closed the receipt. Never create a fresh sale to recover a missing receipt. The ID identifies an inventory operation only.

The screen keeps recovery state in memory. Full restart, sign-in and branch changes are the separate 6.04 checks. See [local evidence](../PROJECT_MEMORY/work/2026-12-26-747-counter-replay.md).

## 6.01 · Conflicting scans

A visible sales basket and a prepared sale periodically recheck their original pieces. A changed tag, edition or stock movement blocks checkout. Remove the affected piece or cancel the review, then rescan. A failed background check pauses that action until a successful recheck. The server checks again in the transaction. A lost confirmation still uses the original recovery key.

If the operating system reports offline, local access ends. After sign-in, use any pending review or committed receipt on the server. Unsubmitted tags require a new scan. A transient check failure with an active session is different from signing out.

[Branch desk](DESK.md) · [Receiving](RECEIVING.md) · [Database changes](../database/migrations/032_checkout.sql) · [API](../backend/fashion_api/counter.py) · [Evidence](../PROJECT_MEMORY/work/2026-12-26-739-counter.md)

## Activation and rollback

Use a synthetic branch only. Apply migrations in order through 032. Run the backend with FV_STAFF_DESKTOP=1, FV_BRANCH_DESK=1 and FV_COUNTER=1 and the staff build with VITE_FV_BRANCH_DESK=1 and VITE_FV_COUNTER=1. Use the origin and sign-in settings in the staff guide. The receiving flags are separate. Enable all writer replicas together. New v1 sales and returns are refused on enabled instances, while matching prior v1 transactions remain replayable. Do not mix old writers with the new route.

Drain writes before disabling the console. Resolve open receipts first, check the inspection queue and reconcile each held item. Preserve stock events, jobs, inspection rows and the inspection guard. Disable writers before reverting a client. Turning off FV_COUNTER alone would permit new legacy operations. Never restore a historic inventory snapshot over live movements.

## At the counter

- Verify branch and account. Owners and cashiers can record sales, restock inspected pieces and set aside damaged ones. Only the owner can release or write off held stock. Catalogue editors cannot access the counter.
- Scan an individual piece tag, then Enter. Review the SKU, size, colour and tag. Add up to 100 distinct available pieces. Review sale prepares the whole basket. Stock is still available to competing staff until Confirm sale. Recheck the tags before confirming. A conflict rejects the whole basket. Cancel a stale review and scan again.
- A recorded transaction shows its ID and stock revision. Close transaction acknowledges this receipt. It never reverses inventory. Keep the original sale ID in the store's sales record. These controls do not collect payment, create a fiscal invoice, process a refund or open a customer session.
- To find a sale, enter its ID or exact tag. For a UUID-shaped tag choose Search as tag only. A resold piece may occur on multiple receipts. Check the date, branch and original receipt. Only pieces still associated with that sale are eligible.
- Check each return before recording it. Select inspected pieces for Restock or Hold. Give the condition for a hold, without personal information. Confirm one disposition per group. For a mixed return repeat for the other group. Each group is a separate atomic transaction.
- The owner opens Inspection queue, selects held pieces and records a reason for release or final write-off. A hold counts as one physical return. Releasing the piece restores availability without counting another return. Written-off items remain unavailable. A mistaken write-off needs controlled investigation and cannot be undone in the console.

## Interrupted operations

Unsubmitted scans live in memory. After a reload, verify the physical basket again. A prepared or confirmed operation survives restart on the server. Sign in to the same branch with the same account. Recover transaction resends the identical request and key after an uncertain response. Check the pending review, committed receipt and sale history before starting anything else. Never use a second staff login to recreate an unresolved intent. Keep inventory aside and escalate unresolved access loss to the store owner. Offline stock writes are blocked.

## Verification

Run python -B backend/test_counter.py, python -B database/test_database.py and python -B staff/test/loopback.py. Use the synthetic Linux rehearsal with the staff setup flag. Verify sale conflicts, recorded recovery, branch isolation, inspected partial returns and owner decisions. The generated desk contract includes the optional routes. Real users, native WebView2, hardware scanners, production load and site rollout have separate gates.
