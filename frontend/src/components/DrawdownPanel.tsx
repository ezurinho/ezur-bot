import { useMemo } from "react";
import {
  drawdownDay,
  drawdownDays,
  drawdownSummary,
  topDrawdowns,
  type DrawdownPoint,
} from "../drawdown";
import { Underwater } from "./Underwater";

function pct(value: number): string {
  if (!Number.isFinite(value) || value <= 0) return "0%";
  return `${value.toFixed(1)}%`;
}

/**
 * The drawdown view: the underwater curve, the worst and the longest dip, the
 * time under water and the deepest episodes with their dates.
 */
export function DrawdownPanel({
  points,
  baseline,
}: {
  points: DrawdownPoint[];
  baseline?: number | null;
}) {
  const summary = useMemo(() => drawdownSummary(points, baseline), [points, baseline]);
  const top = useMemo(() => topDrawdowns(summary.episodes, 5), [summary.episodes]);

  if (!points || points.length < 2) {
    return (
      <section className="card drawdown-card" data-drawdown>
        <header className="card-header">
          <h3>Drawdown</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">At least two closed trades are needed to measure a drawdown.</p>
      </section>
    );
  }

  const worst = summary.worst;
  const longest = summary.longest;
  const longestDays = longest
    ? (longest.daysTotal ?? longest.daysToTrough)
    : 0;

  return (
    <section className="card drawdown-card" data-drawdown>
      <header className="card-header">
        <h3>Drawdown</h3>
        <span className="badge" data-drawdown-badge>
          {summary.episodes.length} {summary.episodes.length === 1 ? "dip" : "dips"} · now{" "}
          {pct(summary.currentPct)}
        </span>
      </header>
      <Underwater points={points} baseline={baseline} />
      <dl className="drawdown-kpis">
        <div className="drawdown-kpi" data-drawdown-worst>
          <dt>Worst drawdown</dt>
          <dd className="tone-bad">{pct(summary.maxDepthPct)}</dd>
          <small>
            {worst
              ? `${drawdownDay(worst.peakTs)} to ${drawdownDay(worst.troughTs)}`
              : "no dip yet"}
          </small>
        </div>
        <div className="drawdown-kpi" data-drawdown-now>
          <dt>Now</dt>
          <dd>{pct(summary.currentPct)}</dd>
          <small>
            {summary.currentPct > 0
              ? `${drawdownDays(summary.currentDays)} under the peak`
              : "at a new high"}
          </small>
        </div>
        <div className="drawdown-kpi" data-drawdown-longest>
          <dt>Longest underwater</dt>
          <dd>{longest ? drawdownDays(longestDays) : "none"}</dd>
          <small>
            {longest
              ? longest.recovered
                ? "peak reached again"
                : "still open"
              : "no dip yet"}
          </small>
        </div>
        <div className="drawdown-kpi" data-drawdown-under>
          <dt>Time under water</dt>
          <dd>{pct(summary.timeUnderPct)}</dd>
          <small>share of closes below the peak</small>
        </div>
        <div className="drawdown-kpi" data-drawdown-avg>
          <dt>Average dip</dt>
          <dd>{pct(summary.avgDepthPct)}</dd>
          <small>
            {summary.recoveredCount} of {summary.episodes.length} recovered
          </small>
        </div>
      </dl>
      {top.length === 0 ? (
        <p className="empty">No drawdown in this record.</p>
      ) : (
        <table className="drawdown-table" data-drawdown-table>
          <caption>Deepest drawdowns</caption>
          <thead>
            <tr>
              <th scope="col">Peak</th>
              <th scope="col">Trough</th>
              <th scope="col">Depth</th>
              <th scope="col">Down</th>
              <th scope="col">Back</th>
            </tr>
          </thead>
          <tbody>
            {top.map((episode, index) => (
              <tr
                key={`${episode.peakTs ?? "start"}-${episode.troughTs}-${index}`}
                data-drawdown-episode
                data-recovered={episode.recovered ? "true" : "false"}
              >
                <td className="mono">{drawdownDay(episode.peakTs)}</td>
                <td className="mono">{drawdownDay(episode.troughTs)}</td>
                <td className="mono tone-bad">{pct(episode.depthPct)}</td>
                <td className="mono">{drawdownDays(episode.daysToTrough)}</td>
                <td className="mono">
                  {episode.recovered ? drawdownDays(episode.daysToRecover ?? 0) : "still open"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p className="muted small drawdown-note">
        A dip starts when the equity falls below its best level and ends when it makes a new
        high. The baseline is the{" "}
        {typeof baseline === "number" && baseline > 0 ? "initial capital" : "first loaded close"}.
        Paper data only. made by ezur.
      </p>
    </section>
  );
}
