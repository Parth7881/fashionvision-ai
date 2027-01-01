import { useEffect, useState } from "react";
import { totals, type Period, type Report } from "./reportContract.ts";
import type { Session } from "./session.ts";
import "./reports.css";

function when(d: string, zone: string) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: zone,
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(d));
}
function date(value: string) {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone: "UTC",
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}
function Summary({ report: r }: { report: Report }) {
  const t = totals(r.days);
  const max = Math.max(1, ...r.days.map((d) => Math.max(d.sold, d.returned)));
  const n = r.days.length;
  const first = r.days[n - 1],
    last = r.days[0];
  if (!first || !last) return <p role="alert">Report unavailable.</p>;
  const range =
    n === 1 ? date(last.day) : date(first.day) + " – " + date(last.day);
  return (
    <>
      <div className="report-context">
        <strong>{range}</strong>
        <span>
          As of {when(r.observed_at, r.zone)} · {r.zone}
        </span>
      </div>
      <div className="report-totals">
        {[
          [
            "Pieces sold",
            t.sold,
            "Across " + t.sales + (t.sales === 1 ? " sale" : " sales"),
          ],
          ["Pieces returned", t.returned, t.held + " sent for inspection"],
          ["Net units", t.sold - t.returned, "Sold less returned"],
          [
            "Fittings started",
            t.fittings,
            t.linked_fittings + " with a linked purchase",
          ],
        ].map(([label, value, detail]) => (
          <div key={label}>
            <span>{label}</span>
            <b>{value}</b>
            <small>{detail}</small>
          </div>
        ))}
      </div>
      <section className="report-sheet">
        <div className="report-context">
          <h2>Daily activity</h2>
          <div className="report-key">
            <span>Sold</span>
            <span>Returned</span>
          </div>
        </div>
        <div
          className="scroll"
          tabIndex={0}
          role="region"
          aria-label="Daily stock activity"
        >
          <table aria-label="Daily activity in branch time">
            <thead>
              <tr>
                {[
                  "Date",
                  "Unit comparison",
                  "Sales",
                  "Sold",
                  "Returned",
                  "Net",
                  "Fittings",
                ].map((h) => (
                  <th scope="col" key={h}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.days.map((d) => (
                <tr key={d.day}>
                  <th scope="row">{date(d.day)}</th>
                  <td>
                    <svg
                      aria-hidden="true"
                      viewBox="0 0 100 16"
                      preserveAspectRatio="none"
                    >
                      <rect width={(100 * d.sold) / max} height="6" rx="1" />
                      <rect
                        y="10"
                        width={(100 * d.returned) / max}
                        height="6"
                        rx="1"
                      />
                    </svg>
                  </td>
                  <td>{d.sales}</td>
                  <td>{d.sold}</td>
                  <td>{d.returned}</td>
                  <td>{d.sold - d.returned}</td>
                  <td>{d.fittings}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Returns count on the day received. Releasing a held piece never counts
          as another return.
        </p>
      </section>
      <div className="report-notes">
        <section>
          <h2>Inspection movements</h2>
          <dl>
            <dt>Placed on hold</dt>
            <dd>{t.held}</dd>
            <dt>Released to stock</dt>
            <dd>{t.released}</dd>
            <dt>Written off</dt>
            <dd>{t.written_off}</dd>
          </dl>
          <p>
            These are movements during the period. Open the inspection queue for
            current holds.
          </p>
        </section>
        <section>
          <h2>Fitting attribution</h2>
          <dl>
            <dt>Sales with a fitting link</dt>
            <dd>{t.sales ? t.linked_sales + " / " + t.sales : "No sales"}</dd>
            <dt>Sales without a link</dt>
            <dd>{t.sales - t.linked_sales}</dd>
            <dt>Linked fittings / starts</dt>
            <dd>
              {t.fittings
                ? t.linked_fittings + " / " + t.fittings
                : "No starts"}
            </dd>
          </dl>
          <p>
            {!t.sales
              ? "No sales in this period."
              : t.sales !== t.linked_sales
                ? "Incomplete coverage. Unlinked sales cannot establish conversion."
                : "All sales have a fitting link."}{" "}
            A fitting counts once when it starts and has a linked sale in this
            period.
          </p>
        </section>
      </div>
      <p className="report-foot">
        Not recorded here: displayed looks, physical try-ons, ratings or
        revenue. Stock revision {r.revision}.
      </p>
    </>
  );
}
export function Reports({ session }: { session: Session }) {
  const [days, setDays] = useState<Period>(7);
  const [seq, refresh] = useState(0);
  const [report, setReport] = useState<Report>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let current = true;
    const discard = () => {
      current = false;
      setReport(undefined);
      setFailed(true);
    };
    const resume = () => {
      if (!document.hidden && navigator.onLine) {
        setFailed(false);
        setReport(undefined);
        refresh((x) => x + 1);
      }
    };
    const visibility = () => (document.hidden ? discard() : resume());
    window.addEventListener("offline", discard);
    window.addEventListener("online", resume);
    document.addEventListener("visibilitychange", visibility);
    if (!navigator.onLine || document.hidden) discard();
    else
      void session.report(days).then(
        (value) => {
          if (current) setReport(value);
        },
        () => {
          if (current) discard();
        },
      );
    return () => {
      current = false;
      window.removeEventListener("offline", discard);
      window.removeEventListener("online", resume);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [session, days, seq]);
  function select(d: Period) {
    setReport(undefined);
    setFailed(false);
    setDays(d);
    refresh((x) => x + 1);
  }
  return (
    <div className="owner-report">
      <div className="report-controls">
        <div role="group" aria-label="Period including today">
          {([1, 7, 30, 90] as const).map((d) => (
            <button key={d} aria-pressed={days === d} onClick={() => select(d)}>
              {d === 1 ? "Today" : d + " days"}
            </button>
          ))}
        </div>
        <button onClick={() => select(days)}>Refresh report</button>
      </div>
      {report ? (
        <Summary report={report} />
      ) : (
        <p role="status">
          {failed
            ? "Report unavailable. Check the connection and refresh."
            : "Loading branch report…"}
        </p>
      )}
    </div>
  );
}
