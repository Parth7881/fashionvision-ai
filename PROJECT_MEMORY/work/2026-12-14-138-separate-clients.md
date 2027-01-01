# 138 · Mobile app and store software

14 December 2026 · Owner confirmed the existing [product and access decisions](../DECISIONS.md). The [Android app](../../architecture/02-android.md) and [Windows store software](../../architecture/03-windows.md) are separate installations. Android Page 9 connects the store phone. Windows S01 signs staff into the management software. The same staff identity can link both to one store through the backend. Each installation gets its own permissions and session. The Windows program can be closed while the phone uses the backend.

Checked the [register](../REPOSITORIES.md) and the [Impeccable locked Home checklist](../../tools/design/IMPECCABLE.md). No new design or implementation change. Actual enrolment and live login remain pending.

## TUMHARA KAAM

Abhi mobile Home ka design continue karo. Windows software ka design alag rahega.
