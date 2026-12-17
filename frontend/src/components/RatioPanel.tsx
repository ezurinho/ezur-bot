import type { RatioSummary } from "../api";

/**
 * Risk-adjusted ratios card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/ratios`: the server reads the
 * closes oldest first and the card never recomputes a ratio from a sample it
 * does not have. A missing ratio prints a dash; fewer than ten measured closes
 * says "small sample" next to the figures.
 */
export const MIN_RATIO_SAMPLE = 10;

export interface RatioCell {
  key: "sharpe" | "sortino" | "calmar" | "profit_factor" | "max_drawdown_pct" | "expectancy";
  label: string;
  value: string;
  ready: boolean;
  hint: string;
}

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function ratioText(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  return number.toFixed(places);
}

/** The six figures in a fixed order, reading the server payload. */
export function ratioCells(summary: RatioSummary): RatioCell[] {
  const ready = summary.ready === true;
  return [
    {
      key: "sharpe",
      label: "Sharpe",
      value: ratioText(summary.sharpe),
      ready,
      hint: "Mean return over the sample standard deviation per close",
    },
    {
      key: "sortino",
      label: "Sortino",
      value: ratioText(summary.sortino),
      ready,
      hint: "Mean return over the downside deviation of the losing closes",
    },
    {
      key: "calmar",
      label: "Calmar",
      value: ratioText(summary.calmar),
      ready,
      hint: "Annualised return over the deepest peak-to-trough fall",
    },
    {
      key: "profit_factor",
      label: "Profit factor",
      value: ratioText(summary.profit_factor),
      ready,
      hint: "Gross profit over gross loss",
    },
    {
      key: "max_drawdown_pct",
      label: "Max drawdown",
      value: ratioText(summary.max_drawdown_pct) === "—" ? "—" : `${ratioText(summary.max_drawdown_pct)}%`,
      ready,
      hint: "Deepest fall of the compounded curve from its peak",
    },
    {
      key: "expectancy",
      label: "Expectancy",
      value: ratioText(summary.expectancy),
      ready,
      hint: "Mean net PnL per measured close",
    },
  ];
}

export function RatioPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: RatioSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-ratios>
        <header className="card-header">
          <h3>Risk-adjusted ratios</h3>
        </header>
        <p className="empty">
          {error ? "Ratios could not be loaded." : loading ? "Loading…" : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const cells = ratioCells(summary);
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  const unmeasured = Math.max(0, Math.floor(Number(summary.unmeasured) || 0));
  const small = !summary.ready || measured < MIN_RATIO_SAMPLE;
  return (
    <section className="card" data-ratios>
      <header className="card-header">
        <h3>Risk-adjusted ratios</h3>
        <span className="badge" data-ratio-measured>
          {measured} measured {measured === 1 ? "close" : "closes"}
          {unmeasured > 0 ? ` · ${unmeasured} unmeasured` : ""}
        </span>
      </header>
      <div className="ratio-grid">
        {cells.map((cell) => (
          <div key={cell.key} className="ratio-cell" data-ratio={cell.key} title={cell.hint}>
            <span className="ratio-label">{cell.label}</span>
            <strong className="ratio-value">{cell.value}</strong>
            {small && cell.value !== "—" ? <span className="muted small">small sample</span> : null}
          </div>
        ))}
      </div>
      <p className="muted small ratio-note">
        Close order, oldest first, as a fraction of the initial capital. Sharpe and Sortino need
        two measured closes; Calmar needs a drawdown; profit factor needs a losing close. Fewer
        than {MIN_RATIO_SAMPLE} measured closes is a small sample. This describes the paper record
        only.
      </p>
    </section>
  );
}
