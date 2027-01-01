# 13 December 2026 · 129 · Shadow checks and local save audit

The owner asked to begin the next G3 task, then identify where the project is saved and check what is missing. Reproduced the previous nine synthetic comparisons before the archive audit. G3 remains experimental.

## Storage receipt

The [project root](../../) is `C:\Users\Dhruv\Desktop\fashionvision.ai`. See the [folder map](../README.md#where-everything-is-saved). An initial size scan found approximately 593 MB including Python environments, models, temporary files and development examples. Checked six Python files in the FastAPI package, four SQL migrations, the measurement code, tests, guides, catalogue and prior output. This checks file presence. It is not an audit of every past revision or a database restore.

At 21:23:02 IST the [private text export](../private/chat-01a25fbb-7c09-7471-b485-ed030a76c721.txt) matched all 470 eligible, cleaned text records of this local thread in order. The comparison used the [exporter's filters](../save_chat.py). Only counts and checks were reported. There were 127 user entries, 228 progress messages, 113 earlier final replies and two project-instruction injections counted by the exporter as user messages. The latter have IDs 097 and 106. They are retained for stable numbering. The 46 dated notes from entry 082 through 129 cover the 46 user requests in that range, including this note. The earlier 81 entries predate the separate-note convention.

The local chat contained 36 image input parts. Their original image bytes are excluded from the text export. Names may appear. Some assets exist separately, but individual attachment completeness is unverified. Tool records, automated events and masked private values are outside the text comparison. This turn's final answer can be picked up only on a later refresh. There is one archived chat file here. Other conversations and future replies are outside this snapshot. No continuous recording or independent backup was verified. The project root is not a Git working tree. No files were uploaded as a backup.

## Experiment

The [OpenCV 4.12 shadow implementation](https://github.com/opencv/opencv/blob/4.12.0/modules/video/src/bgfg_gaussmix2.cpp) informed the brightness comparison. The [shadow detection survey](https://www.sciencedirect.com/science/article/pii/S0031320311004043) informed separating colour and texture cues. This is a small local patch test, not a trained background model. Used the Made With ML evaluation approach to separate cases and Hypothesis to vary dimming and noise. No new repository or paid AI call.

The [pixel check](../../measurement/floor_pixels.py) fits one brightness gain per continuing run using the empty and current BGR patches. The experimental limits are 0.25–0.95 gain, residual RMS at most 8 intensity units and spatial standard deviation at least 20 for the empty patch's mean-channel intensity. Bridge only isolated one-pixel holes between strong differences to detect alternating changes. Every possible shadow still causes a retry. The rule cannot authorize a height, placement or garment size. No mobile or backend deployment.

| Synthetic condition | Result |
| --- | --- |
| Unchanged floor with clear contact | No veto, 170 cm in the earlier fixture |
| Featureless dark region | Uncertain, previously labelled extension |
| Textured floor with uniform dimming | Possible shadow, no height returned by replay |
| Pattern hidden by an object at the floor's average intensity | Extension detected |
| Shifted pattern or a second foot hiding the floor | Extension detected |
| Flat surface and colour-matched tip | Missed. Biased model can still output 172.5 cm for 170 cm |

Five initial checks failed before the change. [Pixel tests](../../measurement/test_floor_pixels.py) and [replay tests](../../measurement/test_run.py) now pass. Entire measurement suite passed 63 tests in 14.202 seconds, with no skips. Ruff, pip and the 52-row register checks passed. The earlier nine-condition probe still gives six retries, including the same dark-shadow rejection. No reduction in retry rate claimed. On the synthetic dimmed patch the strip check alone took 0.324 ms p50 and 0.564 ms p95 for 500 runs after 20 warmups. Phone latency, real shadows and accuracy are unknown. Existing Clearcut connection failures and print font warnings remain.

## TUMHARA KAAM

No physical setup change, photos or installations. Continue mobile UI. Codex to compare textured and flat controls under alignment and lighting variations before any physical recommendation.
