import { useId, useMemo, useState } from "react";
import { formatValue } from "../utils";
import {
  simulateWhatIf,
  whatIfChance,
  whatIfCurvePath,
  whatIfRisk,
  whatIfTrades,
} from "../whatIf";

const CAPITAL_MIN = 1_000;
const CAPITAL_MAX = 100_000;
const CAPITAL_STEP = 500;
const RISK_MIN = 0.25;
const RISK_MAX = 3;
const RISK_STEP = 0.05;

function clamp(value: number, low: number, high: number): number {
  if (!Number.isFinite(value)) return low;
  return Math.min(high, Math.max(low, value));
}

function signedPct(value: number): string {
  if (!Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

/**
 * What-if simulator: the closed trades replayed at a different starting
 * capital and a different risk per trade. The sliders move the money and the
 * risk; the R multiples of the closed trades stay the same.
 */
export function WhatIfPanel({
  rows,
  initialCapital,
  loading,
}: {
  rows: Array<Record<string, unknown>> | null;
  initialCapital?: number | null;
  loading?: boolean;
}) {
  const gradient = useId().replace(/:/g, "");
  const start =
    typeof initialCapital === "number" && Number.isFinite(initialCapital) && initialCapital > 0
      ? Math.round(initialCapital)
      : 25_000;
  const [capital, setCapital] = useState(() => clamp(start, CAPITAL_MIN, CAPITAL_MAX));
  const [riskPct, setRiskPct] = useState(1);
  const trades = useMemo(() => whatIfTrades(rows ?? []), [rows]);
  const result = useMemo(
    () => simulateWhatIf(trades, { capital, riskPct }),
    [trades, capital, riskPct],
  );
  const risk = useMemo(
    () => whatIfRisk(trades, { capital, riskPct }, 300, 1),
    [trades, capital, riskPct],
  );
  const curve = useMemo(
    () => whatIfCurvePath(result.points, capital, 640, 120, 6),
    [result.points, capital],
  );

  if (loading || rows === null) {
    return (
      <section className="card whatif-card" data-whatif>
        <header className="card-header">
          <h3>What-if simulator</h3>
        </header>
        <p className="empty">Loading…</p>
      </section>
    );
  }
  if (trades.length === 0) {
    return (
      <section className="card whatif-card" data-whatif>
        <header className="card-header">
          <h3>What-if simulator</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">No closed trade with an R multiple yet.</p>
      </section>
    );
  }

  const tone = result.totalReturnPct > 0 ? "tone-good" : result.totalReturnPct < 0 ? "tone-bad" : "";
  const ddTone = result.maxDrawdownPct >= 20 ? "tone-bad" : result.maxDrawdownPct >= 10 ? "tone-warn" : "";

  return (
    <section className="card whatif-card" data-whatif>
      <header className="card-header">
        <h3>What-if simulator</h3>
        <span className="badge" data-whatif-badge>
          {trades.length} closed {trades.length === 1 ? "trade" : "trades"}
        </span>
      </header>
      <div className="whatif-controls">
        <label className="whatif-control">
          <span>
            Starting capital <b className="mono" data-whatif-capital-value>{formatValue(capital, "price", 0)}</b>
          </span>
          <input
            type="range"
            min={CAPITAL_MIN}
            max={CAPITAL_MAX}
            step={CAPITAL_STEP}
            value={capital}
            aria-label="Starting capital"
            data-whatif-capital
            onChange={(event) => setCapital(clamp(Number(event.target.value), CAPITAL_MIN, CAPITAL_MAX))}
          />
          <small className="muted">
            {formatValue(CAPITAL_MIN, "price", 0)} to {formatValue(CAPITAL_MAX, "price", 0)}
          </small>
        </label>
        <label className="whatif-control">
          <span>
            Risk per trade <b className="mono" data-whatif-risk-value>{riskPct.toFixed(2)}%</b>
          </span>
          <input
            type="range"
            min={RISK_MIN}
            max={RISK_MAX}
            step={RISK_STEP}
            value={riskPct}
            aria-label="Risk per trade in percent"
            data-whatif-risk
            onChange={(event) => setRiskPct(clamp(Number(event.target.value), RISK_MIN, RISK_MAX))}
          />
          <small className="muted">
            {RISK_MIN}% to {RISK_MAX}% of the equity at each trade
          </small>
        </label>
      </div>
      <dl className="whatif-kpis">
        <div className="whatif-kpi" data-whatif-final>
          <dt>Final equity</dt>
          <dd className="mono">{formatValue(result.finalEquity, "price", 2)}</dd>
          <small className={tone}>{signedPct(result.totalReturnPct)} on the start</small>
        </div>
        <div className="whatif-kpi" data-whatif-dd>
          <dt>Max drawdown</dt>
          <dd className={`mono ${ddTone}`}>{result.maxDrawdownPct.toFixed(1)}%</dd>
          <small>worst fall from a peak</small>
        </div>
        <div className="whatif-kpi" data-whatif-cagr>
          <dt>Yearly return</dt>
          <dd className="mono">
            {result.cagrPct === null ? "—" : signedPct(result.cagrPct)}
          </dd>
          <small>
            {result.years === null
              ? "needs a longer record"
              : `${result.years.toFixed(2)} years of closes`}
          </small>
        </div>
        <div className="whatif-kpi" data-whatif-ruin>
          <dt>Chance of a 20% fall</dt>
          <dd className="mono">{whatIfChance(risk.chanceDrawdown20)}</dd>
          <small>{risk.runs} shuffled orders</small>
        </div>
        <div className="whatif-kpi" data-whatif-streak>
          <dt>Worst losing run</dt>
          <dd className="mono">{result.worstStreak}</dd>
          <small>in a row</small>
        </div>
        <div className="whatif-kpi" data-whatif-next-risk>
          <dt>Next trade risk</dt>
          <dd className="mono">{formatValue(result.nextRiskMoney, "price", 2)}</dd>
          <small>at the final equity</small>
        </div>
      </dl>
      {curve ? (
        <div className="whatif-curve" data-whatif-curve>
          <svg
            viewBox="0 0 640 120"
            preserveAspectRatio="none"
            role="img"
            aria-label={`what-if equity curve: final ${formatValue(result.finalEquity, "price", 0)}, max drawdown ${result.maxDrawdownPct.toFixed(1)} percent`}
          >
            <defs>
              <linearGradient id={`whatif-${gradient}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.28" />
                <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.02" />
              </linearGradient>
            </defs>
            <line
              x1="0"
              y1={curve.zeroY}
              x2="640"
              y2={curve.zeroY}
              className="whatif-zero"
              strokeDasharray="4 4"
            />
            <path d={curve.area} fill={`url(#whatif-${gradient})`} />
            <path d={curve.d} fill="none" stroke="var(--accent)" strokeWidth="1.6" />
          </svg>
          <p className="muted small whatif-curve-note">
            Dashed line: the starting capital. Same trades, same order, new money and risk.
          </p>
        </div>
      ) : null}
      <p className="muted small whatif-note" data-whatif-note>
        Each trade risks a fixed share of the equity at that moment (equity × risk% × R). The R
        multiples come from the closed trades; the order is the close order. The chance of a 20%
        fall shuffles the same trades {risk.runs} times with seed 1. Median final{" "}
        {formatValue(risk.medianFinal, "price", 0)} · 5% to 95% range{" "}
        {formatValue(risk.p05Final, "price", 0)} to {formatValue(risk.p95Final, "price", 0)}. Paper
        data only, not a promise. made by ezur.
      </p>
    </section>
  );
}
