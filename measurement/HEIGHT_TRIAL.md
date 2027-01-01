# Independent height comparison · draft protocol

Use synthetic fixtures now. Human capture is on hold. The camera station experiment checks a scene only. It cannot produce a body measurement. The [local replay](README.md#local-video-replay-for-engineering) is still restricted to approved public or synthetic material.

## Before a physical trial

1. Review the actual device, capture build, data flow, metrics, retention, deletion and consent. Confirm who can clear the trial and what happens on cancellation. Use a separately reviewed build for any human trial. A grant of camera permission by the operator does not express shopper consent.
2. Freeze the camera mount, focal settings, lighting conditions, processor version and thresholds before evaluation. Recheck after any change. The projection assumes rectified frames, level optical axis and level floor. Check independent distances from the lens to the reference and standing line. Do not tune the standing distance to produce a known height.
3. Define error and coverage targets for the intended use before collecting results. Keep people used for calibration out of held-out evaluation. Assign local opaque trial numbers only. Plan the same number of attempts per condition. Count retries, failed captures and missing predictions. Record why they failed outside the numerical score. Do not replace a failed attempt with a success.
4. Use an independent fixed vertical height reference with an adjustable headpiece. Check posture, shoes, hair, level head and heels with a trained operator. Repeat independently and resolve inconsistent readings before scoring. The [NHANES standing-height procedure](https://wwwn.cdc.gov/nchs/data/nhanes/public/2021/manuals/2021-Anthropometry-Procedures-Manual-508.pdf#page=34) informs the reference setup. It does not certify a camera or establish a clothing tolerance.

## Scoring synthetic fixtures

For a planned multi-site comparison use [paired review](paired_review.py) and run
`& '.\measurement\.venv\Scripts\python.exe' -B -m unittest measurement.test_paired_review -v`.
Freeze a `Plan` before generating any results. Give it a tuple of held-out subject numbers, a tuple of exact [girth sites](girth_study.py) and a repeat count. Every repeat schedules normal light then dim light, with consecutive attempt numbers starting at 1 per subject. Pass the plan, the height list below and the list of girth attempts to `evaluate`. Do not derive the plan from returned predictions. Use a separate calibration cohort. The caller must preserve assignment and lighting across streams.

The scheduled count includes a missing record even if no result exists for that subject. A submitted null is a refusal. Height error uses available heights only. Joint completeness requires a height and every planned site for the same visit. The tolerance count concerns girths only and stays unset without a reference bound. A poor height can coexist with correct girths. No statistic enables a size or represents a garment trial. The original individual scorers still report on submitted records only.

From the project root send one JSON array through standard input to `& '.\measurement\.venv\Scripts\python.exe' -m measurement.height_review`. The [scorer](height_review.py) expects exactly these fields per attempt.

| Fields | Input |
| --- | --- |
| subject, attempt | Positive integers. Each pair occurs once. Use a fresh attempt number even when lighting changes. |
| split, lighting | Either calibration or heldout, and either normal or dim. Keep each subject in one split. Include at least one heldout attempt. |
| reference_cm, height_cm | A positive finite reference fixed per subject and a positive finite prediction or null for a refusal. |
| reference_source, prediction_source | Exactly `independent_stadiometer` and `surveyed_standing_line`, respectively. |

The height reference comes from an independent instrument in the proposed protocol. The standing line determines model depth only. These labels cannot prove provenance. Simulated inputs only test the arithmetic. The scorer rejects the entire batch on invalid input. It summarises heldout rows overall and by lighting, including refusals, subjects with no accepted result, coverage, bias, mean absolute error and maximum absolute error. Errors use accepted results only. There is no automatic pass threshold. Keep even aggregate reports local because small groups can reveal individual values.

## Interpreting the result

Keep the reference hidden from inference and the operator selecting frames. A model given the person's height cannot enter a height comparison. Visible crown height is sensitive to hair, footwear, posture, occlusion and incorrect floor contact. A signed bias near zero can conceal opposite errors. Review absolute errors, extremes, individual repeatability, refusal rates and lighting separately. Report both attempt-level and equally weighted participant errors alongside the number of people with no accepted result. A small supervised sample is a feasibility check. A fresh group must confirm changed thresholds.

Use [NIST reference-bias guidance](https://www.itl.nist.gov/div898/handbook/mpc/section4/mpc45.htm) and the [evaluation-by-slice reference](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py). Validate waist, shoulder and other dimensions independently. Test actual garments by brand and style before a sizing decision. Leave manual entry available throughout.
