# 13 December 2026 · 107 · Why the two sheets are different

The owner asked for an explanation before starting the physical trial. The [visual guide](../../measurement/G3-guide.pdf) is for reading on screen. The [two original A4 pages](../../measurement/G3-station.pdf) remain the print source. The 61% shown in the owner's WPS screenshot is viewer zoom. Set the scale in the print dialog.

The [scale reader](../../measurement/station.py) uses the 120 cm gap between the bottom and top card centres. The 90 cm card provides a midpoint check. A separately measured board lets the operator test the centimetre conversion independently. The [synthetic case](../../measurement/test_station.py) illustrates why moving the board toward the camera can give a 16.8 cm result for a 14 cm span. This example provides no error estimate for the actual phone.

Checked the [repository register](../REPOSITORIES.md) and [Impeccable reading guidance](https://github.com/pbakaus/impeccable/blob/d5d8b7526ed8818e8715ae446ed60dc3d949c900/.agents/skills/impeccable/reference/mode-read.md). Used the reader's question, labelled distances, a front view and an overhead comparison. Checked the illustration against the [print generator](../../measurement/make_sheet.py), [trial protocol](../../measurement/README.md#first-phone-trial) and [previous local evidence](2026-12-13-105-camera.md). Rendered and visually inspected the guide. No new repository, product change, paid call or physical trial.

Skipping this experiment leaves physical scale, repeatability and device-specific errors unknown. Development with manual input and synthetic tests can continue. Even a successful board test would leave human measurement and real garment fit unverified.

## TUMHARA KAAM

Read the diagram first. No print or customer photo is needed to understand the setup. When ready, use the two original sheets, mark the three heights from the floor, measure the board spans, and take three daylight and three indoor photos with the board and tape side by side on the same line. Codex can score the two conditions separately when the readings and files are ready.
