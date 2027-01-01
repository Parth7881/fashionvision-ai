# 342 · 18 December 2026 · Part 2 session 15 · Display aur measurement pairing

Codex GPT-6. Same G3 scope. Repository register, G3 lookup, tool choices, milestones, measurement guide aur Impeccable Operate notes check kiye. [OpenCV calibration example](https://github.com/opencv/opencv/blob/4.12.0/samples/python/calibrate.py) mein actual square pitch input hai. [Agisoft scale bars](https://agisoft.freshdesk.com/support/solutions/articles/31000162602) aur [NIST traceability](https://www.nist.gov/metrology/metrological-traceability) se reference aur uske error ka evidence alag rakha. Ek hi ruler ka common bias repeat readings mein reh sakta hai. [MDN screen density](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio), [pinch zoom](https://developer.mozilla.org/en-US/docs/Web/API/VisualViewport/scale) aur [fullscreen events](https://developer.mozilla.org/en-US/docs/Web/API/Document/fullscreenchange_event) guide reset ke liye use kiye. Koi naya repo nahi. Register mein 61 entries verify hui.

## Laptop aur guide

Sandbox mein CIM access blocked tha. Approved read-only Windows query se ek active screen mili. [Preferred mode](https://learn.microsoft.com/en-us/windows/win32/wmicoreprov/wmimonitorlistedsupportedsourcemodes) aur current resolution 1920×1080 match hue. [VideoModeDescriptor](https://learn.microsoft.com/en-us/windows/win32/wmicoreprov/videomodedescriptor) ne 344×193 mm report kiya. Serial, phone images aur credentials record nahi kiye. Ye values nominal hain. Native rendering mein 98 px cell par W 158.025 aur D 172.506 mm estimate hue. [Windowed example](2026-12-18-335-dot-position.md) ke 86 px par W 138.675 aur D 151.383 mm. Size change se 152 mm explain ho sakta hai. Purane run ki exact state unknown hai. [Original 1.33% discrepancy](2026-12-18-341-guide-readings.md) unchanged hai.

[Guide](../../mobile/android/stationprobe/gridprobe/target.html#guide) mein square pitch aur random run code add kiya. D/W/C toggle par same code rehta hai. Resize, zoom ya exit par invalidate hota hai. [Review](../../measurement/display_check.py) code, independent reference, dono instruments ke alag error bounds aur drift check karta hai. Operator ko tags aur inputs verify karne honge. Camera ke saath automatic binding nahi hai. Old compare sensitivity ke liye rakha hai. Panel estimates se pass generate nahi hota.

## Tests

Pehle Chrome test mein pinch zoom ke beech restart par race mili. Zoom active hone par restart disable kiya. [Playwright](../../mobile/android/stationprobe/gridprobe/test_target.cjs) 4/4 offline contexts pass hue. Pinch scale simulation thi. Clean camera canvas same tha. Alag OpenCV check mein chaaron patterns par 64 corners aur expected dot alignment mile. D/W guide ko complete pattern nahi maana. Chhota viewport visually review kiya. [Regression cases](../../measurement/test_display_check.py) mein different run IDs, pitch mismatch, unknown accuracy, shared ruler, unstable width aur non-square pitch cover hue.

Measurement suite 45.533 s mein 303 pass, 2 optional skip. Chrome ke saath 307/307 executed pass (100%), 307/309 planned (99.35%). Ruff clean. Koi paid inference, APK installation, live camera run, human trial ya deployment nahi hua.

## TUMHARA KAAM

Abhi same ruler se koi retake nahi. [Instrument status](2026-12-18-343-scale-hold.md) dekho.
