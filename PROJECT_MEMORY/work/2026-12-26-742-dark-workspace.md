# Request 742 · Staff dashboard design · Session 94 · 26 December 2026

[Desktop](../../output/capture/staff-dashboard.png) · [Small view](../../output/capture/staff-dashboard-compact.png) · [Reports](../../output/capture/staff-reports.png) · [Checkout](../../output/capture/staff-basket.png) · [Sign-in](../../output/capture/staff-login.png)

## TUMHARA KAAM

No immediate task. Mobile design stays separate. No live accounts, camera, physical stock or customer information needed.

## Design review and sources

The owner supplied a dark dashboard image for visual direction. Used navy navigation, raised slate panels, a violet headline tile, mint controls, a line over columns, and a catalogue ring. No image pixels, watermark, marks or unreadable labels were reused. Checked the project register, milestone reminders, tool choices and [Impeccable](../../tools/design/IMPECCABLE.md). No gap change. Inspected public GitHub through the connector with repo paths only. shadcn-ui/ui already had an entry with the same README blob. Inspected the [dashboard composition](https://github.com/shadcn-ui/ui/blob/main/apps/v4/registry/new-york-v4/blocks/dashboard-01/page.tsx), [section cards](https://github.com/shadcn-ui/ui/blob/main/apps/v4/registry/new-york-v4/blocks/dashboard-01/components/section-cards.tsx) and [interactive chart](https://github.com/shadcn-ui/ui/blob/main/apps/v4/registry/new-york-v4/blocks/dashboard-01/components/chart-area-interactive.tsx). Adopted grouping and responsive hierarchy with existing React, native controls and original SVG. Avoided a new navigation package, analytics dependency and bundled examples. See also [Fluent and Polaris review](2026-12-26-740-staff-design.md) and [Shopify reporting comparison](2026-12-26-741-reports-windows.md).

[IBM Carbon dashboards](https://carbondesignsystem.com/data-visualization/dashboards/) informed the summary to detail path. [W3C contrast guidance](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) informed palette and text review. Kept controls named, maintained visible keyboard focus and distinguished metrics with shape and text. Full assistive technology and contrast conformance remain unverified.

## Data and failure cases

[Overview](../../staff/src/desk.tsx) and [activity](../../staff/src/activity.tsx) use established session permissions. Only the owner requests the seven-day series. A report with a different branch, revision, time zone or daily totals cannot populate that chart. Different units and receipt counts must remain visible together. A zero count is a valid observation. Missing data gets an unavailable message. Report failure must keep verified inventory visible and clear old chart figures. The stock percentage is available published variants divided by all published variants. A never-received variant is a subset of empty stock, so the ring subtracts that subset from other empty stock. Supplier drafts have a different unit and stay outside this denominator. Empty catalogue renders a dash.

[Browser checks](../../staff/test/browser.mjs) used a [disposable local branch](../../staff/test/loopback.py). Six historical days sold 3, 6, 5, 9, 4 and 7 units. Today's two purchases add three pieces. The screen showed 37 units over 17 receipts, one return, 36 net and five available pieces. Focusing the fourth bar showed nine units. A connection reset removed the chart, preserved stock and allowed recovery. The cashier had no owner chart. No analytical data was embedded in the application. The customer-facing measurement, sizing and photo features did not change.

Reviewed [theme](../../staff/src/night.css) at desktop and narrow widths. Improved disabled buttons, kept the receipt list scrollable, tightened desktop spacing and corrected a clipped last column on compact tables. The first end-to-end browser run took 46.499 s and the interruption and compact checks took 49.454 s in a subsequent run. Times include test setup. One additional report request per owner overview refresh. No paid inference, external dashboard calls, production latency or field accuracy measured. [Final build checks](2026-12-26-743-rehearsal.md).
