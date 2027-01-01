# Staff desktop · access, setup and branch operations

[Checked stock](../backend/STOCK_SYNC.md) · the overview now requires the v3 stock endpoints. Upgrade the service first. The client replaces the entire stock view on changes, invalid cursors and reconnect.

[Stock sync · 6.01](../PROJECT_MEMORY/work/2026-12-26-745-stock-sync.md). Desktop overview checks branch revision while visible. Sales baskets and prepared sales recheck their actual tags. A missing signal hides stock and retries. Full network loss signs staff out. See [counter recovery](COUNTER.md).

[Dark staff workspace](../PROJECT_MEMORY/work/2026-12-26-742-dark-workspace.md) uses the existing branch and report endpoints. Owners can focus any weekday in Sales activity and open the full report. A weekly report mismatch never replaces the current inventory.

[5.07 reports and Windows packaging](REPORTS.md) adds an owner-only branch calendar after migration 033, a separate rehearsal profile, signed release controls and a read-only inventory drain check. The extended desk now has 57 API paths. See the [verification record](../PROJECT_MEMORY/work/2026-12-26-741-reports-windows.md) for native build limits.

[5.06 sales and returns](COUNTER.md) uses migration 032, the branch desk and both counter switches. Staff can recover sales and separate stock ready for resale from pieces awaiting inspection. [Workspace design](../PROJECT_MEMORY/work/2026-12-26-740-staff-design.md).

[5.05 receiving and labels](RECEIVING.md) adds search including zero stock, current and prior charts, reviewed corrections, one-piece intake, label recovery and physical count differences. Requires 031 and the combined receiving flags.

[5.04 supplier review](IMPORTS.md) requires the branch desk and migration 030. The optional extended API includes the imports contract. Use the [CSV headers](supplier-template.csv) for a structured source. Only approved new editions can be published. Receiving is separate.

The [first local flow](../PROJECT_MEMORY/work/2026-12-25-712-desktop.md) covers pre-linked staff accounts. The app has a React and TypeScript build and a Tauri 2 shell. Use the 5.07 record for native build status. [5.02](SETUP.md) adds locally tested owner activation, employee invitations and password recovery with a simulated issuer. [5.03](DESK.md) adds the local branch dashboard, owner controls and change history. The live provider remains untested.

## Local verification

Use Node 24 and the project's [local PostgreSQL setup](../database/README.md). From this directory with dependencies installed using the committed lockfile, run the following commands.

```powershell
npm ci --ignore-scripts
npm run contract
npm run build
npm test
python -B ../backend/test_staff_desktop.py
python -B ../backend/test_staff_setup.py
python -B test/loopback.py
```

The last command uses the locally installed Chromium headless shell revision 1248, a temporary server on loopback and a fresh database. It supplies a synthetic login response and ephemeral signed test claims through a pipe. API calls reach the local ASGI application and database. All other browser requests are intercepted. Test assets go to dist-test and screenshots to ../output/capture. Neither belongs in the packaged build.

The app uses [generated API types](src/contract.d.ts) with [runtime validation](src/http.ts). A signed identity proof lists branches and selects one. The API grants an opaque session that expires within 15 minutes. The [controller](src/session.ts) checks the actual role again before rendering. A switch clears the active screen and ends the old bearer before showing a fresh directory. Selection retries reuse one UUID. Sign-out clears memory first. If revocation cannot be confirmed the client reports uncertainty. A lost response, process kill or network failure can leave an inaccessible server grant valid until expiry. Provider logout does not immediately invalidate a signed JWT. No refresh tokens, authorization headers or API replies are persisted by application code.

## Configuration boundary

- Apply migrations through [033](../database/migrations/033_owner_report.sql). Follow [staff issuer setup](../backend/README.md#staff-sign-in-and-branch-selection). Enable FV_STAFF_DESKTOP=1 on the backend for the four access routes from the bundled HTTPS origin. CORS does not confer permissions. Server membership is authoritative.
- The [build wrapper](tools/desktop.mjs) reads VITE_FV_API and VITE_FV_IDENTITY as separate trusted HTTPS origins, without a path or trailing slash. VITE_FV_PUBLISHABLE must be a public Supabase publishable key. These are public build values only. Never use a service key or a backend secret. The identity origin must match the trusted issuer before its /auth/v1 suffix. No configured origin means a setup-required screen.
- On a prepared Windows build host, npm run desktop would build an unbundled binary with explicit network destinations. The shell grants no file, shell or credential-store plugin. This pilot depends on a WebView with modern fetch support. Verify native navigation, credentials, content policy, lock/resume, revocation, installer and update signing before deployment. No customer device or live provider was used.
- [Outfit pair reviews](../backend/OUTFITS.md) add two optional staff routes for owners and catalogue editors. Set VITE_FV_OUTFIT_REVIEWS=1 at build time only with all three backend switches enabled. Use both exact codes, check the two editions, then publish. Recheck after a conflict or network failure. Test with `python -B test/loopback.py` in this directory against disposable records.
- Rollback disables the optional desktop origin flag and withdraws the client. Previously issued credentials require explicit revocation or expiry. Existing phone and shopper contracts are separate.
