import { useMemo, useState } from "react";

type Trade = Record<string, unknown>;

export interface PairRow {
  symbol: string;
  trades: number;
  wins: number;
  losses: number;
  net: number;
}

const WIDTH = 760;
const ROW = 38;
const PAD = { top: 16, right: 84, bottom: 26, left: 96 };

function money(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
}

/** A close belongs to the calendar day the user sees, not a UTC slice. */
export function tradeDay(trade: Trade): string | null {
  const raw = trade.closed_ts;
  if (raw === null || raw === undefined || raw === "") return null;
  const date = new Date(String(raw));
  if (Number.isNaN(date.getTime())) return null;
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/** Keep closes inside the closed range. Empty bounds mean no limit. */
export function filterPairTrades(trades: Trade[], from: string, to: string): Trade[] {
  if (!from && !to) return trades;
  return trades.filter((trade) => {
    const day = tradeDay(trade);
    if (!day) return false;
    if (from && day < from) return false;
    if (to && day > to) return false;
    return true;
  });
}

/** Net result by traded pair. A missing pnl_net is not a zero. */
export function pairRows(trades: Trade[]): PairRow[] {
  const rows = new Map<string, PairRow>();
  for (const trade of trades) {
    const symbol = String(trade.symbol ?? "").trim();
    const raw = trade.pnl_net;
    if (raw === null || raw === undefined || raw === "") continue;
    const net = Number(raw);
    if (!symbol || !Number.isFinite(net)) continue;
    const current = rows.get(symbol) ?? { symbol, trades: 0, wins: 0, losses: 0, net: 0 };
    current.trades += 1;
    current.net += net;
    if (net > 0) current.wins += 1;
    if (net < 0) current.losses += 1;
    rows.set(symbol, current);
  }
  return [...rows.values()].sort((a, b) => b.net - a.net || a.symbol.localeCompare(b.symbol));
}

/** Plain horizontal bars: no gradient, no shadow, one line per pair. */
export function PairPerformance({ trades }: { trades: Trade[] }) {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const invalid = Boolean(from && to && from > to);
  const rows = useMemo(
    () => (invalid ? [] : pairRows(filterPairTrades(trades, from, to))),
    [trades, from, to, invalid],
  );
  const measured = useMemo(() => pairRows(trades), [trades]);
  const active = Boolean(from || to);

  const start = Math.min(0, ...rows.map((row) => row.net));
  const end = Math.max(0, ...rows.map((row) => row.net));
  const span = end - start || 1;
  const innerW = WIDTH - PAD.left - PAD.right;
  const height = PAD.top + PAD.bottom + Math.max(1, rows.length) * ROW;
  const x = (value: number) => PAD.left + ((value - start) / span) * innerW;
  const zero = x(0);

  return (
    <section className="card pair-panel" aria-label="Result by pair" data-pair-performance>
      <header className="pair-head">
        <div>
          <h3>Result by pair</h3>
          <p className="pair-sub">
            {invalid
              ? "The start date is after the end date."
              : rows.length
                ? `${rows.length} ${rows.length === 1 ? "pair" : "pairs"} with measured closes.`
                : measured.length
                  ? active
                    ? "No measured closes in this range."
                    : "No measured closes yet."
                  : "No measured closes yet."}
          </p>
        </div>
        <div className="pair-range">
          <label>
            <span>From</span>
            <input
              type="date"
              value={from}
              max={to || undefined}
              onChange={(event) => setFrom(event.target.value)}
            />
          </label>
          <label>
            <span>To</span>
            <input
              type="date"
              value={to}
              min={from || undefined}
              onChange={(event) => setTo(event.target.value)}
            />
          </label>
          {active ? (
            <button
              type="button"
              className="btn btn-ghost pair-reset"
              onClick={() => {
                setFrom("");
                setTo("");
              }}
            >
              Show all
            </button>
          ) : null}
        </div>
      </header>
      {rows.length > 0 ? (
        <svg
          className="pair-chart"
          viewBox={`0 0 ${WIDTH} ${height}`}
          role="img"
          aria-label={`Net result by pair: ${rows.map((row) => `${row.symbol} ${money(row.net)}`).join(", ")}`}
        >
          <line className="pair-zero" x1={zero} x2={zero} y1={PAD.top} y2={height - PAD.bottom} />
          {rows.map((row, index) => {
            const y = PAD.top + index * ROW + 8;
            const left = Math.min(zero, x(row.net));
            const width = Math.abs(x(row.net) - zero);
            return (
              <g key={row.symbol} data-pair-row={row.symbol}>
                <text className="pair-label" x={PAD.left - 12} y={y + 14} textAnchor="end">
                  {row.symbol}
                </text>
                <rect
                  className={row.net >= 0 ? "pair-bar pair-bar-good" : "pair-bar pair-bar-bad"}
                  x={left}
                  y={y}
                  width={Math.max(1, width)}
                  height={18}
                />
                <text
                  className={row.net > 0 ? "pair-value tone-good" : row.net < 0 ? "pair-value tone-bad" : "pair-value"}
                  x={WIDTH - PAD.right + 10}
                  y={y + 14}
                >
                  {row.net > 0 ? "+" : ""}
                  {money(row.net)}
                </text>
                <text className="pair-count" x={PAD.left - 12} y={y + 27} textAnchor="end">
                  {row.trades} {row.trades === 1 ? "trade" : "trades"}
                </text>
              </g>
            );
          })}
        </svg>
      ) : (
        <p className="empty" data-pair-empty>
          {invalid
            ? "Choose a start date on or before the end date."
            : active
              ? "No closes in this range. Choose other dates."
              : "There are no measured closes yet."}
        </p>
      )}
      <p className="pair-foot">
        Positive bars are net wins after fees. Negative bars are net losses. Dates use your clock. made by ezur
      </p>
    </section>
  );
}
