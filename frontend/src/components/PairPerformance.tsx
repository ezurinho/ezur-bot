import { useMemo, useState } from "react";

type Trade = Record<string, unknown>;

export interface PairRow {
  symbol: string;
  trades: number;
  wins: number;
  losses: number;
  net: number;
  drawdown: number;
  // Share of the measured range where this pair had an open position.
  // null means the closes carry no open timestamp: unknown, not zero.
  exposure: number | null;
}

const WIDTH = 760;
const ROW = 38;
const PAD = { top: 16, right: 84, bottom: 26, left: 96 };
const CURVE_H = 126;
const CURVE_PAD = { top: 14, right: 14, bottom: 22, left: 48 };

export interface EquityPoint {
  ts: string;
  day: string;
  equity: number;
}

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

const pairRowCache = new WeakMap<Trade[], PairRow[]>();

/** Net result by traded pair. A missing pnl_net is not a zero. */
export function pairRows(trades: Trade[]): PairRow[] {
  const cached = pairRowCache.get(trades);
  if (cached) return cached;
  const rows = new Map<string, PairRow>();
  const closes: { symbol: string; net: number; time: number; index: number }[] = [];
  const spans: { symbol: string; start: number; end: number }[] = [];
  trades.forEach((trade, index) => {
    const symbol = String(trade.symbol ?? "").trim();
    const raw = trade.pnl_net;
    if (raw === null || raw === undefined || raw === "") return;
    const net = Number(raw);
    if (!symbol || !Number.isFinite(net)) return;
    const current = rows.get(symbol) ?? { symbol, trades: 0, wins: 0, losses: 0, net: 0, drawdown: 0, exposure: null };
    current.trades += 1;
    current.net += net;
    if (net > 0) current.wins += 1;
    if (net < 0) current.losses += 1;
    rows.set(symbol, current);
    const stamp = trade.closed_ts;
    if (stamp === null || stamp === undefined || stamp === "") return;
    const time = Date.parse(String(stamp));
    if (!Number.isNaN(time)) closes.push({ symbol, net, time, index });
    const opened = Date.parse(String(trade.opened_ts ?? ""));
    if (!Number.isNaN(opened) && !Number.isNaN(time) && time >= opened) {
      spans.push({ symbol, start: opened, end: time });
    }
  });
  // One pass in close order gives every pair its peak and worst fall. The
  // previous version walked the whole list once per pair on every render.
  const curves = new Map<string, { equity: number; peak: number; worst: number }>();
  closes.sort((a, b) => a.time - b.time || a.index - b.index);
  for (const close of closes) {
    const curve = curves.get(close.symbol) ?? { equity: 0, peak: 0, worst: 0 };
    curve.equity += close.net;
    curve.peak = Math.max(curve.peak, curve.equity);
    curve.worst = Math.max(curve.worst, curve.peak - curve.equity);
    curves.set(close.symbol, curve);
  }
  for (const row of rows.values()) row.drawdown = curves.get(row.symbol)?.worst ?? 0;
  // Exposure is the share of the measured range where the pair held a
  // position. Overlapping trades are merged first: adding their durations
  // counts the same hour twice. Without an open timestamp it stays null.
  if (spans.length) {
    let rangeStart = Infinity;
    let rangeEnd = -Infinity;
    const byPair = new Map<string, { start: number; end: number }[]>();
    for (const span of spans) {
      rangeStart = Math.min(rangeStart, span.start);
      rangeEnd = Math.max(rangeEnd, span.end);
      const list = byPair.get(span.symbol) ?? [];
      list.push({ start: span.start, end: span.end });
      byPair.set(span.symbol, list);
    }
    const range = rangeEnd - rangeStart;
    for (const [symbol, intervals] of byPair) {
      intervals.sort((a, b) => a.start - b.start);
      let covered = 0;
      let current: { start: number; end: number } | null = null;
      for (const interval of intervals) {
        if (!current) {
          current = { start: interval.start, end: interval.end };
          continue;
        }
        if (interval.start <= current.end) {
          current.end = Math.max(current.end, interval.end);
          continue;
        }
        covered += current.end - current.start;
        current = { start: interval.start, end: interval.end };
      }
      if (current) covered += current.end - current.start;
      const row = rows.get(symbol);
      if (row && range > 0) row.exposure = Math.min(1, covered / range);
    }
  }
  const result = [...rows.values()].sort((a, b) => b.net - a.net || a.symbol.localeCompare(b.symbol));
  pairRowCache.set(trades, result);
  return result;
}

/** Deepest fall from a previous realised peak for one pair, in quote money. */
export function pairDrawdown(trades: Trade[], symbol: string): number {
  let peak = 0;
  let worst = 0;
  for (const point of pairEquity(trades, symbol)) {
    peak = Math.max(peak, point.equity);
    worst = Math.max(worst, peak - point.equity);
  }
  return worst;
}

/** Cumulative net result for one pair, oldest close first. */
export function pairEquity(trades: Trade[], symbol: string): EquityPoint[] {
  const ordered = trades
    .map((trade, index) => {
      const raw = trade.pnl_net;
      const stamp = trade.closed_ts;
      if (String(trade.symbol ?? "").trim() !== symbol) return null;
      if (raw === null || raw === undefined || raw === "") return null;
      if (stamp === null || stamp === undefined || stamp === "") return null;
      const net = Number(raw);
      const time = Date.parse(String(stamp));
      if (!Number.isFinite(net) || Number.isNaN(time)) return null;
      return { net, time, index, ts: String(stamp), day: tradeDay(trade) ?? "" };
    })
    .filter((point): point is NonNullable<typeof point> => point !== null)
    .sort((a, b) => a.time - b.time || a.index - b.index);
  let equity = 0;
  return ordered.map((point) => {
    equity += point.net;
    return { ts: point.ts, day: point.day, equity };
  });
}

export interface WeekdayRow {
  day: string;
  net: number;
  closes: number;
}

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** Net result by the local weekday of the close. Empty days stay at zero. */
export function weekdayRows(trades: Trade[]): WeekdayRow[] {
  const rows = WEEKDAYS.map((day) => ({ day, net: 0, closes: 0 }));
  for (const trade of trades) {
    const raw = trade.pnl_net;
    const day = tradeDay(trade);
    if (raw === null || raw === undefined || raw === "" || !day) continue;
    const net = Number(raw);
    const date = new Date(`${day}T12:00:00`);
    if (!Number.isFinite(net) || Number.isNaN(date.getTime())) continue;
    const row = rows[date.getDay()];
    row.net += net;
    row.closes += 1;
  }
  return rows;
}

export interface HourRow {
  hour: number;
  net: number;
  closes: number;
}

/** Net result by the local hour of the close. Empty hours stay at zero. */
export function hourRows(trades: Trade[]): HourRow[] {
  const rows = Array.from({ length: 24 }, (_, hour) => ({ hour, net: 0, closes: 0 }));
  for (const trade of trades) {
    const raw = trade.pnl_net;
    const stamp = trade.closed_ts;
    if (raw === null || raw === undefined || raw === "") continue;
    if (stamp === null || stamp === undefined || stamp === "") continue;
    const net = Number(raw);
    const date = new Date(String(stamp));
    if (!Number.isFinite(net) || Number.isNaN(date.getTime())) continue;
    const row = rows[date.getHours()];
    row.net += net;
    row.closes += 1;
  }
  return rows;
}

export interface PairLeaders {
  best: PairRow | null;
  worst: PairRow | null;
  resilient: { row: PairRow; ratio: number } | null;
}

export interface LossStreak {
  symbol: string;
  count: number;
}

/** The longest run of losing closes for any pair in the current range. */
export function worstLossStreak(trades: Trade[]): LossStreak | null {
  const closes = trades
    .map((trade, index) => {
      const symbol = String(trade.symbol ?? "").trim();
      const raw = trade.pnl_net;
      const stamp = trade.closed_ts;
      if (!symbol || raw === null || raw === undefined || raw === "") return null;
      if (stamp === null || stamp === undefined || stamp === "") return null;
      const net = Number(raw);
      const time = Date.parse(String(stamp));
      if (!Number.isFinite(net) || Number.isNaN(time)) return null;
      return { symbol, net, time, index };
    })
    .filter((point): point is NonNullable<typeof point> => point !== null)
    .sort((a, b) => a.time - b.time || a.index - b.index);
  const runs = new Map<string, number>();
  let worst: LossStreak | null = null;
  for (const close of closes) {
    const count = close.net < 0 ? (runs.get(close.symbol) ?? 0) + 1 : 0;
    runs.set(close.symbol, count);
    if (count >= 2 && (!worst || count > worst.count)) worst = { symbol: close.symbol, count };
  }
  return worst;
}

/** Best, worst and best net result per unit of drawdown. No drawdown means no ratio. */
export function pairLeaders(rows: PairRow[]): PairLeaders {
  if (!rows.length) return { best: null, worst: null, resilient: null };
  const best = rows.reduce((left, right) => (right.net > left.net ? right : left));
  const worst = rows.reduce((left, right) => (right.net < left.net ? right : left));
  let resilient: PairLeaders["resilient"] = null;
  for (const row of rows) {
    if (row.net <= 0 || row.drawdown <= 0) continue;
    const ratio = row.net / row.drawdown;
    if (!resilient || ratio > resilient.ratio) resilient = { row, ratio };
  }
  return { best, worst, resilient };
}

/** Plain horizontal bars: no gradient, no shadow, one line per pair. */
export function PairPerformance({ trades }: { trades: Trade[] }) {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const invalid = Boolean(from && to && from > to);
  const filtered = useMemo(
    () => (invalid ? [] : filterPairTrades(trades, from, to)),
    [trades, from, to, invalid],
  );
  const rows = useMemo(() => pairRows(filtered), [filtered]);
  const measured = useMemo(() => pairRows(trades), [trades]);
  const leaders = useMemo(() => pairLeaders(rows), [rows]);
  const lossStreak = useMemo(() => worstLossStreak(filtered), [filtered]);
  const weekdays = useMemo(() => weekdayRows(filtered), [filtered]);
  const bestWeekday = weekdays.reduce<WeekdayRow | null>(
    (best, row) => (row.closes > 0 && (!best || row.net > best.net) ? row : best),
    null,
  );
  const weekdayHigh = Math.max(0, ...weekdays.map((row) => Math.abs(row.net)));
  const hours = useMemo(() => hourRows(filtered), [filtered]);
  const hourHigh = Math.max(0, ...hours.map((row) => Math.abs(row.net)));
  const bestHour = hours.reduce<HourRow | null>(
    (best, row) => (row.closes > 0 && (!best || row.net > best.net) ? row : best),
    null,
  );
  const active = Boolean(from || to);
  const selected = rows.some((row) => row.symbol === picked)
    ? picked
    : rows[0]?.symbol ?? null;
  const curve = useMemo(
    () => (selected ? pairEquity(filtered, selected) : []),
    [filtered, selected],
  );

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
      {rows.length === 1 ? (
        <div className="pair-leaders" data-pair-leaders data-pair-single>
          <article>
            <span>Only one pair</span>
            <b>{rows[0].symbol} {rows[0].net > 0 ? "+" : ""}{money(rows[0].net)}</b>
            <small>
              {rows[0].trades} {rows[0].trades === 1 ? "close" : "closes"}
              {rows[0].exposure != null ? ` · ${Math.round(rows[0].exposure * 100)}% in market` : ""}
            </small>
          </article>
        </div>
      ) : leaders.best && leaders.worst ? (
        <div className="pair-leaders" data-pair-leaders>
          <article>
            <span>Best net</span>
            <b>{leaders.best.symbol} {leaders.best.net > 0 ? "+" : ""}{money(leaders.best.net)}</b>
            <small>{leaders.best.trades} {leaders.best.trades === 1 ? "close" : "closes"}</small>
          </article>
          <article>
            <span>Worst net</span>
            <b>{leaders.worst.symbol} {leaders.worst.net > 0 ? "+" : ""}{money(leaders.worst.net)}</b>
            <small>{leaders.worst.trades} {leaders.worst.trades === 1 ? "close" : "closes"}</small>
          </article>
          <article>
            <span>Most resilient</span>
            {leaders.resilient ? (
              <>
                <b>{leaders.resilient.row.symbol} {leaders.resilient.ratio.toFixed(2)}×</b>
                <small>net result per unit of drawdown</small>
              </>
            ) : (
              <>
                <b>none</b>
                <small>No pair has a win and a drawdown.</small>
              </>
            )}
          </article>
        </div>
      ) : null}
      {lossStreak ? (
        <p className="pair-streak" data-pair-loss-streak>
          Longest losing streak: <b>{lossStreak.symbol}</b>, {lossStreak.count} closes.
        </p>
      ) : null}
      {weekdays.some((row) => row.closes > 0) ? (
        <div className="pair-weekdays" data-pair-weekdays>
          <h4>Net result by weekday {bestWeekday ? <b data-pair-best-weekday>best {bestWeekday.day} {money(bestWeekday.net)}</b> : null}</h4>
          <svg
            viewBox="0 0 560 126"
            role="img"
            aria-label={`Net result by weekday: ${weekdays.map((row) => `${row.day} ${money(row.net)}`).join(", ")}`}
          >
            <line className="pair-zero" x1="34" x2="548" y1="84" y2="84" />
            {weekdays.map((row, index) => {
              const height = weekdayHigh ? (Math.abs(row.net) / weekdayHigh) * 58 : 0;
              const x = 46 + index * 72;
              const y = row.net >= 0 ? 84 - height : 84;
              return (
                <g key={row.day} data-pair-weekday={row.day}>
                  <rect
                    className={row.net < 0 ? "pair-weekday-bar tone-bad" : "pair-weekday-bar"}
                    x={x}
                    y={y}
                    width="34"
                    height={height}
                  />
                  <text className="pair-count" x={x + 17} y="101" textAnchor="middle">{row.day}</text>
                  <text className={row.net < 0 ? "pair-count tone-bad" : "pair-count"}
                    x={x + 17} y="116" textAnchor="middle">{money(row.net)}</text>
                </g>
              );
            })}
          </svg>
        </div>
      ) : null}
      {hours.some((row) => row.closes > 0) ? (
        <div className="pair-weekdays" data-pair-hours>
          <h4>Net result by hour</h4>
          {bestHour ? (
            <p className="pair-sub" data-pair-best-hour>
              Best hour: {String(bestHour.hour).padStart(2, "0")}:00, {money(bestHour.net)}.
            </p>
          ) : null}
          <svg
            viewBox="0 0 560 126"
            role="img"
            aria-label={`Net result by hour: ${hours.map((row) => `${row.hour} ${money(row.net)}`).join(", ")}`}
          >
            <line className="pair-zero" x1="22" x2="548" y1="84" y2="84" />
            {hours.map((row, index) => {
              const height = hourHigh ? (Math.abs(row.net) / hourHigh) * 58 : 0;
              const x = 24 + index * 22;
              const y = row.net >= 0 ? 84 - height : 84;
              return (
                <g key={row.hour} data-pair-hour={row.hour}>
                  <rect
                    className={row.net < 0 ? "pair-weekday-bar tone-bad" : "pair-weekday-bar"}
                    x={x}
                    y={y}
                    width="12"
                    height={height}
                  />
                  {row.hour % 3 === 0 ? (
                    <text className="pair-count" x={x + 6} y="101" textAnchor="middle">{row.hour}</text>
                  ) : null}
                </g>
              );
            })}
            <text className="pair-count" x="280" y="116" textAnchor="middle">local hour</text>
          </svg>
        </div>
      ) : null}
      {rows.length > 0 ? (
        <svg
          className="pair-chart"
          viewBox={`0 0 ${WIDTH} ${height}`}
          role="img"
          aria-label={`Net result by pair: ${rows.map((row) => `${row.symbol} ${money(row.net)}, drawdown ${money(row.drawdown)}${row.exposure != null ? `, ${Math.round(row.exposure * 100)}% in market` : ""}`).join(", ")}`}
        >
          <line className="pair-zero" x1={zero} x2={zero} y1={PAD.top} y2={height - PAD.bottom} />
          {rows.map((row, index) => {
            const y = PAD.top + index * ROW + 8;
            const left = Math.min(zero, x(row.net));
            const width = Math.abs(x(row.net) - zero);
            return (
              <g
                key={row.symbol}
                data-pair-row={row.symbol}
                className="pair-row"
                role="button"
                tabIndex={0}
                aria-pressed={selected === row.symbol}
                aria-label={`Show equity for ${row.symbol}`}
                onClick={() => setPicked(row.symbol)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    setPicked(row.symbol);
                  }
                }}
              >
                <rect
                  className="pair-hit"
                  x={PAD.left - 92}
                  y={y - 6}
                  width={WIDTH - PAD.left + 84}
                  height={ROW - 2}
                />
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
                  {row.exposure != null ? ` · ${Math.round(row.exposure * 100)}%` : ""}
                </text>
                <text
                  className={row.drawdown > 0 ? "pair-dd tone-bad" : "pair-dd"}
                  x={WIDTH - PAD.right + 10}
                  y={y + 27}
                >
                  DD {money(row.drawdown)}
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
      {selected && curve.length > 0 ? (
        <div className="pair-curve-box" data-pair-curve={selected}>
          <div className="pair-curve-head">
            <h4>{"Equity · "}{selected}</h4>
            <span className={curve[curve.length - 1].equity >= 0 ? "tone-good" : "tone-bad"}>
              {curve[curve.length - 1].equity > 0 ? "+" : ""}
              {money(curve[curve.length - 1].equity)}
            </span>
          </div>
          {(() => {
            const innerW = WIDTH - CURVE_PAD.left - CURVE_PAD.right;
            const values = curve.map((point) => point.equity);
            const low = Math.min(0, ...values);
            const high = Math.max(0, ...values);
            const span = high - low || 1;
            const x = (index: number) => CURVE_PAD.left
              + (curve.length === 1 ? innerW / 2 : (index / (curve.length - 1)) * innerW);
            const y = (value: number) => CURVE_H - CURVE_PAD.bottom
              - ((value - low) / span) * (CURVE_H - CURVE_PAD.top - CURVE_PAD.bottom);
            const points = curve.map((point, index) => `${x(index)},${y(point.equity)}`).join(" ");
            return (
              <svg
                className="pair-curve"
                viewBox={`0 0 ${WIDTH} ${CURVE_H}`}
                role="img"
                aria-label={`Equity for ${selected}: ${curve.map((point) => money(point.equity)).join(", ")}`}
              >
                <line className="pair-zero" x1={CURVE_PAD.left} x2={WIDTH - CURVE_PAD.right}
                  y1={y(0)} y2={y(0)} />
                <polyline className="pair-curve-line" points={points} />
                {curve.length === 1 ? (
                  <circle className="pair-curve-dot" cx={x(0)} cy={y(curve[0].equity)} r={3} />
                ) : null}
                <text className="pair-count" x={CURVE_PAD.left} y={CURVE_H - 5}>
                  {curve[0].day}
                </text>
                <text className="pair-count" x={WIDTH - CURVE_PAD.right} y={CURVE_H - 5}
                  textAnchor="end">
                  {curve[curve.length - 1].day}
                </text>
                <text className="pair-count" x={4} y={y(high) + 4}>{money(high)}</text>
                <text className="pair-count" x={4} y={y(low) + 4}>{money(low)}</text>
              </svg>
            );
          })()}
        </div>
      ) : null}
      <p className="pair-foot">
        Positive bars are net wins after fees. Negative bars are net losses. DD is the deepest fall from a previous net peak. The percentage after the closes is the share of the range with an open position. Recovery is the net result divided by DD. Pick a pair to see its realised equity. Dates use your clock. made by ezur
      </p>
    </section>
  );
}
