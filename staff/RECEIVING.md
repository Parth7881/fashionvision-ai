# Receiving and labels · 5.05

[Staff setup](SETUP.md) · [Import review](IMPORTS.md) · [Contract](../backend/openapi-desk.json) · [Evidence](../PROJECT_MEMORY/work/2026-12-26-738-receiving.md)

## Activate only on a test branch

Apply all migrations through [031](../database/migrations/031_receiving.sql) in order. The optional backend needs FV_STAFF_DESKTOP, FV_BRANCH_DESK, FV_CATALOGUE_IMPORT and FV_RECEIVING set to 1. Use the QR-capable backend dependencies. Include the pinned reader overlay for non-CSV evidence. In the staff build enable VITE_FV_BRANCH_DESK, VITE_FV_CATALOGUE_IMPORT and VITE_FV_RECEIVING with value 1. Preserve the identity and origin settings in the staff guide. Keep real data disabled.

Do not mix old and new writers. Enabling receiving blocks new v1 receipts on that API instance. Already committed v1 requests can still replay with the original key and payload. Before a rollback drain writes, retain the database and reconcile prepared and received entries with their actors. Keep legacy writes isolated during rollback. Never delete a receipt to undo a printing error.

## One item at a time

1. Confirm the branch. An owner or catalogue editor opens Receiving. Search published variants by code, supplier key, brand, style, colour or exact piece tag. Include items with zero availability. Inspect the size system, market, edition and source under Size chart and publication history. Missing reviewed ranges stay unknown.
2. For an incorrect transcription use Start correction. Verify against the same archived source, give a reason, retype the value, approve, then publish with the branch grant. Only the chart and display code may change. Prior editions remain in history. For legacy items without captured source consult Catalogue. The app cannot automatically bind new evidence to an unrelated legacy variant.
3. Set aside exactly one physical unit. Scan or enter its existing unique tag or choose Generate tag for a new, untagged unit. Use 1–40 ASCII letters, digits, hyphens or underscores, starting with a letter or digit. Check the item against the label. Prepare one piece reserves the tag for review. Confirm receipt commits one piece. Until confirmation a preparation can be cancelled. A changed edition requires cancellation and a fresh review.
4. For an interrupted request use Recover request. After a restart sign in to the same branch as the original staff member and open the pending piece. Check the tag before continuing. No offline receipts. If the actor lost access, quarantine the unit for owner reconciliation. Never generate another identity to resolve a timeout. A newly generated different tag on the same physical garment cannot be detected by the ledger.
5. Print label requests a verified QR for the unsold piece and current edition. Check the preview and actual output. The QR contains only the case-sensitive branch-local tag. Use a QR-capable scanner. If paper jams or the print dialog is cancelled choose the same tag again. Finish receipt clears the work queue and leaves the piece in stock. Reprint remains available under Available tags. Destroy damaged duplicates. The sample layout is 76 mm wide with a 25 mm QR, subject to print settings. A real label and scanner round trip is still required.
6. Count all available units of this variant. Refresh stock before counting. Record count saves the observation against the displayed stock revision. Any intervening stock change invalidates it. Count differences shows the owner the observed and expected counts, staff ID, time and stock revision. Investigate the ledger and recount before any separate authorized remediation. No quantity adjustment is performed here.

## Local verification

Run python -B backend/test_receiving.py, python -B backend/test_imports.py and python -B staff/test/loopback.py with project dependencies. Re-export the desk contract and regenerate the staff types before a build. Exercise a dropped response after commit, replay with the same intent and key, compare the two QR renders with the committed tag, then verify sold pieces cannot be printed. The headless browser substitutes the print dialog. Native WebView2, real accounts, printers, scanners and load remain unverified.
