import { useMemo, useState } from "react";
import {
  rollingPath,
  rollingPctText,
  rollingPfText,
  rollingRText,
  rollingStats,
  type RollingPoint,
} from "../rolling";

const WINDOWS = [10, 20, 50];

function RollingChart({
  points,
  series,
  reference,
  title,
  hint,
}: {
  points: RollingPoint[];
  series: "profitFactor" | "winRate";
  reference: number;
  title: string;
  hint: string;
}) {
  const path = useMemo(
    () => rollingPath(points, series, 640, 140, 8, reference),
    [points, series, reference],
  );
  if (!path) {
    return (
      <div className="rolling-chart" data-rolling-chart={series}>
        <h4>{title}</h4>
        <p className="empty">Not enough closed trades yet.</p>
      </div>
    );
  }
  return (
    <div className="rolling-chart" data-rolling-chart={series}>
      <h4>{title}</h4>
      <svg viewBox="0 0 640 140" role="img" aria-label={title} preserveAspectRatio="none">
        {path.refY !== null ? (
          <line
            x1="8"
            x2="632"
            y1={path.refY}
            y2={path.refY}
            className="rolling-ref"
            strokeDasharray="4 4"
          />
        ) : null}
        <path d={path.d} className="rolling-line" fill="none" />
      </svg>
      <p className="muted small">{hint}</p>
    </div>
  );
}

/**
 * Rolling trade stats: the profit factor, the win rate and the expectancy of
 * the last N closed trades, step by step. It shows how the edge moves over
 * time instead of one number over the whole book.
 */
export function RollingPanel({
  rows,
  loading,
}: {
  rows: Array<Record<string, unknown>> | null;
  loading?: boolean;
}) {
  const [window, setWindow] = useState(20);
  const view = useMemo(() => rollingStats(rows ?? [], window), [rows, window]);

  if (loading || rows === null) {
    return (
      <section className="card rolling-card" data-rolling>
        <header className="card-header">
          <h3>Rolling stats</h3>
        </header>
        <p className="empty">Loading…</p>
      </section>
    );
  }
  if (view.trades === 0) {
    return (
      <section className="card rolling-card" data-rolling>
        <header className="card-header">
          <h3>Rolling stats</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">No closed trades yet.</p>
      </section>
    );
  }
  const latest = view.latest;
  const recent = [...view.points].reverse().slice(0, 8);
  return (
    <section className="card rolling-card" data-rolling>
      <header className="card-header">
        <h3>Rolling stats</h3>
        <span className="badge">
          {view.trades} trade{view.trades === 1 ? "" : "s"}
        </span>
      </header>
      <div className="button-row rolling-windows" role="group" aria-label="Rolling window">
        {WINDOWS.map((size) => (
          <button
            key={size}
            type="button"
            className={window === size ? "btn active" : "btn"}
            data-rolling-window={size}
            aria-pressed={window === size}
            onClick={() => setWindow(size)}
          >
            Last {size}
          </button>
        ))}
      </div>
      {view.points.length === 0 ? (
        <p className="empty">
          Need at least {view.window} closed trades for this window. The book has {view.trades}.
        </p>
      ) : (
        <>
          <div className="rolling-kpis">
            <div className="rolling-kpi" data-rolling-latest-pf>
              <span className="muted small">Profit factor now</span>
              <strong>{rollingPfText(latest)}</strong>
            </div>
            <div className="rolling-kpi" data-rolling-latest-winrate>
              <span className="muted small">Win rate now</span>
              <strong>{rollingPctText(latest?.winRate)}</strong>
            </div>
            <div className="rolling-kpi" data-rolling-latest-r>
              <span className="muted small">Expectancy now</span>
              <strong>{rollingRText(latest?.expectancyR)}</strong>
            </div>
            <div className="rolling-kpi" data-rolling-above-one>
              <span className="muted small">Windows with PF above 1</span>
              <strong>{rollingPctText(view.aboveOnePct)}</strong>
            </div>
          </div>
          <div className="rolling-charts">
            <RollingChart
              points={view.points}
              series="profitFactor"
              reference={1}
              title="Rolling profit factor"
              hint={`Best ${rollingPfText(view.best)} · worst ${rollingPfText(view.worst)} · dashed line at 1.0`}
            />
            <RollingChart
              points={view.points}
              series="winRate"
              reference={50}
              title="Rolling win rate"
              hint="Dashed line at 50%."
            />
          </div>
          <table className="rolling-table">
            <thead>
              <tr>
                <th scope="col">Trade</th>
                <th scope="col">Closed</th>
                <th scope="col">PF</th>
                <th scope="col">Win rate</th>
                <th scope="col">Expectancy</th>
                <th scope="col">Net</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((point) => (
                <tr key={point.index} data-rolling-row={point.index}>
                  <td>#{point.index}</td>
                  <td>{point.ts.slice(0, 10)}</td>
                  <td>{rollingPfText(point)}</td>
                  <td>{rollingPctText(point.winRate)}</td>
                  <td>{rollingRText(point.expectancyR)}</td>
                  <td className={point.net >= 0 ? "up" : "down"}>
                    {point.net >= 0 ? "+" : ""}
                    {point.net.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
