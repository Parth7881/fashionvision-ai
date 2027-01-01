# 13 December 2026 · 123 · Human measurement readiness

The owner stopped the wall retakes and asked about people. Keep the [manual trial status](2026-12-13-121-strip-check.md). No human photo or action requested.

## What exists

The [local replay](../../measurement/__main__.py) expects printed ArUco references. The coloured tabs were manually analysed. The [capture code](../../measurement/capture.py) checks front and side posture and estimates floor to visible crown for a successful pair. The [integration tests](../../measurement/test_run.py) use real inference on a public example and synthetic poses for successful pairs. No human accuracy result, live phone integration, garment shoulder width, circumference or inseam output was established.

Consulted the [G3 register](../REPOSITORIES.md), [Google Pose Landmarker documentation](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker) and [OpenCV projection explanation](https://docs.opencv.org/4.x/d9/d0c/group__calib3d.html). Used the landmark and mask distinction and the ideal projection ratio. Reused [Made With ML evaluation practices](https://github.com/GokuMohandas/Made-With-ML/blob/main/madewithml/evaluate.py) to retain both accepted errors and rejections.

## Synthetic depth check

Used [test poses](../../measurement/test_capture.py) with a wall reference at 204 cm, a 74 cm lens height and 2 pixels/cm on the wall. For a flat figure moved forward by g cm, project the points and mask about (120, 232) with scale 204 / (204 − g). The [station](../../measurement/station.py) reference stays fixed. These are ideal projected fixtures. A real body has multiple depths. No fitted phone model, real person or measured wall angle was used.

| Forward gap | Flat 40 cm width estimate | 170 cm figure outcome |
| --- | --- | --- |
| 0 cm | 40.00 cm | Accepted at 170.0 cm |
| 5 cm | 41.01 cm | Accepted at 172.5 cm |
| 10 cm | 42.06 cm | Accepted at 175.0 cm |
| 15 cm | 43.17 cm | Rejected by floor check |

All 26 existing measurement tests passed. The new probe above ran separately and exposed an accepted error. The SDK again logged a failed Clearcut call on test data. No personal media was supplied for this test. No app changes or paid calls. Device latency, field error and generalization remain unknown.

Next engineering step is to test scale references at the standing line, off-line rejection and abstention for uncertain depth. Review SDK handling before personal data. Test real height with independent measurements before separate shoulder and circumference evaluations. Keep manual waist and fit inputs available.

## TUMHARA KAAM

No retake or body image needed. Later, help with a supervised height comparison once the reference and data path have been checked.

## Local probe

Run with the measurement environment from the project root.

```python
import numpy as np,cv2
from measurement.test_capture import sample, SCALE
from measurement.capture import inspect_pose, Session
from measurement.station import measure_target, Retry,TARGET
for offset in [0,5,10,15]:
    ratio=204/(204-offset)
    points=np.array([[0.,0.],[80.,0.],[80.,60.],[0.,60.]])*ratio
    width,_=measure_target(dict(zip(TARGET,points)),SCALE)
    s=Session()
    try:
        for side in [False,True]:
            pts,mask=sample(side)
            for lm in pts:
                lm.x=.5+ratio*(lm.x-.5)
                lm.y=.58+ratio*(lm.y-.58)
            m=np.array([[ratio,0,120*(1-ratio)],[0,ratio,232*(1-ratio)]])
            obs=inspect_pose([pts],cv2.warpAffine(mask,m,(240,400),flags=cv2.INTER_NEAREST),SCALE)
            for step in (range(47,66) if side else range(47)):
                signal=s.advance(100*step,obs)
        status=(signal,s.height_cm)
    except Retry as r:
        status=str(r)
    print('synthetic gap',offset,'cm, 40 cm flat width returned',round(width,2),'cm, 170 cm pose result',status)
```
