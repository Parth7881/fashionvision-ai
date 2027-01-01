# 711 · Final verification of Part 4.02–03 · 25 December 2026

[Same session 79](2026-12-25-710-outfits.md) · [Landscape](../s4-03-board.png) · [Pilot runbook](../../backend/OUTFITS.md)

## TUMHARA KAAM

Nothing now. Keep all live checks deferred. Next local work for Codex is 5.01, Windows staff access and branch selection.

## Local evidence

G5 verification used the [same reviewed sources and test boundaries](2026-12-25-710-outfits.md#resource-review). Count each test once by suite, excluding repeated runs and static checks.

| Suite | Passed |
| --- | ---: |
| [Ranking rules](../../backend/test_outfit_ranking.py) | 14 |
| [Fixed media replay](../../backend/test_ranking_media.py) | 6 |
| [Store parity](../../backend/test_ranking_store.py) | 5 |
| [Policy and integration](../../backend/test_outfit_service.py) | 10 |
| [Database](../../database/test_database.py) | 21 |
| [Existing API](../../backend/test_api.py) | 94 |
| [Mock preview service](../../backend/test_preview_service.py) | 13 |
| [Flutter tests](../../mobile/test/) | 158 |
| [Dart to FastAPI and synthetic camera replay](../../mobile/tool/test_loopback.py) | 2 |
| **Total** | **323** |

- A legacy regression showed that removing the original label on a retired edition changed both saved and device records. Scoped suppression of unavailable label advice to the new outfit path. Retained original legacy label and unavailable marker. Full API suite passed after correction.
- The first camera replay lacked JAVA_HOME. The documented local JDK resolved it. Two replay checks passed in 21.47 seconds on the final run, including generated inputs and the simulated preview. No field accuracy conclusion.
- One repeat PostgreSQL run timed out opening local connections and failed its shutdown. Verified and stopped the specific orphan test server on loopback port 65305. Repeated the suites sequentially against fresh disposable databases. Database 21/21 in 14.41 seconds and outfit 10/10 in 18.62 seconds. Root cause of the transient timeout was not isolated.
- Flutter analysis and Ruff passed. Default API export has 32 paths and optional outfit export 34. Repository index verifies 66 entries. No new deployment, live camera or live providers. One deferred Part 4 group remains, 4.04 shopper evaluation.
