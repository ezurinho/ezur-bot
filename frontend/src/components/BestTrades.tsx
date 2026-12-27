import { formatValue, sideLabel, toFinite } from "../utils";

type Trade = Record<string, unknown>;

export interface TradeRow {
  key: string;
  symbol: string;
  side: string;
  closed: string | null;
  pnl: number;
  r: number | null;
}

function rows(trades: Trade[]): TradeRow[] {
  const out: TradeRow[] = [];
  for (const trade of trades) {
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) continue;
    const r = toFinite(trade.r_multiple);
    out.push({
      key: `${String(trade.symbol ?? "")}:${String(trade.closed_ts ?? "")}:${pnl}`,
      symbol: String(trade.symbol ?? "?"),
      side: String(trade.side ?? ""),
      closed: trade.closed_ts ? String(trade.closed_ts).slice(0, 10) : null,
      pnl,
      r,
    });
  }
  return out;
}

/** The three best and the three worst closed trades by money. */
export function bestAndWorst(trades: Trade[]): { best: TradeRow[]; worst: TradeRow[] } {
  const list = rows(trades).sort((left, right) => right.pnl - left.pnl);
  const losers = list.filter((row) => row.pnl < 0).slice(-3).reverse();
  return { best: list.slice(0, 3), worst: losers };
}

export function BestTrades({
  trades,
  loading,
  error,
}: {
  trades: Trade[] | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (error) return <p className="empty">Could not load the trades.</p>;
  if (loading || trades === null) return <p className="empty">Loading…</p>;
  const { best, worst } = bestAndWorst(trades);
  if (!best.length) return <p className="empty">No measured closes yet.</p>;
  const block = (title: string, list: TradeRow[], tone: string) => (
    <div className="best-trades-block">
      <h4>{title}</h4>
      <ol>
        {list.map((row) => (
          <li key={row.key} data-best-trade={title.toLowerCase()}>
            <span className="mono">
              {row.symbol} {sideLabel(row.side)}
            </span>
            <span className="best-trades-date">{row.closed ?? "—"}</span>
            <span className={`mono ${tone}`}>
              {row.pnl > 0 ? "+" : ""}
              {formatValue(row.pnl, "price", 2)}
              {row.r === null ? "" : ` · ${row.r > 0 ? "+" : ""}${row.r.toFixed(2)}R`}
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
  return (
    <section className="card" data-best-trades>
      <header className="card-header">
        <h3>Best and worst trades</h3>
        <span className="badge">by money</span>
      </header>
      <div className="best-trades-grid">
        {block("Best", best, "tone-good")}
        {block("Worst", worst, "tone-bad")}
      </div>
    </section>
  );
}
