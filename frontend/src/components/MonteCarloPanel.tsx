import type { MonteCarloLotRounding, MonteCarloSummary } from "../api";
import { formatValue } from "../utils";

/**
 * Monte Carlo bootstrap card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/monte-carlo`: the server
 * resamples the closed history with replacement and answers with percentiles,
 * the chance of ending in loss and the chance of hitting the ruin threshold.
 * The card never estimates a return of its own and a missing figure is a dash,
 * never a zero.
 *
 * Two model controls sit on the card when the page wires them: `block` (mean
 * block length in trades; `shuffle` is the plain i.i.d. draw) and `lot size`
 * (the integer-lot replay). When a lot floors or skips trades the card adds a
 * sixth cell with the unrounded and the rounded mean final result side by side.
 */
export const SMALL_SAMPLE = 5;
export const BLOCK_OPTIONS = [1, 3, 5, 10] as const;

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

/** Unrounded mean final result next to the integer-lot one. */
export function lotMeanText(lot: MonteCarloLotRounding | null | undefined): string {
  if (!lot || !lot.active) return "—";
  return `${moneyText(lot.mean_final_unrounded)} → ${moneyText(lot.mean_final_rounded)}`;
}

/** One line naming how many sizes the lot floored or dropped. */
export function lotDetailText(lot: MonteCarloLotRounding | null | undefined): string {
  if (!lot || !lot.active) return "";
  const parts = [
    `mean final, lot ${lot.lot_size}`,
    `${lot.rounded_trades} floored`,
    `${lot.skipped_trades} skipped`,
  ];
  if (lot.skipped_trades > 0 && lot.skipped_draw_pct !== null) {
    parts.push(`${percentText(lot.skipped_draw_pct)} of draws pay nothing`);
  }
  return parts.join(" · ");
}

export function MonteCarloPanel({
  summary,
  loading = false,
  error = false,
  onResample,
  block = 1,
  lotSize = "",
  onBlockChange,
  onLotChange,
}: {
  summary: MonteCarloSummary | null;
  loading?: boolean;
  error?: boolean;
  onResample?: () => void;
  block?: number;
  lotSize?: string;
  onBlockChange?: (value: number) => void;
  onLotChange?: (value: string) => void;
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
  const lot = summary.lot_rounding;
  const blockOptions = BLOCK_OPTIONS.includes(block as (typeof BLOCK_OPTIONS)[number])
    ? BLOCK_OPTIONS
    : [...BLOCK_OPTIONS, block].sort((left, right) => left - right);
  const showModel = Boolean(onBlockChange || onLotChange);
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
      {showModel && !empty ? (
        <div className="mc-model" data-mc-model>
          <label className="mc-field">
            <span className="mc-label">Block</span>
            <select
              value={block}
              aria-label="Block length"
              onChange={(event) => onBlockChange?.(Number(event.target.value))}
              data-mc-block
            >
              {blockOptions.map((value) => (
                <option key={value} value={value}>
                  {value <= 1 ? "shuffle" : `${value} trades`}
                </option>
              ))}
            </select>
          </label>
          <label className="mc-field">
            <span className="mc-label">Lot size</span>
            <input
              type="number"
              min={1}
              step={1}
              inputMode="numeric"
              value={lotSize}
              placeholder={String(lot?.lot_size ?? 1)}
              aria-label="Lot size"
              onChange={(event) => onLotChange?.(event.target.value)}
              data-mc-lot
            />
          </label>
          <span className="muted small mc-model-note" data-mc-model-note>
            {block > 1
              ? `block ${block}: consecutive closes are replayed together`
              : "shuffle: every draw is independent"}
          </span>
        </div>
      ) : null}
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
            {lot?.active ? (
              <div className="mc-cell" data-mc-cell="lot" title={lot.note}>
                <span className="mc-label">Lot rounding</span>
                <strong className="mc-value">{lotMeanText(lot)}</strong>
                <span className="muted small" data-mc-lot-detail>
                  {lotDetailText(lot)}
                </span>
              </div>
            ) : null}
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
        {summary.block && summary.block > 1 ? ` · block ${summary.block} trades` : ""}
      </p>
    </section>
  );
}
