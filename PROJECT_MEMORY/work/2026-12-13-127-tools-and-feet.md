# 13 December 2026 · 127 · Tool selection and foot visibility

The owner asked for AI, plugin, repository and skill research first, followed by practical use. [Tool choices and official references](../TOOL_CHOICES.md) cover G1–G8. No additional AI subscription was needed. Reviewed 46 local entries for relevance. Six new README records bring the [source index](../repositories.json) to 52 unique entries. We used the GitHub plugin for public material. Installed Hypothesis 6.168.5 and three [pinned test dependencies](../../measurement/requirements-test.txt) inside the existing measurement virtual environment. No global tools, purchases, customer media, paid AI calls, account checks or deployments.

## What changed

The earlier experiment used simulated heels but left the two front foot landmarks at the middle of the image. That hid a potential cross-check. Verified indices 29–32 against [MediaPipe source](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/python/solutions/pose.py) and the local Tasks implementation. Added plausible coordinates to the [synthetic fixture](../../measurement/test_capture.py) and kept the original invalid input as a regression case.

The [capture check](../../measurement/capture.py) now needs one visible ankle with its heel and forefoot below it. Any visible heel or foot index more than one projected centimetre below the connected silhouette causes a retry. These provisional checks use the same model as the silhouette. They add evidence of inconsistency but cannot establish physical contact.

Applied the [nWave testing reference](https://github.com/nWave-ai/nWave/blob/main/nWave/skills/nw-property-based-testing/SKILL.md) to isolate one rule and retain a replay check. [Hypothesis](https://github.com/HypothesisWorks/hypothesis) reduced the failure to one visible front foot point 3 px below the silhouette at 2 px/cm. Three other initial cases failed, including a replay that returned success. A fifth failure reproduced the original placeholder case before adding the ankle check. [Generated tests](../../measurement/test_properties.py) also compare surveyed geometry against OpenCV projectPoints across ideal camera inputs. This calculation uses known geometry, not sensor readings. [The replay test](../../measurement/test_run.py) additionally checks that a contradiction withholds both heights.

## Measured results

Following the Made With ML skill, compare cases separately to a held-out 170 cm reference. Each row uses eight forward offsets in cm, 0, 1, 2, 3, 4, 5, 10 and 15. Each offset uses a front and side inspection with the same conditions. Results agreed across views. These are selected synthetic conditions, not real customer rates.

| Case | Before retries / 8 | After retries / 8 | After at 5 cm forward |
| --- | ---: | ---: | --- |
| Correct independent distance | 0 | 0 | 170.1 cm |
| Tape plane, full mask | 4 | 4 | Retry |
| Mask cut at tape floor, visible foot points | 2 | 3 | Retry, previously 172.5 cm |
| Same cut, foot points biased upward 3 px | 2 | 2 | 172.5 cm, error +2.5 cm |
| Same cut, both forefeet hidden | 2 | 8 | Retry even for aligned input |

Even with clear foot points a crop at 4 cm forward can return 172.0 cm. The stricter rule increases retries for occlusion. Verify rejection rates on the actual station before considering default mobile thresholds. Height remains diagnostic. Depth verification, circumference and automatic sizing remain off.

Final Windows run passed 50/50 measurement tests in 8.664 seconds. Pip dependency check, Ruff lint and formatting checks passed. A local 500-call synthetic inspection after 20 warmups took 0.407 ms p50 and 0.730 ms p95. This excludes camera, inference, decoding and mobile processing. No speedup claim. The public model fixture produced a failed Clearcut connection warning and the print fixture produced font warnings. No personal media used or inspected. See [setup](../../measurement/README.md#reproduce-the-checks).

## Reproduce the comparison

Use PowerShell at the project root for the current result. The before column used the same improved fixture before changing the capture rule.

```powershell
@'
from measurement.test_capture import projected_sample,SCALE
from measurement.capture import inspect_pose
from measurement.depth import Survey
from measurement.station import Retry
from time import perf_counter_ns
import numpy as np
for case in ('correct-line','full-unsurveyed','cropped','cropped-biased','cropped-missing'):
    rows=[]
    for gap in (0,1,2,3,4,5,10,15):
        vals=[]
        for side in (False,True):
            p,m=projected_sample(gap,side)
            if case.startswith('cropped'):
                m[381:]=0
                for idx in (31,32):
                    if case=='cropped-biased':p[idx].y-=3/400
                    if case=='cropped-missing':p[idx].visibility=0
            try:
                o=inspect_pose([p],m,SCALE,survey=Survey(74,204,204-gap) if case=='correct-line' else None)
                vals.append(str(round(o.height_cm,1)))
            except Retry as e: vals.append(str(e))
        assert vals[0]==vals[1],vals
        rows.append(vals[0])
    print(case, *rows)
p,m=projected_sample(10)
s=Survey(74,204,194)
t=[]
for _ in range(520):
    a=perf_counter_ns()
    inspect_pose([p],m,SCALE,survey=s)
    t.append((perf_counter_ns()-a)/1e6)
print('p50/95', np.percentile(t[20:],[50,95]))
'@ | & '.\measurement\.venv\Scripts\python.exe' -
```

## Next engineering task

Codex to compare a separate position cue against the biased negative control and review SDK data handling. The vivo V60e appears on Google's list. Fixed-camera depth freshness and Android integration have not been tested. CameraX remains the plan. Do not start a second camera session.

## TUMHARA KAAM

Continue mobile UI. No new subscription, API key, installation or photo now. A future on-device test requires the actual vivo V60e.
