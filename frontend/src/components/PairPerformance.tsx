import { useMemo } from "react";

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
  const rows = useMemo(() => pairRows(trades), [trades]);

  if (rows.length === 0) {
    return (
      <section className="card pair-panel" aria-label="Result by pair" data-pair-performance>
        <header className="pair-head">
          <div>
            <h3>Result by pair</h3>
            <p className="pair-sub">Net result of the measured closes on each pair.</p>
          </div>
        </header>
        <p className="empty">No measured closes yet.</p>
      </section>
    );
  }

  const low = Math.min(0, ...rows.map((row) => row.net));
  const high = Math.max(0, ...rows.map((row) => row.net));
  const span = high - low || 1;
  const innerW = WIDTH - PAD.left - PAD.right;
  const height = PAD.top + PAD.bottom + rows.length * ROW;
  const x = (value: number) => PAD.left + ((value - low) / span) * innerW;
  const zero = x(0);

  return (
    <section className="card pair-panel" aria-label="Result by pair" data-pair-performance>
      <header className="pair-head">
        <div>
          <h3>Result by pair</h3>
          <p className="pair-sub">
            {rows.length} {rows.length === 1 ? "pair" : "pairs"} with measured closes.
          </p>
        </div>
      </header>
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
      <p className="pair-foot">Positive bars are net wins after fees. Negative bars are net losses. made by ezur</p>
    </section>
  );
}
