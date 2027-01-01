# 13 December 2026 · 126 · Independent implementation choice and final verification

The owner asked for Claude to choose a solution with the appropriate resources and for Codex to confirm the result. See the [reusable workflow](../AI_WORKFLOW.md#source-and-decision-handoff), the [exact source packet](126-source-brief.txt) and [Claude's response](126-source-decision.txt).

## What Claude received

The isolated request included the project goal, capture constraints, failing synthetic examples, Python excerpts, tests and selected public findings from the [G3 research](2026-12-13-124-depth.md#research-and-repository-use). It covered OpenCV, MediaPipe, raw depth, Made With ML evaluation, ss-sizer and the scope of REA. It excluded personal photos, private chat history, credentials and unrelated repositories. Tools and persistence were disabled for this call. Claude proposed code from supplied material. Codex ran the checks locally.

## Coordinator decisions

- Accepted separate replay fields for the tape and measured standing line. Both are null for incomplete pairs. The operator inputs do not establish depth. The [command](../../measurement/__main__.py) always disables sizing. See the [output fields](../../measurement/README.md#depth-checks-in-experimental-replay).
- Accepted invalidating a captured front on a subsequent depth failure. A change in survey also invalidates the pair, including identical projected geometry. Tested reacquisition. Dropped the proposed Python object address identifier because it would not give a stable pair identity.
- Claude asked whether other clients depend on an exact event list. Checked the local API implementation, OpenAPI file, catalogue rules and Python consumers. Found no Android or backend dependency on the new event strings. Preserve existing successful events and verify dispatch when Android is implemented.
- Kept the cropped-foot false acceptance as an explicit limitation. Next investigate independent contact or depth evidence and SDK diagnostics with non-personal fixtures before a supervised trial. No human sizing, device benchmark or release approved.

## Evidence

The final measurement suite passed 44 tests in 7.882 seconds. Ruff checks passed and all six changed Python files passed the formatter check. Pip found no broken requirements. The repository register verified 46 unique rows offline. MediaPipe logged a failed Clearcut connection. The print fixture reported font warnings. No personal images used in this verification.

The third isolated Claude Opus 5 call reported USD 0.2688225 in 116.230 seconds. It followed [request 125](2026-12-13-125-budget.md). All three calls in this work total USD 0.49933925. If [request 103](2026-12-13-103-claude-fit-review.md) also remains unreconciled, carry USD 0.53648675 in combined estimated costs. These figures are CLI reports. No balance queried.

## TUMHARA KAAM

Continue mobile UI. No retake, personal photo, installation or new input requested.
