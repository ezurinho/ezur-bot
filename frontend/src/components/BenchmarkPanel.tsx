import type { BenchmarkSummary } from "../api";
import { formatDateTime } from "../utils";

/**
 * Buy-and-hold benchmark card (Statistics · Review).
 *
 * Everything on screen comes from `GET /api/stats/benchmark`: the server buys
 * at the open of the first trade candle and sells at the close of the last
 * trade candle. The card never recomputes a return from a sample it does not
 * have. A missing number prints a dash; fewer than ten measured closes says
 * "small sample" next to the figures.
 */
export const MIN_BENCHMARK_SAMPLE = 10;

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function benchmarkPct(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(places)}%`;
}

export function benchmarkMoney(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(places)}`;
}

export function benchmarkDrawdown(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}%`;
}

export function benchmarkVerdict(summary: BenchmarkSummary): string | null {
  if (!summary.available) return null;
  const diff = finite(summary.difference_pct);
  if (diff === null) return null;
  if (diff > 0) return `The bot beat buy and hold by ${diff.toFixed(2)} points.`;
  if (diff < 0) return `Buy and hold beat the bot by ${Math.abs(diff).toFixed(2)} points.`;
  return "The bot and buy and hold are tied.";
}

export function benchmarkEmptyText(summary: BenchmarkSummary): string {
  if (summary.reason === "no candles available") {
    return "No candles yet. Start the engine so it loads the public candles.";
  }
  if (summary.reason === "candles do not cover the trade window") {
    return "The candles do not reach these trades yet.";
  }
  return "No closed trades yet.";
}

function toneClass(value: number | null): string {
  if (value === null || value === 0) return "";
  return value > 0 ? "tone-good" : "tone-bad";
}

export function BenchmarkPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: BenchmarkSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-benchmark>
        <header className="card-header">
          <h3>Versus buy and hold</h3>
        </header>
        <p className="empty">
          {error
            ? "The buy-and-hold comparison could not be loaded."
            : loading
              ? "Loading…"
              : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  const small = !summary.ready || measured < MIN_BENCHMARK_SAMPLE;
  const window = summary.window;
  const botReturn = finite(summary.bot_return_pct);
  const verdict = benchmarkVerdict(summary);
  return (
    <section className="card" data-benchmark>
      <header className="card-header">
        <h3>Versus buy and hold</h3>
        <span className={`badge ${small ? "tone-warn" : ""}`} data-benchmark-measured>
          {summary.symbol || "asset"}
          {window ? ` · ${window.bars} candles` : ""}
          {small ? " · small sample" : ""}
        </span>
      </header>
      {!summary.available ? (
        <p className="empty">{benchmarkEmptyText(summary)}</p>
      ) : (
        <>
          {verdict ? (
            <p className="review-headline" data-benchmark-verdict>
              {verdict}
            </p>
          ) : null}
          <table className="review-table" aria-label="Bot result against buy and hold">
            <thead>
              <tr>
                <th scope="col"></th>
                <th scope="col">Bot</th>
                <th scope="col">Buy and hold</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Return</th>
                <td className={toneClass(botReturn)}>{benchmarkPct(summary.bot_return_pct)}</td>
                <td>{benchmarkPct(summary.buy_hold_return_pct)}</td>
              </tr>
              <tr>
                <th scope="row">Profit</th>
                <td className={toneClass(finite(summary.bot_pnl))}>
                  {benchmarkMoney(summary.bot_pnl)}
                </td>
                <td>{benchmarkMoney(summary.buy_hold_pnl)}</td>
              </tr>
              <tr>
                <th scope="row">Max drawdown</th>
                <td>{benchmarkDrawdown(summary.bot_max_drawdown_pct)}</td>
                <td>{benchmarkDrawdown(summary.buy_hold_max_drawdown_pct)}</td>
              </tr>
            </tbody>
          </table>
          {window ? (
            <p className="muted small">
              {formatDateTime(window.start_ts)} to {formatDateTime(window.end_ts)} ·{" "}
              {window.start_price ?? "—"} to {window.end_price ?? "—"}
            </p>
          ) : null}
        </>
      )}
      <p className="muted small review-note">{summary.note}</p>
    </section>
  );
}
