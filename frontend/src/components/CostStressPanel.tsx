import type { CostScenario, CostStressSummary, SlippageScenario } from "../api";

/**
 * Cost stress card (Statistics · Review).
 *
 * Everything on screen comes from `GET /api/stats/cost-stress`: the server
 * rescales the fees saved on each close and adds basis points on the entry
 * and exit notional. The card never recomputes a scenario from a sample it
 * does not have. A missing number prints a dash; fewer than ten measured
 * closes says "small sample" next to the figures.
 */
export const MIN_COST_SAMPLE = 10;

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function costMoney(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(places)}`;
}

export function costAbs(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  return Math.abs(number).toFixed(places);
}

export function costPct(value: unknown, places = 1): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}%`;
}

export function costFactor(value: unknown, losses: number, wins: number): string {
  const number = finite(value);
  if (number === null) return losses === 0 && wins > 0 ? "∞" : "—";
  return number.toFixed(2);
}

export function costMultiple(value: unknown): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number}x`;
}

export function breakEvenText(summary: CostStressSummary): string {
  if (!summary.measured) return "No closed trades yet.";
  if (!summary.profitable_before_fees) {
    return "The book loses money even with zero fees.";
  }
  const multiple = finite(summary.break_even_fee_multiple);
  if (multiple === null) return "No fees saved on these trades.";
  return `Break-even at ${multiple.toFixed(2)}x fees.`;
}

export function feesShareText(summary: CostStressSummary): string | null {
  const share = finite(summary.fees_share_of_gross_pct);
  if (share === null) return null;
  return `Fees take ${share.toFixed(1)}% of the result before fees.`;
}

export function feeRows(summary: CostStressSummary): CostScenario[] {
  return Array.isArray(summary.scenarios) ? summary.scenarios : [];
}

export function slippageRows(summary: CostStressSummary): SlippageScenario[] {
  return Array.isArray(summary.slippage_scenarios) ? summary.slippage_scenarios : [];
}

function toneClass(value: number | null): string {
  if (value === null || value === 0) return "";
  return value > 0 ? "tone-good" : "tone-bad";
}

export function CostStressPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: CostStressSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-cost-stress>
        <header className="card-header">
          <h3>Cost stress</h3>
        </header>
        <p className="empty">
          {error
            ? "Cost stress could not be loaded."
            : loading
              ? "Loading…"
              : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  const small = !summary.ready || measured < MIN_COST_SAMPLE;
  const hasTrades = measured > 0;
  const fees = feeRows(summary);
  const slippage = slippageRows(summary);
  const share = feesShareText(summary);
  const skipped = Math.max(0, Math.floor(Number(summary.slippage_skipped) || 0));
  return (
    <section className="card" data-cost-stress>
      <header className="card-header">
        <h3>Cost stress</h3>
        <span className={`badge ${small ? "tone-warn" : ""}`} data-cost-stress-measured>
          {measured} measured · fees {costAbs(summary.fees_total)}
          {small ? " · small sample" : ""}
        </span>
      </header>
      <p className="review-headline" data-cost-stress-break-even>
        {breakEvenText(summary)}
      </p>
      {hasTrades && fees.length ? (
        <>
          <h4 className="review-sub">Fees</h4>
          <table className="review-table" aria-label="Net result at higher fees">
            <thead>
              <tr>
                <th scope="col">Fees</th>
                <th scope="col">Net P&amp;L</th>
                <th scope="col">Profit factor</th>
              </tr>
            </thead>
            <tbody>
              {fees.map((row) => (
                <tr key={row.multiple} data-cost-fee-multiple={row.multiple}>
                  <th scope="row">
                    {costMultiple(row.multiple)}
                    {row.multiple === 1 ? " (now)" : ""}
                  </th>
                  <td className={toneClass(finite(row.net))}>{costMoney(row.net)}</td>
                  <td>{costFactor(row.profit_factor, row.losses, row.wins)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      {hasTrades && slippage.length ? (
        <>
          <h4 className="review-sub">Extra slippage</h4>
          <table className="review-table" aria-label="Net result with extra slippage">
            <thead>
              <tr>
                <th scope="col">Per side</th>
                <th scope="col">Extra cost</th>
                <th scope="col">Net P&amp;L</th>
                <th scope="col">Profit factor</th>
              </tr>
            </thead>
            <tbody>
              {slippage.map((row) => (
                <tr key={row.bps_per_side} data-cost-slippage-bps={row.bps_per_side}>
                  <th scope="row">+{row.bps_per_side} bp</th>
                  <td>{costAbs(row.extra_cost)}</td>
                  <td className={toneClass(finite(row.net))}>{costMoney(row.net)}</td>
                  <td>{costFactor(row.profit_factor, row.losses, row.wins)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
      {skipped > 0 ? (
        <p className="muted small">
          {`${skipped} ${skipped === 1 ? "close has" : "closes have"} no valid prices for the slippage test.`}
        </p>
      ) : null}
      {share ? <p className="muted small">{share}</p> : null}
      <p className="muted small review-note">{summary.note}</p>
    </section>
  );
}
