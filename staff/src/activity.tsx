import { useEffect, useState } from "react";
import type { Overview } from "./deskContract.ts";
import type { Session } from "./session.ts";
import { totals, type Report } from "./reportContract.ts";

const weekday = new Intl.DateTimeFormat("en-GB", {
  weekday: "short",
  timeZone: "UTC",
});

function SalesPlot({ report }: { report: Report }) {
  const rows = report.days.slice().reverse();
  const [selected, select] = useState<number | null>(null);
  const detail = selected === null ? undefined : rows[selected];
  const total = totals(rows);
  const shown = detail ?? total;
  const peak = Math.max(2, ...rows.map((row) => row.sold));
  const ceiling = Math.ceil(peak / 2) * 2;
  const x = (i: number) => i * 50 + 25;
  const y = (n: number) => 118 - (108 * n) / ceiling;
  return (
    <>
      <div className="trend-key">
        <span>{detail ? detail.day : "Last 7 days"}</span>
        <span>
          {shown.sold} {shown.sold === 1 ? "unit" : "units"}
        </span>
        <span>
          {shown.sales} {shown.sales === 1 ? "sale" : "sales"}
        </span>
      </div>
      <div className="plot-wrap">
        <div aria-hidden="true" className="axis">
          <span>{ceiling}</span>
          <span>{ceiling / 2}</span>
          <span>0</span>
        </div>
        <div className="plot">
          <svg
            viewBox="0 0 350 130"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="units" x1="0" y1="0" x2="0" y2="1">
                <stop stopColor="#9886ff" />
                <stop offset="1" stopColor="#6155d8" stopOpacity=".22" />
              </linearGradient>
            </defs>
            {[10, 64, 118].map((h) => (
              <path
                key={h}
                d={"M0 " + h + "H350"}
                stroke="#484a61"
                strokeDasharray={h === 118 ? "none" : "3 4"}
              />
            ))}
            {rows.map((r, i) => (
              <rect
                key={r.day}
                x={x(i) - 12}
                width="24"
                y={y(r.sold)}
                height={118 - y(r.sold)}
                rx="4"
                fill="url(#units)"
                opacity={selected === null || i === selected ? 1 : 0.55}
              />
            ))}
            <polyline
              fill="none"
              stroke="#5de9c6"
              strokeWidth="2.25"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
              points={rows.map((r, i) => x(i) + "," + y(r.sales)).join(" ")}
            />
            {rows.map((r, i) => (
              <circle
                key={r.day}
                cx={x(i)}
                cy={y(r.sales)}
                r={i === selected ? 5 : 3.5}
                fill="#5de9c6"
                stroke="#202235"
                strokeWidth="1.5"
              />
            ))}
          </svg>
          <div className="day-picks" onMouseLeave={() => select(null)}>
            {rows.map((r, i) => (
              <button
                type="button"
                key={r.day}
                aria-label={
                  r.day + " · Units sold " + r.sold + " · Sales " + r.sales
                }
                aria-pressed={i === selected}
                onFocus={() => select(i)}
                onBlur={() => select(null)}
                onMouseEnter={() => select(i)}
                onClick={() => select(i)}
              >
                {weekday.format(new Date(r.day))}
              </button>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

export function WeeklyActivity({
  snapshot: d,
  session,
  openReport,
}: {
  snapshot: Overview;
  session: Session;
  openReport: () => void;
}) {
  const [report, setReport] = useState<Report | null>();
  useEffect(() => {
    let active = true;
    void session.report(7).then(
      (r) => {
        const today = r.days[0];
        if (active)
          setReport(
            r.store_id === d.store_id &&
              r.zone === d.zone &&
              r.revision === d.revision &&
              today?.sales === d.sales &&
              today?.sold === d.sold &&
              today?.returned === d.returned
              ? r
              : null,
          );
      },
      () => {
        if (active) setReport(null);
      },
    );
    return () => {
      active = false;
    };
  }, [session, d]);
  return (
    <section className="activity">
      <div className="trend-head">
        <h2>Sales activity</h2>
        <button onClick={openReport}>
          View report <span aria-hidden="true">↗</span>
        </button>
      </div>
      {report ? (
        <SalesPlot report={report} />
      ) : (
        <p role="status">
          {report === null
            ? "Weekly activity unavailable. Refresh to check for updates."
            : "Loading weekly activity…"}
        </p>
      )}
    </section>
  );
}
