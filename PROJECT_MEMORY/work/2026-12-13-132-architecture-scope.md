# 13 December 2026 · 132 · Architecture timing

The owner asked why implementation has started and when the remaining architecture should be designed. This is a status clarification. No change to the product scope, client order or active experiment.

The [system plan](../../ARCHITECTURE.md) describes three clients, one backend, the database and a single-use QR handoff. The [first API](../../backend/README.md#client-map) already covers a small local flow. A staff stock receipt changes the catalogue the store phone can query. [Local tests](../../backend/TEST_RESULTS.md) use synthetic sessions. The [G3 experiment](2026-12-13-131-station.md) explores whether the phone should stop before counting down. It does not establish human measurement accuracy.

## Proposed design sequence

Before integrating the Android client, map each of its nine pages to events, data, API calls, permissions, failure handling and cleanup. Include the stock changes the Windows client can make and the exact handoff the website consumes. Walk through a fitting where the camera cannot measure reliably, the last item sells and a QR claim expires. Record each missing contract and who owns recovery. Keep manual entry available and leave unsupported measurements unknown. Visual styling and device accuracy trials can proceed separately.

Detail the Windows import, review, publishing and sales flow before its client build. Detail the website claim, verification, private result, deletion and recovery flow before its client build. Cross-client contracts belong in the first pass. The [status table](../PROGRESS.md#architecture-checkpoint) remains open for all three. Codex owns the proposed architecture pass.

Reviewed the [register](../REPOSITORIES.md) and existing local implementation records. No new repository, code, test run, model call or device trial was required for this clarification.

## TUMHARA KAAM

Mobile UI continue karo. Architecture ke liye abhi koi extra input nahi chahiye.
