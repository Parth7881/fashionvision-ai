# Session 25 · Tape divisions and physical planning

Owner reports ten lines per cm. Ten equal intervals would give 1 mm steps. Line width and endpoint placement can contribute extra error.

Consulted the G3 register (61 verified), milestone and tool guides. [OpenCV](https://raw.githubusercontent.com/opencv/opencv/4.12.0/samples/python/calibrate.py) takes square size as an input. [Agisoft](https://agisoft.freshdesk.com/support/solutions/articles/31000162602) separates control and check bars. [ISPRS](https://isprs-archives.copernicus.org/articles/XLI-B5/107/2016/) evaluates known lengths and repeatability. [NIST](https://www.nist.gov/pml/sensor-science/dimensional-metrology/metal-tapes) explains tension dependence. Reviewed the [Indian steel tape table](https://megweights.gov.in/acts/Legal-Metrology-General-Rules-2011.pdf#page=57) by indexed extract. Direct PDF search failed. Used public web sources, no private uploads or new repositories. The allowances model one conditional scenario, with no conformity claim.

[New offline screen](../../measurement/reference_screen.py) keeps table agreement separate from calibration. A missing-module test failed before implementation. Four [tests](../../measurement/test_reference_screen.py) passed covering both endpoint allowances, shared bias, drift, wrong units, unknown tools and length rounding. Ruff clean. Under the half-division assumption each absolute floor mark at 1300 or 1700 mm has 1.4 + 1.0 mm conditional allowance rounded up to 3 mm. At a full division per end it rounds to 4 mm. Placement and survey conditions remain unknown.

Checked 124 artificial top offsets (0–30 mm, two target classes, two bounds) through [station audit](../../measurement/station_audit.py). First expectation used span only and missed the absolute top check. Correcting the independent expectation for both criteria, all agreed. With 3 mm per endpoint and no drift, 0–14 mm offsets fit the 20 mm diagnostic band, 15–23 are uncertain and 24+ outside. With 4 mm the boundaries are 12 and 25. These are conditional diagnostic limits only. The 10 mm girth goal remains independent.

The existing two-distance planner found no admissible ratio for nominal 158/174 or 280/280 mm at hypothetical independent ±2 or ±3 mm bounds each. At 800/800 mm both were feasible with zero drift. This is why a longer physical baseline is preferable to repeating the laptop test. Actual alignment, independent references and camera measurements are still required.

Measurement suite including optional MediaPipe fixtures 350/350 in 43.236 s. No new camera use, participant data, paid API calls or deployment. Codex GPT-6, High recommended. Keep this as session 25 while waiting for observations.

## TUMHARA KAAM

Use the [table check](2026-12-18-376-reference-check.md) only. No laptop measurement, camera or person.
