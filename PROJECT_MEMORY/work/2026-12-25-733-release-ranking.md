# 733 · Linux startup and staff outfit decisions · 25 December 2026

Project session 88, Part 4 session 3. Finished the remaining local Part 3 P7 startup check before continuing Part 4. Count the session once. [Board](../SESSION_BOARD.html) · [Landscape](../s4-prod-03-board.png) · [Staff view](../../output/capture/staff-pairing.png)

## TUMHARA KAAM

No action. Keep all live work deferred under [705](2026-12-25-705-live-hold.md). No credentials, customer media, real stock or measurements required.

## Decisions and sources

- Rechecked milestones, repository register, G5 references, the tool guide, Impeccable for staff UI, and [710](2026-12-25-710-outfits.md). Codex authored and reviewed the changes under 243–244. No Claude call. GPT-6 with high reasoning recommended for future authorization and concurrency reviews. No account settings changed.
- [Docker Desktop](https://docs.docker.com/reference/cli/docker/desktop/start/), [build guidance](https://docs.docker.com/build/building/best-practices/) and [FastAPI repository](https://github.com/fastapi/fastapi/blob/master/docs/en/docs/deployment/docker.md) informed the digest pin and local startup test. Testing the tar alone misses broken imports, health checks and missing web files. Used the existing isolated build input. Only public reference queries and official base images were needed. No push.
- [Shopify complementary products](https://shopify.dev/docs/storefronts/themes/product-merchandising/recommendations/complementary-products) informed the staff selection workflow. [Type-aware compatibility](https://github.com/mvasil/fashion-compatibility) remains study-only. Without held-out branch choices a learned ranking has no demonstrated advantage. Preserve deterministic comparisons, local decisions, stock and sizing authority. A colour preference cannot override an exclusion. No model, weights or inference charges added.
- [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html) inform the store lock and edition and membership recheck. A last-write-wins update loses the other editor's decision. Test two writers from the same version and require only one change to commit. [CTE materialization](https://www.postgresql.org/docs/current/queries-with.html) informed the scoped chart query after the large catalogue failure. Retain existing timeout, visibility rules and a single statement snapshot.
- Local browser, synthetic Windows PostgreSQL and isolated Docker only. No production issuer, external AI provider, store network, release keys or live database access. No new repository adoption or website scraping.

## P7 · Reproducible verification

Docker Desktop was stopped. Started it locally, left it running, and used desktop-linux with Linux amd64. The [previous input](2026-12-25-732-release.md) archive hash was 1b356aaf792dd760e7e75a0aefd6b038dc578c11bf23ec0c2e62291c963332a3. It built and started through migration 026. The [Dockerfile](../../backend/Dockerfile.try-on) now pins the default Python 3.12 slim bookworm base. The [smoke test](../../backend/test_linux_release.py) pins PostgreSQL 17 and runs the matching migrations from the local checkout.

Final 63-file build input tmp/p7-733-final.tar SHA-256 ec2655dc2b6946e58ddb1d0a5c129e91820be97300ec90e5dd46df95259cbc94. Local image fv-try-local:733-final ID sha256:03f3e80d56040b338ed53f20cedfa0e2a1d0f7f7ef98b4c905804ddfba26a498. Built without network access for build steps. Temporary database in memory through 027. API non-root, read-only, no capabilities, shared isolated loopback, no published ports. Health, no-store, static asset hashes, invalid claim 409, protected endpoints 401 and allowed desktop preflight passed. Temporary containers stopped with automatic removal. Images remain local. [Runbook](../../backend/RELEASE_TRY_ON.md).

## Part 4 · Production engineering

- [Migration 027](../../database/migrations/027_outfit_staff.sql), [staff API](../../backend/fashion_api/pairings.py), [staff UI](../../staff/src/pairReview.tsx) and [configuration](../../backend/OUTFITS.md). Explicit feature flags. Two exact codes return at most 40 eligible combinations before rejection. This is a guard against ambiguous results. Publish exact revisions with a string version. Session determines branch and reviewer. A cashier, foreign edition, stale decision, or forged reviewer must fail.
- [Service tests](../../backend/test_outfit_service.py). With 2,002 synthetic editions and 2,001 stocked, the old catalogue read hit the 8 s statement limit and returned 503. EXPLAIN showed a nested left join to the reviewed chart path. [Read the scoped chart view once](../../backend/fashion_api/fittings.py). A timed repeat measured 0.47 s for that query and 764.1 ms for one in-process rank request. Display fetched separately. Ten two-piece looks returned, no sold-out variant or excluded pair, no invented size for unconfirmed fits. This fixture has sparse chart coverage. No percentile, accuracy or sustained throughput claim.
- TypeScript, Vite and the [browser journey](../../staff/test/loopback.py) ran locally. An owner saved an exclusion, the test checked the actor in PostgreSQL and cashier controls remained hidden. Browser storage stayed empty. The signed native Windows package remains untested. Default API has 34 paths, [staff plus outfits](../../backend/openapi-staff-outfits.json) has 38.
 
## Recorded checks

195 passing local test executions across ten suites, counting each suite once. Outfit service 15, desktop API 4, ranking store 5, rules 14, database 21, baseline API 94, packaging 4, architecture 24, desktop session 13 and browser journey 1. The full service suite's volume run measured 941.8 ms for ranking. Both timings exclude subsequent display. No real-world success rate follows from this count. TypeScript, Vite, Ruff, the contract check (34 operations and 23 pages), offline repository validation (66 entries), board links and nine controls checked separately. The browser board was rendered and checked after correcting a repeated navigation card. Node session checks ran outside the sandbox after Windows denied its process pipe.

## Handoff

Two Part 4 checks remain, target-store integration under sustained representative load and 4.04 held-out shopper comparison. Part 3 P6 remains held. P7 release still requires scanning and SBOM, signed immutable artifacts, site alert tests, monitored rollout and recovery verification. Part 2 hardware and four field checks remain. Zero deployments. Codex next owns [5.02](2026-12-25-712-desktop.md), first owner and branch setup, invitation and recovery checks. No reliable release session count.
