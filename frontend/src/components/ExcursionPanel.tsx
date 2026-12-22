import type { ExcursionGroup, ExcursionRow, ExcursionSummary } from "../api";
import { formatDateTime, sideLabel } from "../utils";
import { exitReasonLabel } from "./ExitPanel";

/**
 * Trade excursions card (Statistics · Review).
 *
 * Everything on screen comes from `GET /api/stats/excursions`: the server
 * reads the candles while each trade was open and the card never invents a
 * move. A missing number prints a dash; fewer than ten covered trades says
 * "small sample" next to the figures.
 */
export const MIN_EXCURSION_SAMPLE = 10;
export const EXCURSION_TABLE_ROWS = 12;

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function excursionR(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(places)}R`;
}

export function excursionDistance(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}R`;
}

export function excursionPct(value: unknown, places = 0): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}%`;
}

export interface ExcursionCell {
  key: string;
  label: string;
  value: string;
  tone: "good" | "bad" | "neutral";
  hint: string;
}

export function excursionCells(summary: ExcursionSummary): ExcursionCell[] {
  const winners: Partial<ExcursionGroup> = summary.winners ?? {};
  const losers: Partial<ExcursionGroup> = summary.losers ?? {};
  const stopped = summary.stopped ?? {
    count: 0,
    avg_mfe_r: null,
    avg_mae_r: null,
    pct_mfe_above_half_r: null,
  };
  const realized = finite(summary.avg_realized_r);
  const giveback = finite(winners.avg_giveback_r);
  return [
    {
      key: "avg_mfe_r",
      label: "Avg best (MFE)",
      value: excursionDistance(summary.avg_mfe_r),
      tone: "neutral",
      hint: "Average best move in favor while the trade was open, in R",
    },
    {
      key: "avg_mae_r",
      label: "Avg worst (MAE)",
      value: excursionDistance(summary.avg_mae_r),
      tone: "neutral",
      hint: "Average worst move against the trade while it was open, in R",
    },
    {
      key: "avg_realized_r",
      label: "Avg result",
      value: excursionR(summary.avg_realized_r),
      tone: realized === null || realized === 0 ? "neutral" : realized > 0 ? "good" : "bad",
      hint: "Average closed result in R",
    },
    {
      key: "winner_capture",
      label: "Winners kept",
      value: excursionPct(winners.avg_capture_pct),
      tone: "neutral",
      hint: "Share of the best move kept by winning trades",
    },
    {
      key: "winner_giveback",
      label: "Winners gave back",
      value: excursionDistance(winners.avg_giveback_r),
      tone: giveback !== null && giveback > 0 ? "bad" : "neutral",
      hint: "Best move minus the result on winning trades, in R",
    },
    {
      key: "winner_red",
      label: "Winners went red",
      value: excursionPct(winners.pct_went_negative),
      tone: "neutral",
      hint: "Share of winning trades that were losing at some point",
    },
    {
      key: "stopped_mfe",
      label: "Stopped: avg best",
      value: excursionDistance(stopped.avg_mfe_r),
      tone: "neutral",
      hint: "Average best move of trades closed by the stop, in R",
    },
    {
      key: "losers_mfe",
      label: "Losers: avg best",
      value: excursionDistance(losers.avg_mfe_r),
      tone: "neutral",
      hint: "Average best move of losing trades, in R",
    },
    {
      key: "left_on_table",
      label: "Left on the table",
      value: excursionDistance(summary.left_on_table_r),
      tone: "neutral",
      hint: "Sum of the best move minus the result on winning trades, in R",
    },
  ];
}

export function excursionRows(
  summary: ExcursionSummary,
  limit = EXCURSION_TABLE_ROWS,
): ExcursionRow[] {
  const rows = Array.isArray(summary.rows) ? summary.rows : [];
  return rows.slice(0, limit);
}

function toneClass(value: number | null): string {
  if (value === null || value === 0) return "";
  return value > 0 ? "tone-good" : "tone-bad";
}

export function ExcursionPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: ExcursionSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-excursions>
        <header className="card-header">
          <h3>Trade excursions</h3>
        </header>
        <p className="empty">
          {error
            ? "Trade excursions could not be loaded."
            : loading
              ? "Loading…"
              : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const covered = Math.max(0, Math.floor(Number(summary.covered) || 0));
  const trades = Math.max(0, Math.floor(Number(summary.trades) || 0));
  const small = !summary.ready || covered < MIN_EXCURSION_SAMPLE;
  const cells = excursionCells(summary);
  const rows = excursionRows(summary);
  return (
    <section className="card" data-excursions>
      <header className="card-header">
        <h3>Trade excursions</h3>
        <span className={`badge ${small ? "tone-warn" : ""}`} data-excursions-covered>
          {covered} of {trades} in candles{small ? " · small sample" : ""}
        </span>
      </header>
      {!summary.available ? (
        <p className="empty">
          {summary.reason === "no candles available"
            ? "No candles yet. Start the engine so it loads the public candles."
            : "The candles do not reach these trades yet."}
        </p>
      ) : trades === 0 ? (
        <p className="empty">No closed trades yet.</p>
      ) : covered === 0 && (summary.misaligned ?? 0) > 0 ? (
        <p className="empty">The candles are on a different timeframe than these trades.</p>
      ) : (
        <>
          <div className="ratio-grid">
            {cells.map((cell) => (
              <div
                key={cell.key}
                className="ratio-cell"
                data-excursion-cell={cell.key}
                title={cell.hint}
              >
                <span className="ratio-label">{cell.label}</span>
                <strong
                  className={`ratio-value ${
                    cell.tone === "good" ? "tone-good" : cell.tone === "bad" ? "tone-bad" : ""
                  }`}
                >
                  {cell.value}
                </strong>
              </div>
            ))}
          </div>
          {rows.length ? (
            <table className="review-table" aria-label="Closed trades with their excursions">
              <thead>
                <tr>
                  <th scope="col">Closed</th>
                  <th scope="col">Side</th>
                  <th scope="col">Result</th>
                  <th scope="col">Best</th>
                  <th scope="col">Worst</th>
                  <th scope="col">Kept</th>
                  <th scope="col">Exit</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row, index) => {
                  const realized = finite(row.realized_r);
                  const capture = finite(row.capture);
                  const kept =
                    realized !== null && realized > 0 && capture !== null
                      ? excursionPct(capture * 100)
                      : "—";
                  return (
                    <tr
                      key={row.id ?? `${row.closed_ts}-${index}`}
                      data-excursion-row
                      data-covered={row.covered ? "1" : "0"}
                    >
                      <th scope="row">{formatDateTime(row.closed_ts)}</th>
                      <td>{sideLabel(row.side)}</td>
                      <td className={toneClass(realized)}>{excursionR(row.realized_r)}</td>
                      <td>{excursionDistance(row.mfe_r)}</td>
                      <td>{excursionDistance(row.mae_r)}</td>
                      <td>{kept}</td>
                      <td>{row.covered ? exitReasonLabel(row.exit_reason) : "no candles"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          ) : (
            <p className="empty">No closed trades yet.</p>
          )}
          {summary.rows_truncated ? (
            <p className="muted small">
              Showing the last {rows.length} of {summary.rows_total} trades.
            </p>
          ) : null}
        </>
      )}
      <p className="muted small review-note">{summary.note}</p>
    </section>
  );
}
