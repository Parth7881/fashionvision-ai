# 13 December 2026 · 128 · Shared tools and a fixed-camera experiment

The owner asked for work to continue on G3, with both agents selecting relevant resources and reminders when later evaluations start. [Milestones](../MILESTONES.md) captures four triggers. “Face chain AI” is interpreted as FASHN AI and “Filter MCP” as Flutter/Dart MCP in the context of the previous shortlist. No evaluation of a deferred provider has begun. The project instructions tell both agents to check at transitions. A device-only reminder was verified active on this thread at 10:15 IST daily as a fallback. Its instructions suppress duplicate announcements and end the check after all rows are announced or retired. The pilot reminder is separate.

## Claude and resource use

- [Exact isolated coding brief](128-claude-brief.txt) and [returned proposal](128-claude-answer.txt). The CLI reported Claude Opus 5 and Haiku 4.5 usage, 56.023 seconds and estimated USD 0.13062575. Including the earlier estimates in [request 126](2026-12-13-126-source-handoff.md), carry USD 0.6671125 if all remain unposted. No balance or billing lookup. No task dollar flag.
- Verified that all 52 public repo names and statuses matched the [register](../REPOSITORIES.md) and the output of [the local handoff helper](../repo_for_task.py). The coding brief also distinguishes skills, plugin scope and future tool selection. No credential, private chat, photo or store record was shared. Claude used the supplied evidence. It had no live GitHub, MCP, command or skill access in the isolated session. Its instructions now ask it to use relevant tools directly when enabled for a task and identify missing evidence.
- Codex used GitHub for the OpenCV 4.12 headers and MediaPipe privacy notice, OpenCV for the real local image operations, the Made With ML skill for separate trial groups, and Hypothesis with the [earlier nWave method](2026-12-13-127-tools-and-feet.md) for narrow foot checks. See [OpenCV absolute differences](https://docs.opencv.org/4.x/d2/de8/group__core__array.html) and [connected component statistics](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html).

## Engineering decision

Claude proposed checking continuous changes from inside a silhouette into the apparent floor. Codex accepted the veto-only idea, then changed the implementation. The original draft tracked the largest branch, could classify no visible signal as clean and counted the boundary row in its extension. The [implemented comparison](../../measurement/floor_pixels.py) tracks all overlapping runs, withholds ambiguous inputs and measures only rows below the boundary. It evaluates a narrow strip rather than an entire difference image. [Optional replay instructions](../../measurement/README.md#optional-fixed-camera-floor-experiment).

For this experiment only, require the first frame and three tags, an age up to 30 seconds of clip time, marker displacement at most 1.5 pixels, and stable outer image margins. The intensity cutoffs 18 and 40, minimum width 1.5 projected cm, band from 1 cm above to 3 cm below the mask, and veto over 1 projected cm are provisional. They have no phone-based calibration. Missing evidence cannot enable any sizing or depth flag. Marker movement and lighting checks are coarse. Rotation about the tape, shadows, obstructions and local reflections remain risks. A change is evidence of different pixels, not proof of a step or a body measurement.

## Local QA

The new tests first failed on the missing module and replay flag. [Unit and generated tests](../../measurement/test_floor_pixels.py) cover a smaller second foot, disconnected noise, low contrast, an incomplete strip, marker drift, illumination, age, and discarding a stored front. [Replay tests](../../measurement/test_run.py) run generated MJPG clips through decoding and marker detection with simulated pose outputs. A separate public fixture exercises real pose inference. Both views agreed in these nine paired conditions. The independent reference height is 170 cm.

| Synthetic case | Existing estimate in cm | With empty-frame check |
| --- | ---: | --- |
| Aligned, clear shoes | 170.0 | 170.0 |
| 5 cm forward, cropped mask, biased toes and visible extension | 172.5 | Retry, extension |
| Aligned, separate floor blob | 170.0 | 170.0 |
| Aligned, weak shadow | 170.0 | Retry, uncertain |
| Aligned, strong shadow | 170.0 | Retry, false extension |
| Aligned, low contrast | 170.0 | Retry, uncertain |
| Same 5 cm error, extension blends with floor | 172.5 | 172.5, still wrong |
| Displaced reference marker | 170.0 | Retry, reference |
| Expired reference | 170.0 | Retry, reference |

Six of nine selected cases retried, including five that previously returned 170.0. One of two biased cases remained undetected. These cases are controls, not customer acceptance rates. After 20 warmups, 500 checks at 240 × 400 took 0.329 ms p50 and 0.368 ms p95 for the reference and strip check alone. This excludes marker detection, inference, video decoding, UI and device work. Final run passed 58 tests in 12.262 seconds. No skips. Dependency, lint and format checks passed. Print fixture font warnings remain.

## Data handling and next step

[MediaPipe's privacy notice](https://github.com/google-ai-edge/mediapipe#privacy-notice) describes on-device input processing and separate Google usage and performance metrics. The local SDK again logged failed Clearcut connections during public tests. Their payloads were not inspected. This environment does not establish offline behaviour on Android. Check the chosen mobile build with non-personal inputs, document SDK destinations and the applicable disclosure and consent flow before any supervised human trial. No private footage requested. The next G3 question is whether an independent physical position or depth observation can catch a floor-coloured shoe while distinguishing shadows. Check stale and missing samples as failures. No mobile deployment or body accuracy claim.

## Reproduce the controlled comparison

From the project root after the [test setup](../../measurement/README.md#reproduce-the-checks), run the following PowerShell block.

```powershell
@'
from measurement.test_capture import projected_sample,SCALE
from measurement.capture import inspect_pose
from measurement.floor_pixels import FloorReference
from measurement.station import Retry
from functools import partial
from time import perf_counter_ns
import numpy as np

tags={10:(25,320),11:(25,200),12:(25,80)}
empty=np.full((400,240,3),160,np.uint8)
ref=FloorReference(empty,tags,0)
for case in ('aligned','cropped','detached','weak-shadow','dark-shadow','low-contrast','invisible-tip','camera-shift','stale'):
    results=[]
    for side in (False,True):
        moved = case in ('cropped','invisible-tip')
        pts,m=projected_sample(5 if moved else 0,side)
        if moved:
            m[381:]=0
            for i in (31,32): pts[i].y-=3/400
        im=empty.copy()
        im[300:381,80:102]=10
        im[300:381,144:156]=30
        if moved: im[381:385,144:156]=30 if case=='cropped' else 159
        if case=='detached': im[383:390,144:156]=10
        if case=='weak-shadow': im[381:390,75:105]=140
        if case=='dark-shadow': im[381:390,75:105]=60
        if case=='low-contrast': im[300:381,70:170]=151
        markers={**tags,11:(29,200)} if case=='camera-shift' else tags
        first=inspect_pose([pts],m,SCALE)
        f=partial(ref.check,im,markers,31000 if case=='stale' else 200)
        try: results.append(inspect_pose([pts],m,SCALE,floor_check=f).height_cm)
        except Retry as exc:results.append(str(exc))
    print(case,first.height_cm,results)
im=empty.copy()
im[300:381,80:102]=10
im[300:381,144:156]=30
timings=[]
for i in range(520):
    start=perf_counter_ns()
    ref.check(im,tags,100+i,70,380,101,2)
    timings.append((perf_counter_ns()-start)/1e6)
print('pixel check p50 p95 ms',np.percentile(timings[20:],[50,95]))
'@ | & '.\measurement\.venv\Scripts\python.exe' -
```

## TUMHARA KAAM

Continue mobile UI. No retake, physical setup change, new service, credentials or purchase needed now.
