import { useMemo } from "react";
import { formatValue } from "../utils";

export interface HoldBucket {
  key: string;
  label: string;
  upper_minutes?: number | null;
  trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  pnl_net: number;
  expectancy_r: number;
}

/** A band needs a real sample before it can be called the strongest. */
export const MIN_HOLD_BUCKET_TRADES = 5;

export interface HoldSummary {
  total: number;
  covered: number;
  busiest: HoldBucket | null;
  strongest: HoldBucket | null;
}

/** Read the fixed server bands without inventing a missing row. */
export function holdBucketRows(buckets: HoldBucket[] | undefined): HoldBucket[] {
  return (buckets ?? [])
    .map((row) => ({
      ...row,
      trades: Number(row.trades),
      wins: Number(row.wins),
      losses: Number(row.losses),
      win_rate: Number(row.win_rate),
      pnl_net: Number(row.pnl_net),
      expectancy_r: Number(row.expectancy_r),
    }))
    .filter(
      (row) =>
        row.label &&
        Number.isFinite(row.trades) &&
        row.trades >= 0 &&
        Number.isFinite(row.win_rate) &&
        Number.isFinite(row.pnl_net),
    );
}

export function holdSummary(buckets: HoldBucket[] | undefined): HoldSummary {
  const rows = holdBucketRows(buckets);
  const used = rows.filter((row) => row.trades > 0);
  const busiest = used.reduce<HoldBucket | null>(
    (best, row) => (!best || row.trades > best.trades ? row : best),
    null,
  );
  const strongest = used
    .filter((row) => row.trades >= MIN_HOLD_BUCKET_TRADES && row.pnl_net > 0)
    .reduce<HoldBucket | null>(
      (best, row) =>
        !best ||
        row.pnl_net > best.pnl_net ||
        (row.pnl_net === best.pnl_net && row.trades > best.trades)
          ? row
          : best,
      null,
    );
  return {
    total: used.reduce((sum, row) => sum + row.trades, 0),
    covered: used.length,
    busiest,
    strongest,
  };
}

function money(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 0)}`;
}

export function HoldTimeBands({ buckets }: { buckets: HoldBucket[] | undefined }) {
  const rows = useMemo(() => holdBucketRows(buckets), [buckets]);
  const summary = useMemo(() => holdSummary(rows), [rows]);
  const used = rows.filter((row) => row.trades > 0);
  const peak = Math.max(1, ...used.map((row) => row.trades));

  if (summary.total === 0) {
    return (
      <section className="card hold-card" data-hold-time>
        <header className="card-header">
          <h3>Time in trade</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">No closed trade has a measured duration yet.</p>
        <p className="muted small">
          A closed paper trade is needed before the bands can show anything. Negative
          durations are reported by the warning above, not placed in a band.
        </p>
      </section>
    );
  }

  return (
    <section className="card hold-card" data-hold-time>
      <header className="card-header">
        <h3>Time in trade</h3>
        <span className="badge" data-hold-total>
          {summary.total} {summary.total === 1 ? "trade" : "trades"} · {summary.covered} of{" "}
          {rows.length} bands
        </span>
      </header>
      <div className="hold-kpis">
        <div className="hold-kpi">
          <span>Most trades</span>
          <b>{summary.busiest ? summary.busiest.label : "—"}</b>
          <small>{summary.busiest ? `${summary.busiest.trades} closed` : "no sample"}</small>
        </div>
        <div className="hold-kpi">
          <span>Strongest net result</span>
          <b
            className={
              summary.strongest
                ? summary.strongest.pnl_net >= 0
                  ? "tone-good"
                  : "tone-bad"
                : "muted"
            }
          >
            {summary.strongest ? summary.strongest.label : "no band with 5 trades"}
          </b>
          <small>
            {summary.strongest
              ? `${money(summary.strongest.pnl_net)} · ${summary.strongest.trades} trades`
              : `At least ${MIN_HOLD_BUCKET_TRADES} trades are needed`}
          </small>
        </div>
      </div>
      <ul className="hold-bars" aria-hidden="true">
        {rows.map((row) => {
          const width = row.trades === 0 ? 0 : Math.max(4, (row.trades / peak) * 100);
          const pct = Math.round(row.win_rate * 100);
          return (
            <li key={row.key} data-hold-band={row.key} data-trades={row.trades}>
              <span className="hold-label">{row.label}</span>
              <i className="hold-track">
                <b
                  className={row.pnl_net > 0 ? "hold-fill good" : row.pnl_net < 0 ? "hold-fill bad" : "hold-fill"}
                  style={{ width: `${width}%` }}
                />
              </i>
              <span className="hold-count">
                {row.trades} · {pct}% win
              </span>
              <span className={row.pnl_net > 0 ? "hold-money tone-good" : row.pnl_net < 0 ? "hold-money tone-bad" : "hold-money"}>
                {money(row.pnl_net)}
              </span>
            </li>
          );
        })}
      </ul>
      <table className="sr-only">
        <caption>Time in trade: count, win rate, net result and expectancy for each band</caption>
        <thead>
          <tr>
            <th scope="col">Band</th>
            <th scope="col">Trades</th>
            <th scope="col">Win rate</th>
            <th scope="col">Net result</th>
            <th scope="col">Expectancy R</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row">{row.label}</th>
              <td>{row.trades}</td>
              <td>{Math.round(row.win_rate * 100)}%</td>
              <td>{money(row.pnl_net)}</td>
              <td>{formatValue(row.expectancy_r, "ratio")}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small hold-note" data-hold-note>
        {summary.strongest
          ? `The strongest band by net result is ${summary.strongest.label}, with ${summary.strongest.trades} trades. This describes the sample; it does not prove that a longer or shorter hold causes the result.`
          : `No band has ${MIN_HOLD_BUCKET_TRADES} trades and a positive net result yet, so no band is named the strongest. The bars still show the record.`}
        {" "}A short hold can be a stop, so duration is an outcome as well as a choice.
        {" "}Paper data only. made by ezur.
      </p>
    </section>
  );
}
