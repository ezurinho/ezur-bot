import { SymbolsTable } from "../components/SymbolsTable";
import { StrategyStatusCard } from "../components/StrategyStatusCard";
import { StrategyCompareCard } from "../components/StrategyCompare";
import { SystemAlertsCard } from "../components/SystemAlerts";
import { PositionSizer } from "../components/PositionSizer";

import { RiskDrawdownCard } from "../components/RiskDrawdown";
import { DispatchButton } from "../components/Controls";
import { Gauge } from "../components/Gauge";
import { BlockedBanner } from "../components/BlockedBanner";
import { BacktestCard } from "../components/BacktestCard";
import { BrainPanel } from "../components/BrainPanel";
import { PromotionCard } from "../components/PromotionCard";
import { Reasoning } from "../components/Reasoning";
import { Sparkline } from "../components/Sparkline";
import { useStore } from "../store";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { Info } from "../components/Info";
import { countCap,
  ageLabel,
  formatDateTime,
  formatValue,
  limitEntries,
  phaseLabel,
  qualityLabel,
  sessionWindow,
  sideLabel,
} from "../utils";
import { plainReason } from "../reasons";

interface Kpi {
  label: string;
  value?: string;
  raw?: number;
  format?: (value: number) => string;
  tone?: "good" | "bad" | "neutral";
  foot?: string;
  series?: number[];
  seriesLabel?: string;
  info?: string;
}

/**
 * Motor equity is realized: add the P&L at closing, not mark to market.
 * The footer says this so that the number is not read as a balance with the live position.
 */
export function equityFoot(closures: number, hasPosition: boolean): string {
  const count = `${closures} ${closures === 1 ? "closing" : "closures"}`;
  return hasPosition ? `${count} · without the open one` : `${count} · closed only`;
}

/**
 * The historical line of the KPI «Operations closed today».
 *
 * The PF and hope are from the entire history. A closure without measurement is not
 * a zero: if the data is missing it is said “—”, and a PF without losses is said to be infinite
 * instead of 1.00, which would be read as a technical tie.
 */
export function historyFoot(closed: Record<string, number | null | undefined>): string {
  const trades = closed.trades;
  // Without a count it is not known if there are zero closures or none measured yet.
  if (typeof trades !== "number") return "Unread history: there is no FP or hope to teach";
  if (trades <= 0) return "No closures yet: no PF or hope to measure";
  const wins = closed.wins ?? 0;
  const losses = closed.losses ?? 0;
  const pfValue = closed.profit_factor;
  const pf =
    typeof pfValue === "number"
      ? losses === 0 && wins > 0
        ? "∞"
        : String(Math.round(pfValue))
      : "—";
  const expectancy =
    typeof closed.expectancy_r === "number" ? `${Math.round(closed.expectancy_r)} R` : "—";
  return `History (${trades} closures): PF ${pf} · ${expectancy}`;
}

/**
 * The equity curve is by closure: its differences are the result of each
 * operation. Painting equity under “Daily P&L” would be another thing in disguise.
 * With less than two closures there are no differences to show.
 */
export function pnlByClose(equity: number[]): number[] | undefined {
  if (equity.length < 2) return undefined;
  return equity.slice(1).map((value, index) => value - equity[index]);
}

export function DashboardPage() {
  const { snapshot } = useStore();
  if (!snapshot) return <DashboardSkeleton />;

  const { risk, instruments, quotes, position, session } = snapshot;
  const sizerSymbol = instruments.find((item) => item.role === "primary")?.symbol ?? null;
  const sizerPrice = sizerSymbol ? (quotes[sizerSymbol]?.last ?? null) : null;
  const stats = snapshot.stats as {
    equity?: { equity: number }[];
    closed?: Record<string, number>;
  };
  const equitySeries = (stats.equity ?? []).map((point) => point.equity);
  const closed = stats.closed ?? {};

  const capital = risk.equity - risk.daily_pnl || risk.equity;
  const dailyPct = capital ? (risk.daily_pnl / capital) * 100 : 0;
  const pnlSeries = pnlByClose(equitySeries);

  const kpis: Kpi[] = [
    {
      label: "Equity",
      raw: risk.equity,
      format: (value) => formatValue(value, "price", 0),
      foot: equityFoot(equitySeries.length, Boolean(position)),
      series: equitySeries.length > 1 ? equitySeries : undefined,
      info: "Initial capital plus the net result of closed operations. The open position does not enter until it is closed: the engine does not calculate its floating result.",
    },
    {
      label: "Daily P&L",
      raw: risk.daily_pnl,
      format: (value) => formatValue(value, "price", 0),
      tone: risk.daily_pnl > 0 ? "good" : risk.daily_pnl < 0 ? "bad" : "neutral",
      foot: `${dailyPct > 0 ? "+" : ""}${Math.round(dailyPct)}% of capital`,
      series: pnlSeries,
      seriesLabel: "result of the latest closures",
      info: "What was won or lost today, already discounted commissions and slippage.",
    },
    {
      label: "Open risk",
      raw: risk.open_risk,
      format: (value) => formatValue(value, "price", 0),
      tone: risk.open_risk > 0 ? "bad" : "neutral",
      foot: position ? `${position.symbol} · ${position.units} u` : "no position",
      info: "Money you would lose if the stop on the open trade jumps right now, before commissions.",
    },
    {
      label: "Operations closed today",
      raw: risk.daily_trades,
      format: (value) => String(Math.round(value)),
      // The PF and hope are from all history, not from the day: say it
      // here avoid reading them as if they described today's operations.
      foot: historyFoot(closed),
      info: "Only closed session operations. The open position is shown separately and this figure does not change until closed.",
    },
  ];

  // The real wall is applied by the engine on the initial capital; with equity
  // Another number would come out that day. That equity only remains as a last backup.
  // Without a limit or percentage in the snapshot there is no wall: 3% is not invented.
  const initialCapital = risk.limits.initial_capital ?? null;
  const lossBase = initialCapital ?? capital;
  const maxDailyLossUsd =
    typeof risk.limits.daily_loss_limit === "number"
      ? risk.limits.daily_loss_limit
      : typeof risk.limits.max_daily_loss_pct === "number" && lossBase > 0
        ? (lossBase * risk.limits.max_daily_loss_pct) / 100
        : null;
  const lossUsedUsd = Math.max(0, -risk.daily_pnl);
  // 0 is "Uncapped": the gauge cannot paint a maximum of zero.
  const maxTrades = countCap(risk.limits.max_trades_per_day);

  return (
    <div className="page">
      <h2 className="page-title">
        Start
        <span className="muted small mono page-sub">{session.id}</span>
      </h2>

      <BlockedBanner snapshot={snapshot} />

      <BrainPanel />

      <BacktestCard />

      <Reasoning snapshot={snapshot} />

      <SystemAlertsCard />

      <RiskDrawdownCard />

      <div className="kpi-grid">
        {kpis.map((kpi, index) => (
          <article key={kpi.label} className="kpi">
            <span className="kpi-index" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </span>
            <span className="kpi-label">
              {kpi.label}
              {kpi.info ? <Info term={kpi.label} text={kpi.info} /> : null}
            </span>
            <strong className={`kpi-value ${kpi.tone ? `tone-${kpi.tone}` : ""}`}>
              {kpi.raw !== undefined ? (
                <AnimatedNumber value={kpi.raw} format={kpi.format} />
              ) : (
                kpi.value
              )}
            </strong>
            {kpi.series ? (
              <Sparkline values={kpi.series} label={kpi.seriesLabel ?? `${kpi.label} recent`} />
            ) : null}
            {kpi.foot ? <span className="kpi-foot">{kpi.foot}</span> : null}
          </article>
        ))}
      </div>

      <div className="grid-two">
        <section className="card">
          <header className="card-header">
            <h3>Position</h3>
            {position ? <span className={`badge ${position.side === "long" ? "badge-running" : "badge-error"}`}>{sideLabel(position.side)}</span> : null}
          </header>
          {position ? (
            <dl className="kv-panel">
              <div className="kv-row">
                <dt>Instrument</dt>
                <dd>{position.symbol}</dd>
              </div>
              <div className="kv-row">
                <dt>Units</dt>
                <dd>{position.units}</dd>
              </div>
              <div className="kv-row">
                <dt>Entry</dt>
                <dd>{formatValue(position.entry_price, "price", 2)}</dd>
              </div>
              <div className="kv-row">
                <dt>Stop</dt>
                <dd className="tone-bad">{formatValue(position.stop_price, "price", 2)}</dd>
              </div>
              {position.target_price ? (
                <div className="kv-row">
                  <dt>Target</dt>
                  <dd className="tone-good">{formatValue(position.target_price, "price", 2)}</dd>
                </div>
              ) : null}
            </dl>
          ) : (
            <p className="empty">No open position</p>
          )}
          <div className="button-row">
            <DispatchButton action="start" label="Start" />
            <DispatchButton action="pause" label="Pause" />
            <DispatchButton action="stop" label="Stop engine" />
          </div>
        </section>

        <section className="card">
          <header className="card-header">
            <h3>Risk</h3>
            <span className={risk.blocked ? "badge badge-error" : "badge badge-running"}>
              {risk.blocked ? "blocked" : "enabled"}
            </span>
          </header>
          <p className={risk.blocked ? "tone-bad small" : "tone-good small"}>
            {/* The rejection count is already dated by the notice above: here
                only the reason goes, once and in words. */}
            {risk.blocked
              ? plainReason(risk.block_reason, {
                  lossStreakCooldownMin: risk.limits.loss_streak_cooldown_min ?? 0,
                })
              : "Trading enabled"}
          </p>
          <div className="gauge-row">
            {maxDailyLossUsd !== null ? (
              <Gauge
                value={lossUsedUsd}
                max={Math.max(1, Math.round(maxDailyLossUsd))}
                unit="USD"
                label="daily loss"
                warnAt={0.6}
                size={88}
              />
            ) : (
              <p className="muted small">No daily loss wall in the snapshot.</p>
            )}
            {maxTrades !== null ? (
              <Gauge
                value={risk.daily_trades}
                max={maxTrades}
                unit="ops"
                label="trades"
                warnAt={0.66}
                size={88}
              />
            ) : (
              <p className="muted small">No operations limit in the snapshot.</p>
            )}
          </div>
          <dl className="kv-panel">
            {limitEntries(risk.limits).map((row) => (
              <div key={row.key} className="kv-row">
                <dt>{row.label}</dt>
                <dd className="mono">{row.value}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>

      <div className="grid-two">
        <StrategyStatusCard snapshot={snapshot} showMetrics />
        <StrategyCompareCard />
        <PositionSizer
          equity={risk.equity}
          riskPct={risk.limits.risk_per_trade_pct ?? null}
          price={sizerPrice}
          symbol={sizerSymbol}
        />
        <section className="card">
          <header className="card-header">
            <h3>Session</h3>
            <span className={session.is_open ? "badge badge-running" : "badge badge-stopped"}>
              {phaseLabel(session.phase)}
            </span>
          </header>
          <dl className="kv-panel">
            <div className="kv-row">
              <dt>Schedule</dt>
              <dd>
                {(() => {
                  const window = sessionWindow(session.open_ts, session.close_ts);
                  return window ? `${window.utc} UTC · ${window.local} your time` : "no schedule";
                })()}
              </dd>
            </div>
            <div className="kv-row">
              <dt>Mode</dt>
              <dd>{snapshot.mode}</dd>
            </div>
            <div className="kv-row">
              <dt>Provider</dt>
              <dd>{snapshot.data.provider}</dd>
            </div>
            <div className="kv-row">
              <dt>Quality</dt>
              <dd className={snapshot.data.quality === "ok" ? "tone-good" : "tone-warn"}>
                {qualityLabel(snapshot.data.quality)} · latest data {ageLabel(snapshot.data.staleness_ms)}
              </dd>
            </div>
            <div className="kv-row">
              <dt>Candles</dt>
              <dd>{snapshot.data.bars_available}</dd>
            </div>
            <div className="kv-row">
              <dt>Last candle</dt>
              <dd>{formatDateTime(snapshot.data.last_bar_ts)}</dd>
            </div>
          </dl>
          <SymbolsTable instruments={instruments} quotes={quotes} />
        </section>
      </div>

      <PromotionCard promotion={snapshot.promotion ?? null} />
    </div>
  );
}

/** A loading screen that doesn't fake data: it says "loading" with a shape. */
function DashboardSkeleton() {
  return (
    <div className="page" aria-busy="true" aria-label="Loading engine status">
      <div className="skeleton skeleton-title" />

      <div className="kpi-grid">
        {[0, 1, 2, 3].map((index) => (
          <div key={index} className="kpi skeleton-card">
            <span className="skeleton skeleton-line short" />
            <span className="skeleton skeleton-line tall" />
            <span className="skeleton skeleton-line" />
          </div>
        ))}
      </div>
      <div className="grid-two">
        {[0, 1].map((index) => (
          <div key={index} className="card skeleton-block" />
        ))}
      </div>
    </div>
  );
}