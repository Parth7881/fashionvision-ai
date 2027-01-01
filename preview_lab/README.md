# Part 3 · Local preview experiment

[Production design](../architecture/production/ADDENDUM.md) · [Work note](../PROJECT_MEMORY/work/2026-12-25-701-preview.md)

Run from the project root using the existing measurement environment (Python 3.10 and Pillow 12.3.0 in the recorded run).

~~~powershell
& .\measurement\.venv\Scripts\python.exe -B -m unittest discover -s preview_lab -v
~~~

The tests build two fixed, pre-ranked shirt illustrations and a geometric mannequin in memory. One temporary SQLite file represents one synthetic visit in a store. No camera, network, weights, provider payments, app integration or customer data are involved.

- Processing consent permits an automatic first look. Store display requires separate permission. The second look requires a tap with display enabled. Private browser actions and multi-store authorization are outside this experiment.
- A simulated clock gives a grant 120 seconds and each job at most 30 seconds. These are test values. Each transaction checks expiry. Withdrawal invalidates issued tickets and clears saved result digests. The experiment does not test erasure of external media or already displayed pixels.
- One outstanding job per visit is allowed in the lab. A replay returns the original ticket even while busy. A persisted intent can be dispatched once. Unknown outcomes can be reconciled locally from a deterministic fixture. Expired, altered and late responses cannot be displayed. A real provider still needs reconciliation, cost tracking and expiry cleanup.
- The colour test compares four corresponding patches. An independent check against the expected drawing catches a missing print even at zero patch difference. Exact byte comparison is specific to deterministic images. A real model needs different structure checks and blinded human evaluation.

**Result** · 21 simulation tests, 8 [offline model comparison checks](MODEL_REVIEW.md) and 12 [garment checks](GARMENTS.md) passed. A displayed preview cannot establish measurements, fit or stock availability. External try-on provider quality has not been measured.
