import { useMemo } from "react";
import { buildRecordCurve, scaleSeries, type TradeLike } from "../recordCurve";

const WIDTH = 600;
const HEIGHT = 150;
const BAR_DAYS = 14;

function money(value: number): string {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}$${Math.abs(value).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function hold(value: number | null): string {
  if (value === null) return "—";
  if (value >= 60) return `${(value / 60).toLocaleString(undefined, { maximumFractionDigits: 1 })} h`;
  return `${Math.round(value)} min`;
}

function pct(value: number | null): string {
  if (value === null) return "—";
  return `${value.toLocaleString(undefined, { maximumFractionDigits: 1 })}%`;
}

function linePath(points: { x: number; y: number }[]): string {
  return points.map((point, index) => `${index === 0 ? "M" : "L"}${point.x.toFixed(1)} ${point.y.toFixed(1)}`).join(" ");
}

/**
 * The Record page's chart card: equity curve after fees, daily P/L bars, and
 * the four numbers that answer "how am I doing": net, win rate, worst trade,
 * max drawdown. Built only from the closed rows the page already loaded.
 */
export function RecordPerformance({ rows, loaded }: { rows: TradeLike[]; loaded: boolean }) {
  const curve = useMemo(() => buildRecordCurve(rows), [rows]);
  const scaled = useMemo(
    () => scaleSeries(curve.points.map((point) => point.equity), WIDTH, HEIGHT),
    [curve.points],
  );
  const stats = curve.stats;

  if (!loaded) {
    return (
      <section className="card record-chart-card" data-record-chart="loading">
        <p className="empty">Reading the record…</p>
      </section>
    );
  }
  if (stats.trades === 0) {
    return (
      <section className="card record-chart-card record-empty" data-record-chart="empty">
        <h3>No closed trades yet</h3>
        <p className="muted small">
          The bot is in paper mode. When it closes its first trade it shows here: the equity
          curve, the daily result and the win rate. Nothing is invented before that.
        </p>
      </section>
    );
  }
  if (stats.measured === 0) {
    return (
      <section className="card record-chart-card" data-record-chart="unmeasured">
        <h3>{stats.trades} closed trades without a measured result</h3>
        <p className="muted small">They are listed below; there is no P/L to draw yet.</p>
      </section>
    );
  }

  const values = curve.points.map((point) => point.equity);
  const first = scaled[0];
  const last = scaled[scaled.length - 1];
  const zeroY = scaleSeries([Math.min(0, ...values), Math.max(0, ...values)], 1, HEIGHT)[0]?.y ?? HEIGHT;
  const area = `${linePath(scaled)} L${last.x.toFixed(1)} ${HEIGHT} L${first.x.toFixed(1)} ${HEIGHT} Z`;
  const dayBars = curve.daily.slice(-BAR_DAYS);
  const maxAbs = Math.max(1, ...dayBars.map((day) => Math.abs(day.pnl)));
  const tone = stats.net >= 0 ? "good" : "bad";
  const shown = curve.points.length > 1 ? curve.points : [curve.points[0], curve.points[0]];

  return (
    <section className="card record-chart-card" data-record-chart="ready">
      <header className="record-chart-head">
        <div>
          <h3>Equity · paper record</h3>
          <p className="muted small">
            {stats.measured} closed trades, net after fees, from zero
          </p>
        </div>
        <div className={`record-chart-net tone-${tone}`} data-record-net>
          {money(stats.net)}
        </div>
      </header>

      <div className="record-chart-svg-wrap">
        <svg
          className="record-chart-svg"
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          preserveAspectRatio="none"
          role="img"
          aria-label={`Equity curve after ${stats.measured} closed trades, net ${money(stats.net)}`}
        >
          <defs>
            <linearGradient id="record-fill-good" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" style={{ stopColor: "var(--good)", stopOpacity: 0.36 }} />
              <stop offset="100%" style={{ stopColor: "var(--good)", stopOpacity: 0 }} />
            </linearGradient>
            <linearGradient id="record-fill-bad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" style={{ stopColor: "var(--bad)", stopOpacity: 0.36 }} />
              <stop offset="100%" style={{ stopColor: "var(--bad)", stopOpacity: 0 }} />
            </linearGradient>
          </defs>
          <line
            x1="0"
            x2={WIDTH}
            y1={zeroY.toFixed(1)}
            y2={zeroY.toFixed(1)}
            className="record-zero"
          />
          <path d={area} className={`record-area tone-${tone}`} />
          <path d={linePath(scaled)} className={`record-line tone-${tone}`} />
          <circle
            cx={last.x.toFixed(1)}
            cy={last.y.toFixed(1)}
            r="4"
            className={`record-dot tone-${tone}`}
          />
        </svg>
        <div className="record-chart-axis muted small">
          <span>{shown[0].ts.slice(0, 16).replace("T", " ") || "start"}</span>
          <span>{shown[shown.length - 1].ts.slice(0, 16).replace("T", " ") || "now"}</span>
        </div>
      </div>

      {dayBars.length > 0 ? (
        <div className="record-day-bars" data-record-days aria-label="Daily result">
          {dayBars.map((day) => {
            const height = Math.max(4, Math.round((Math.abs(day.pnl) / maxAbs) * 34));
            return (
              <div
                key={day.day}
                className={`record-day ${day.pnl >= 0 ? "tone-good" : "tone-bad"}`}
                title={`${day.day} · ${money(day.pnl)} · ${day.trades} trades`}
                style={{ ["--bar" as string]: `${height}px` }}
              >
                <span className="record-day-bar" />
                <span className="record-day-label muted small">{day.day.slice(5)}</span>
              </div>
            );
          })}
        </div>
      ) : null}

      <div className="record-chart-stats">
        <div>
          <span className="muted small">win rate</span>
          <b data-record-winrate>{pct(stats.winRate)}</b>
          <span className="muted small">
            {stats.wins}W · {stats.losses}L{stats.flats ? ` · ${stats.flats} flat` : ""}
          </span>
        </div>
        <div>
          <span className="muted small">best trade</span>
          <b className="tone-good">{stats.best === null ? "—" : money(stats.best)}</b>
        </div>
        <div>
          <span className="muted small">worst trade</span>
          <b className="tone-bad">{stats.worst === null ? "—" : money(stats.worst)}</b>
        </div>
        <div>
          <span className="muted small">avg hold</span>
          <b data-record-hold>{hold(stats.avgHoldMinutes)}</b>
        </div>
        <div>
          <span className="muted small">max drawdown</span>
          <b data-record-drawdown>
            {money(-stats.maxDrawdown)} {stats.maxDrawdownPct !== null ? `(${pct(stats.maxDrawdownPct)})` : ""}
          </b>
        </div>
      </div>

      {stats.monthly.length > 0 ? (
        <div className="record-months" data-record-months aria-label="Monthly result">
          <span className="muted small">by month</span>
          {stats.monthly.slice(-6).map((month) => (
            <span
              key={month.month}
              className={`record-month ${month.pnl >= 0 ? "tone-good" : "tone-bad"}`}
              title={`${month.trades} trades · ${month.wins} won`}
            >
              <span className="muted small">{month.month}</span>
              <b>{money(month.pnl)}</b>
            </span>
          ))}
        </div>
      ) : null}
    </section>
  );
}
