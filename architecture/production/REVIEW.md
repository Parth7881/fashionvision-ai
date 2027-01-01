# Independent failure review · 25 December 2026

Pre-design review by Codex, using the existing tests, contract and failure cases as a separate check on proposed decisions. No external reviewer or independent certification. No application changes. Read against [current boundaries](../06-contracts.md), [handoff model](../test_handoff_design.py), [fit implementation](../../backend/fashion_api/fittings.py), [latest stock rule](../../database/migrations/019_camera_peer_scope.sql) and [physical limitations](../../PROJECT_MEMORY/work/2026-12-25-685-reference.md).

| Attractive shortcut | Counterexample | Design constraint and falsification test |
|---|---|---|
| One permission for camera, rendering and sharing | An adult wants sizes but refuses a likeness | Independent purposes. Deny image work while a permitted size flow still succeeds. |
| Pose plus wall scale proves size | Wall and torso at different depths give the same pose cue | Hold unattended sizing. Change only torso depth and detect unsupported geometry or fail field acceptance. |
| A good preview means a good fit | Correct logo, wrong waist | Fit decision never reads a render. Swap all outputs and demand identical size IDs. |
| One mutable catalogue | A new unstocked chart makes M ambiguous | Immutable editions and withdrawal on read. Replay migration 019 case for active and saved views. |
| Cache serving as stock | Last unit sold between ranking and display | Re-read authority. Reject stale checkout, remove advice, retain honest history. |
| Separate sales and inventory services now | Lost acknowledgement between commits | One ledger transaction. Disconnect after commit and replay the same key. |
| QR owner equals first scanner | A passer-by scans first | Reserve without read rights, explicit comparison and approval. Wrong scanner must see no detail. |
| Jobs can retry on HTTP timeout | Provider accepted, response lost | Reconcile by request identity or halt. Two charges violate the budget. |
| Signed object links for all downloads | Revocation during link lifetime | Mediated authorisation on each read. Deny a second request after delete. |
| Restored backups can reopen immediately | Recovery predates a deletion | Deny traffic until independent revocation watermark and receipt comparison succeed. |
| Prompt-generated supplier facts | Instructions in a spreadsheet pretend a size is verified | Isolated extraction, human approval, exact evidence and no grants to models. |
| Approve on aggregate averages | New lens fails in low light | Gate individual supported slices. Insufficient evidence keeps that slice off. |

Decision order for conflicts: prevent unauthorized exposure and irreversible writes first, preserve branch and stock truth next, preserve uncertainty, then optimize visual quality, latency and cost. No model selection, provider agreement or real trial follows from this review.
