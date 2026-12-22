import type { RiskSizingSummary } from "../api";

/**
 * Risk sizing card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/risk-sizing`: the server
 * reads the closed R multiples, computes the Kelly fraction and resamples the
 * book at fixed risk-per-trade levels. The card never estimates an edge of its
 * own and a missing figure prints a dash, never a zero.
 */
export const MIN_RISK_SAMPLE = 10;

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function riskPct(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}%`;
}

export function riskChance(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${Math.round(number * 100)}%`;
}

export function riskMultiple(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(2)}x`;
}

export function riskDrawdown(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(1)}%`;
}

export function riskR(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number > 0 ? "+" : ""}${number.toFixed(2)}R`;
}

export interface RiskCell {
  key: string;
  label: string;
  value: string;
  tone: string;
}

export function riskCells(summary: RiskSizingSummary): RiskCell[] {
  const expectancy = finite(summary.expectancy_r);
  const payoff = finite(summary.payoff);
  return [
    { key: "win_rate", label: "Win rate", value: riskChance(summary.win_rate), tone: "" },
    {
      key: "payoff",
      label: "Payoff",
      value: payoff === null ? "—" : `${payoff.toFixed(2)} : 1`,
      tone: "",
    },
    {
      key: "expectancy_r",
      label: "Expectancy",
      value: riskR(summary.expectancy_r),
      tone: expectancy === null || expectancy === 0 ? "" : expectancy > 0 ? "tone-good" : "tone-bad",
    },
    { key: "kelly_pct", label: "Full Kelly", value: riskPct(summary.kelly_pct), tone: "" },
    { key: "half_kelly_pct", label: "Half Kelly", value: riskPct(summary.half_kelly_pct), tone: "" },
    {
      key: "current_risk_pct",
      label: "Current risk",
      value: riskPct(summary.current_risk_pct),
      tone: "",
    },
  ];
}

export interface RiskLevelRow {
  risk_pct: number;
  riskLabel: string;
  ruin: string;
  loss: string;
  medianFinal: string;
  worst: string;
  drawdown: string;
  active: boolean;
  nearest: boolean;
  ruinTone: string;
}

export function riskLevelRows(summary: RiskSizingSummary): RiskLevelRow[] {
  const current = finite(summary.current_risk_pct);
  const levels = Array.isArray(summary.levels) ? summary.levels : [];
  let nearestIndex = -1;
  if (current !== null && levels.length > 0) {
    let best = Infinity;
    levels.forEach((level, index) => {
      const distance = Math.abs(level.risk_pct - current);
      if (distance < best) {
        best = distance;
        nearestIndex = index;
      }
    });
  }
  return levels.map((level, index) => {
    const active = current !== null && Math.abs(level.risk_pct - current) < 1e-9;
    const ruin = finite(level.ruin_probability);
    return {
      risk_pct: level.risk_pct,
      riskLabel: riskPct(level.risk_pct),
      ruin: riskChance(level.ruin_probability),
      loss: riskChance(level.loss_probability),
      medianFinal: riskMultiple(level.median_final_multiple),
      worst: riskMultiple(level.p05_final_multiple),
      drawdown: riskDrawdown(level.median_max_drawdown_pct),
      active,
      nearest: !active && index === nearestIndex,
      ruinTone:
        ruin !== null && ruin >= 0.5 ? "tone-bad" : ruin !== null && ruin >= 0.1 ? "tone-warn" : "",
    };
  });
}

export function riskVerdict(summary: RiskSizingSummary): string | null {
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  if (measured === 0) return null;
  const kelly = finite(summary.kelly_pct);
  const half = finite(summary.half_kelly_pct);
  const current = finite(summary.current_risk_pct);
  if (kelly === null) return "No losing trade in the sample: Kelly has no finite answer.";
  if (kelly <= 0) return "The closed book has no edge: Kelly says risk nothing.";
  const base = `Full Kelly is ${riskPct(kelly)} of capital per trade; half Kelly is ${riskPct(half)}.`;
  if (current === null) return base;
  if (current > kelly) {
    return `${base} The current risk of ${riskPct(current)} is above full Kelly.`;
  }
  if (half !== null && current > half) {
    return `${base} The current risk of ${riskPct(current)} is above half Kelly.`;
  }
  return `${base} The current risk of ${riskPct(current)} is below half Kelly.`;
}

export function RiskSizingPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: RiskSizingSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-risk-sizing>
        <header className="card-header">
          <h3>Risk sizing</h3>
        </header>
        <p className="empty">
          {error
            ? "Risk sizing could not be loaded."
            : loading
              ? "Loading…"
              : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  const empty = measured === 0;
  const small = !summary.ready || measured < MIN_RISK_SAMPLE;
  const cells = riskCells(summary);
  const rows = riskLevelRows(summary);
  const verdict = riskVerdict(summary);
  return (
    <section className="card" data-risk-sizing>
      <header className="card-header">
        <h3>Risk sizing</h3>
        <span
          className={`badge ${small && !empty ? "tone-warn" : ""}`}
          data-risk-sizing-sample
        >
          {empty ? "no closes" : `${measured} closes`}
          {small && !empty ? " · small sample" : ""}
        </span>
      </header>
      {empty ? (
        <p className="empty">No closed trades yet.</p>
      ) : (
        <>
          {verdict ? (
            <p className="review-headline" data-risk-sizing-verdict>
              {verdict}
            </p>
          ) : null}
          <div className="ratio-grid" data-risk-sizing-cells>
            {cells.map((cell) => (
              <div className="ratio-cell" key={cell.key} data-risk-cell={cell.key}>
                <span className="muted small">{cell.label}</span>
                <strong className={cell.tone}>{cell.value}</strong>
              </div>
            ))}
          </div>
          {rows.length > 0 ? (
            <div className="review-table-wrap">
              <table className="review-table" aria-label="Risk of ruin by risk per trade">
                <thead>
                  <tr>
                    <th scope="col">Risk per trade</th>
                    <th scope="col">Ruin chance</th>
                    <th scope="col">Loss chance</th>
                    <th scope="col">Median final</th>
                    <th scope="col">Worst 5%</th>
                    <th scope="col">Median drawdown</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr
                      key={row.risk_pct}
                      data-risk-level={row.risk_pct}
                      data-current={row.active ? "true" : undefined}
                    >
                      <th scope="row">
                        {row.riskLabel}
                        {row.active ? (
                          <span className="badge" data-risk-current>
                            {" "}
                            current
                          </span>
                        ) : null}
                        {row.nearest ? (
                          <span className="muted small" data-risk-nearest>
                            {" "}
                            nearest
                          </span>
                        ) : null}
                      </th>
                      <td className={row.ruinTone}>{row.ruin}</td>
                      <td>{row.loss}</td>
                      <td>{row.medianFinal}</td>
                      <td>{row.worst}</td>
                      <td>{row.drawdown}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </>
      )}
      <p className="muted small review-note">
        {summary.note} · {summary.runs} runs × {summary.horizon} trades · ruin at -
        {riskPct(summary.ruin_pct, 0)}
      </p>
    </section>
  );
}
