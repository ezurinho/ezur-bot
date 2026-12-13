import { Fragment, useMemo } from "react";
import type { CSSProperties } from "react";
import { formatValue } from "../utils";

export interface ClockBucket {
  trades: number;
  wins?: number;
  losses?: number;
  win_rate: number;
  pnl_net: number;
  expectancy_r: number;
}

/** A slot needs a real sample before it can be named the best or the worst. */
export const CLOCK_MIN_TRADES = 5;

export const CLOCK_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] as const;

export const CLOCK_HOURS = Array.from({ length: 24 }, (_, hour) =>
  String(hour).padStart(2, "0"),
);

export interface ClockCell {
  key: string;
  day: number;
  hour: number;
  bucket: ClockBucket;
}

/**
 * Read the server grid without inventing a slot.
 *
 * The key is `weekday-hour` with Monday at zero and the hour on the session
 * clock. A key outside that shape is skipped: it is not a slot the grid can
 * place, and forcing it into a cell would move a trade to another hour.
 */
export function clockCells(
  rows: Record<string, ClockBucket> | undefined,
): ClockCell[] {
  const cells: ClockCell[] = [];
  for (const [key, raw] of Object.entries(rows ?? {})) {
    const match = /^([0-6])-(\d{2})$/.exec(key);
    if (!match) continue;
    const hour = Number(match[2]);
    const trades = Number(raw.trades);
    const winRate = Number(raw.win_rate);
    const pnl = Number(raw.pnl_net);
    if (hour > 23) continue;
    if (!Number.isFinite(trades) || trades < 0) continue;
    if (!Number.isFinite(winRate) || !Number.isFinite(pnl)) continue;
    cells.push({
      key,
      day: Number(match[1]),
      hour,
      bucket: {
        ...raw,
        trades,
        win_rate: winRate,
        pnl_net: pnl,
        expectancy_r: Number(raw.expectancy_r),
      },
    });
  }
  return cells.sort((a, b) => a.day - b.day || a.hour - b.hour);
}

export interface ClockSummary {
  total: number;
  days: number;
  busiest: ClockCell | null;
  best: ClockCell | null;
  worst: ClockCell | null;
}

/**
 * The summary speaks only about the sample in front of it.
 *
 * The busiest slot always has trades. The best and the worst need five closed
 * trades and the matching sign, so a single lucky hour is not called the edge.
 */
export function clockSummary(cells: ClockCell[]): ClockSummary {
  const used = cells.filter((cell) => cell.bucket.trades > 0);
  const eligible = used.filter((cell) => cell.bucket.trades >= CLOCK_MIN_TRADES);
  const busiest = used.reduce<ClockCell | null>(
    (best, cell) =>
      !best ||
      cell.bucket.trades > best.bucket.trades ||
      (cell.bucket.trades === best.bucket.trades && cell.key < best.key)
        ? cell
        : best,
    null,
  );
  const best = eligible
    .filter((cell) => cell.bucket.pnl_net > 0)
    .reduce<ClockCell | null>(
      (top, cell) =>
        !top ||
        cell.bucket.pnl_net > top.bucket.pnl_net ||
        (cell.bucket.pnl_net === top.bucket.pnl_net &&
          cell.bucket.trades > top.bucket.trades)
          ? cell
          : top,
      null,
    );
  const worst = eligible
    .filter((cell) => cell.bucket.pnl_net < 0)
    .reduce<ClockCell | null>(
      (bottom, cell) =>
        !bottom ||
        cell.bucket.pnl_net < bottom.bucket.pnl_net ||
        (cell.bucket.pnl_net === bottom.bucket.pnl_net &&
          cell.bucket.trades > bottom.bucket.trades)
          ? cell
          : bottom,
      null,
    );
  return {
    total: used.reduce((sum, cell) => sum + cell.bucket.trades, 0),
    days: new Set(used.map((cell) => cell.day)).size,
    busiest,
    best,
    worst,
  };
}

export function clockSlotName(cell: ClockCell): string {
  return `${CLOCK_DAYS[cell.day]} ${CLOCK_HOURS[cell.hour]}:00`;
}

function money(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 0)}`;
}

export function ClockHeatmap({
  rows,
  timezone,
}: {
  rows: Record<string, ClockBucket> | undefined;
  timezone?: string;
}) {
  const cells = useMemo(() => clockCells(rows), [rows]);
  const summary = useMemo(() => clockSummary(cells), [cells]);
  const used = cells.filter((cell) => cell.bucket.trades > 0);
  const peak = Math.max(1, ...used.map((cell) => Math.abs(cell.bucket.pnl_net)));
  const byKey = new Map(cells.map((cell) => [cell.key, cell]));
  const zone = timezone ? `the session clock (${timezone})` : "the session clock";

  if (summary.total === 0) {
    return (
      <section className="card clock-card" data-clock-heatmap>
        <header className="card-header">
          <h3>Session clock</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">No closed trade by weekday and hour yet.</p>
        <p className="muted small">
          The grid fills when a paper trade closes. An empty slot stays empty; it is
          not a zero. Hours use {zone}, not your machine clock.
        </p>
      </section>
    );
  }

  return (
    <section className="card clock-card" data-clock-heatmap>
      <header className="card-header">
        <h3>Session clock</h3>
        <span className="badge" data-clock-total>
          {summary.total} {summary.total === 1 ? "trade" : "trades"} · {summary.days} of 7
          days
        </span>
      </header>
      <p className="muted small">
        Each cell is one weekday and hour on {zone}. A stronger border marks a slot
        with {CLOCK_MIN_TRADES} trades or more. A cell with no close stays empty.
      </p>
      <div className="clock-grid" aria-hidden="true">
        <span className="clock-corner" />
        {CLOCK_HOURS.map((hour, index) => (
          <span className="clock-hour" key={`hour-${hour}`}>
            {index % 3 === 0 ? hour : ""}
          </span>
        ))}
        {CLOCK_DAYS.map((label, day) => (
          <Fragment key={label}>
            <span className="clock-day">{label}</span>
            {CLOCK_HOURS.map((_, hour) => {
              const key = `${day}-${String(hour).padStart(2, "0")}`;
              const cell = byKey.get(key);
              const bucket = cell?.bucket;
              const trades = bucket?.trades ?? 0;
              const pnl = bucket?.pnl_net ?? 0;
              const tone = trades === 0 ? "empty" : pnl > 0 ? "up" : pnl < 0 ? "down" : "flat";
              const alpha =
                trades === 0 ? 0 : pnl === 0 ? 12 : 18 + Math.round((60 * Math.abs(pnl)) / peak);
              const style = { "--clock-alpha": `${alpha}%` } as CSSProperties;
              return (
                <span
                  key={key}
                  className="clock-cell"
                  data-clock-cell={key}
                  data-tone={tone}
                  data-trades={trades}
                  data-sample={trades >= CLOCK_MIN_TRADES ? "enough" : "low"}
                  style={style}
                  title={
                    trades === 0
                      ? `${CLOCK_DAYS[day]} ${String(hour).padStart(2, "0")}:00 · no closed trades`
                      : `${CLOCK_DAYS[day]} ${String(hour).padStart(2, "0")}:00 · ${trades} ${
                          trades === 1 ? "trade" : "trades"
                        } · ${money(pnl)} · ${Math.round((bucket?.win_rate ?? 0) * 100)}% win`
                  }
                />
              );
            })}
          </Fragment>
        ))}
      </div>
      <div className="clock-kpis">
        <div className="clock-kpi">
          <span>Most trades</span>
          <b>{summary.busiest ? clockSlotName(summary.busiest) : "—"}</b>
          <small>{summary.busiest ? `${summary.busiest.bucket.trades} closed` : "no sample"}</small>
        </div>
        <div className="clock-kpi">
          <span>Best net result</span>
          <b
            className={
              summary.best
                ? summary.best.bucket.pnl_net >= 0
                  ? "tone-good"
                  : "tone-bad"
                : "muted"
            }
          >
            {summary.best ? clockSlotName(summary.best) : `no slot with ${CLOCK_MIN_TRADES} trades`}
          </b>
          <small>
            {summary.best
              ? `${money(summary.best.bucket.pnl_net)} · ${summary.best.bucket.trades} trades`
              : "At least five trades and a positive result are needed"}
          </small>
        </div>
        <div className="clock-kpi">
          <span>Worst net result</span>
          <b className={summary.worst ? "tone-bad" : "muted"}>
            {summary.worst ? clockSlotName(summary.worst) : `no slot with ${CLOCK_MIN_TRADES} trades`}
          </b>
          <small>
            {summary.worst
              ? `${money(summary.worst.bucket.pnl_net)} · ${summary.worst.bucket.trades} trades`
              : "At least five trades and a negative result are needed"}
          </small>
        </div>
      </div>
      <p className="muted small" data-clock-note>
        {summary.best
          ? `The best slot by net result is ${clockSlotName(summary.best)}, with ${
              summary.best.bucket.trades
            } trades. `
          : `No slot has ${CLOCK_MIN_TRADES} trades and a positive net result yet, so no slot is named the best. `}
        {summary.worst
          ? `The worst is ${clockSlotName(summary.worst)}, with ${summary.worst.bucket.trades} trades. `
          : ""}
        This describes the paper record; it does not say the next session repeats it.
        A slot can be quiet for a reason, so read the count before the colour. made by
        ezur.
      </p>
      <table className="sr-only">
        <caption>
          Session clock: closed trades by weekday and hour, with win rate, net result
          and expectancy R
        </caption>
        <thead>
          <tr>
            <th scope="col">Day</th>
            <th scope="col">Hour</th>
            <th scope="col">Trades</th>
            <th scope="col">Win rate</th>
            <th scope="col">Net result</th>
            <th scope="col">Expectancy R</th>
          </tr>
        </thead>
        <tbody>
          {used.map((cell) => (
            <tr key={cell.key}>
              <th scope="row">{CLOCK_DAYS[cell.day]}</th>
              <td>{CLOCK_HOURS[cell.hour]}:00</td>
              <td>{cell.bucket.trades}</td>
              <td>{Math.round(cell.bucket.win_rate * 100)}%</td>
              <td>{money(cell.bucket.pnl_net)}</td>
              <td>{formatValue(cell.bucket.expectancy_r, "ratio")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
