import type { MonteCarloSummary } from "../api";
import { formatValue } from "../utils";

/**
 * Monte Carlo bootstrap card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/monte-carlo`: the server
 * resamples the closed history with replacement and answers with percentiles,
 * the chance of ending in loss and the chance of hitting the ruin threshold.
 * The card never estimates a return of its own and a missing figure is a dash,
 * never a zero.
 */
export const SMALL_SAMPLE = 5;

export function moneyText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${formatValue(value, "price")}`;
}

export function percentText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${formatValue(value, "pct", 1)}`;
}

export function chanceText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${Math.round(value * 100)}%`;
}

export function rangeText(
  net: MonteCarloSummary["final_net"] | undefined,
): string {
  const low = moneyText(net?.p05);
  const high = moneyText(net?.p95);
  if (low === "—" || high === "—") return "—";
  return `${low} to ${high}`;
}

export function MonteCarloPanel({
  summary,
  loading = false,
  error = false,
  onResample,
}: {
  summary: MonteCarloSummary | null;
  loading?: boolean;
  error?: boolean;
  onResample?: () => void;
}) {
  if (!summary) {
    return (
      <section className="card monte-carlo" data-monte-carlo>
        <header className="card-header">
          <h3>Monte Carlo</h3>
        </header>
        <p className="empty">
          {error ? "Monte Carlo could not be loaded." : loading ? "Loading…" : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const measured = Number(summary.measured ?? summary.trades ?? 0);
  const small = Boolean(summary.small_sample) || measured < SMALL_SAMPLE;
  const empty = measured === 0;
  return (
    <section className="card monte-carlo" data-monte-carlo>
      <header className="card-header">
        <h3>Monte Carlo</h3>
        <span className="badge" data-monte-carlo-runs>
          {empty ? "no closes" : `${summary.runs} runs × ${summary.horizon} trades`}
        </span>
        {onResample ? (
          <button
            type="button"
            className="btn btn-ghost"
            onClick={onResample}
            data-monte-carlo-resample
          >
            resample
          </button>
        ) : null}
      </header>
      {empty ? (
        <p className="empty">No measured closes yet.</p>
      ) : (
        <>
          <div className="mc-grid" data-monte-carlo-grid>
            <div className="mc-cell" data-mc-cell="median">
              <span className="mc-label">Median final</span>
              <strong className="mc-value">{moneyText(summary.final_net?.p50)}</strong>
              <span className="muted small">after {summary.horizon} trades drawn</span>
            </div>
            <div className="mc-cell" data-mc-cell="range">
              <span className="mc-label">5th to 95th final</span>
              <strong className="mc-value">{rangeText(summary.final_net)}</strong>
              <span className="muted small">80% of runs land inside</span>
            </div>
            <div className="mc-cell" data-mc-cell="drawdown">
              <span className="mc-label">Median max drawdown</span>
              <strong className="mc-value">{percentText(summary.drawdown_pct?.p50)}</strong>
              <span className="muted small">
                95th {percentText(summary.drawdown_pct?.p95)} · worst{" "}
                {percentText(summary.drawdown_pct?.worst)}
              </span>
            </div>
            <div className="mc-cell" data-mc-cell="loss">
              <span className="mc-label">Chance of loss</span>
              <strong className="mc-value">{chanceText(summary.loss_probability)}</strong>
              <span className="muted small">runs ending below the start</span>
            </div>
            <div className="mc-cell" data-mc-cell="ruin">
              <span className="mc-label">Chance of ruin</span>
              <strong className="mc-value">{chanceText(summary.ruin_probability)}</strong>
              <span className="muted small">
                {summary.ruin_probability === null
                  ? "needs an initial capital"
                  : `run touches -${formatValue(summary.ruin_pct, "pct", 0)} of capital`}
              </span>
            </div>
          </div>
          {small ? (
            <p className="muted small" data-monte-carlo-small>
              small sample: {measured} {measured === 1 ? "close" : "closes"} — the spread is the
              record replayed, not an edge.
            </p>
          ) : null}
        </>
      )}
      <p className="muted small mc-note">
        {summary.note || "resamples the closed history with replacement: a stress map, not a forecast"}
        {summary.seed ? ` · seed ${summary.seed}` : ""}
      </p>
    </section>
  );
}
