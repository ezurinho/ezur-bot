import { useEffect, useMemo, useRef, useState } from "react";
import { ClockHeatmap, type ClockBucket } from "../components/ClockHeatmap";
import { EquityChart } from "../components/EquityChart";
import { HoldTimeBands, type HoldBucket } from "../components/HoldTimeBands";
import { HourWinRate } from "../components/HourWinRate";
import { RecordHalves } from "../components/RecordHalves";
import { YearBook } from "../components/YearBook";
import { GainDistribution } from "../components/GainDistribution";
import { BestTrades } from "../components/BestTrades";
import { DrawdownPanel } from "../components/DrawdownPanel";
import { WhatIfPanel } from "../components/WhatIfPanel";
import { MonthlyHeatmap } from "../components/MonthlyHeatmap";
import { ResearchHistoryPanel } from "../components/ResearchHistoryPanel";
import { RollingPanel } from "../components/RollingPanel";
import { RecoveryPanel } from "../components/RecoveryPanel";
import { StreakPanel } from "../components/StreakPanel";
import { MonteCarloPanel } from "../components/MonteCarloPanel";
import { RiskSizingPanel } from "../components/RiskSizingPanel";
import { WalkForwardPanel, downloadWalkForward } from "../components/WalkForwardPanel";
import { Underwater } from "../components/Underwater";
import { KvPanel } from "../components/KvPanel";
import { useClock } from "../components/Sparkline";
import { api } from "../api";
import { RatioPanel } from "../components/RatioPanel";
import { CapturePanel } from "../components/CapturePanel";
import { ExitPanel } from "../components/ExitPanel";
import { ExcursionPanel } from "../components/ExcursionPanel";
import { CostStressPanel } from "../components/CostStressPanel";
import { BenchmarkPanel } from "../components/BenchmarkPanel";
import type { BenchmarkSummary, CaptureSummary, CostStressSummary, ExcursionSummary, ExitSummary, MonteCarloSummary, RatioSummary, RiskSizingSummary, StreakSummary, WalkForwardKey, WalkForwardReport } from "../api";
import { useStore } from "../store";
import { ageLabel, formatValue, sideLabel, toFinite } from "../utils";
import type { KvEntry } from "../types";

export interface BestSide {
  side: string;
  profitFactor: number;
  trades: number;
  net: number | null;
}

/**
 * The side with the best profit factor.
 *
 * A book with wins and no losses has no finite factor; the table prints ∞.
 * Ranking it by the server's numeric stand-in (1.0) crowned a worse side.
 */
export function bestSide(rows: Record<string, BucketStats>): BestSide | null {
  const list = Object.entries(rows || {})
    .map(([side, row]) => {
      const trades = Number(row.trades);
      const wins = Number(row.wins ?? 0);
      const losses = Number(row.losses ?? 0);
      const stored = Number(row.profit_factor);
      const profitFactor = losses === 0 && wins > 0
        ? Infinity
        : Number.isFinite(stored) ? stored : null;
      return { side, trades, profitFactor, net: toFinite(row.pnl_net) };
    })
    .filter(
      (row): row is BestSide =>
        row.profitFactor !== null && Number.isFinite(row.trades) && row.trades > 0,
    )
    .sort((a, b) => {
      if (a.profitFactor !== b.profitFactor) return b.profitFactor - a.profitFactor;
      return b.trades - a.trades || a.side.localeCompare(b.side);
    });
  return list[0] ?? null;
}

/** One line for the direction tab; the factor keeps its decimals. */
export function bestSideText(view: BestSide | null): string | null {
  if (!view) return null;
  const factor = Number.isFinite(view.profitFactor) ? view.profitFactor.toFixed(2) : "∞";
  const net = view.net === null
    ? ""
    : ` · net ${view.net >= 0 ? "+" : ""}${view.net.toFixed(2)}`;
  return `${sideLabel(view.side)} · profit factor ${factor} · ${view.trades} trades${net}`;
}

const TABS = ["summary", "performance", "drawdown", "whatif", "year", "review", "hold", "direction", "hour", "clock", "month", "monthly", "rolling", "research"] as const;
type Tab = (typeof TABS)[number];

const TAB_LABELS: Record<Tab, string> = {
  summary: "Summary",
  performance: "Performance",
  drawdown: "Drawdown",
  whatif: "What-if",
  year: "Year",
  review: "Review",
  hold: "Time in trade",
  direction: "Direction",
  hour: "Hour",
  clock: "Clock",
  month: "Month",
  monthly: "Monthly",
  rolling: "Rolling",
  research: "Research",
};

export interface BucketStats {
  trades: number;
  wins?: number;
  losses?: number;
  win_rate: number;
  profit_factor: number;
  expectancy_r: number;
  pnl_net: number;
  max_drawdown: number;
}

interface StatsPayload {
  // Clock with which the server grouped hours and days (session template).
  timezone?: string;
  closed: Record<string, number> & {
    r_median?: number;
    r_distribution?: Record<string, number>;
    expectancy_r?: number;
    expectancy_ci80_low?: number;
  };
  // the server sends these keys inside `closed`; the Record<string, number>
  // from above already supports them, here they are only named to read them without casts
  by_hour: Record<string, BucketStats>;
  by_weekday: Record<string, BucketStats>;
  by_weekday_hour?: Record<string, ClockBucket>;
  by_month: Record<string, BucketStats>;
  by_side: Record<string, BucketStats>;
  by_day: Record<string, BucketStats>;
  hold_buckets?: HoldBucket[];
  equity: { ts: string; equity: number }[];
  equity_marks?: { ts: string; equity: number }[];
}

const MONEY_KEYS = new Set([
  "pnl_net",
  "fees",
  "avg_win",
  "avg_loss",
  "max_drawdown",
  "best_trade",
  "worst_trade",
  "pnl_without_top5",
]);

const COUNT_KEYS = new Set([
  "trades",
  "wins",
  "losses",
  "ambiguous_trades",
  "impossible_durations",
  "max_loss_streak",
]);

const DURATION_KEYS = new Set(["avg_duration_minutes"]);

/** Internal server names are not labels: they are translated once. */
const STAT_LABELS: Record<string, string> = {
  trades: "Operations",
  wins: "Winners",
  losses: "Losers",
  ambiguous_trades: "Ambiguous result",
  impossible_durations: "Impossible closures",
  win_rate: "Win rate",
  profit_factor: "Profit factor",
  expectancy_r: "Expectancy per trade",
  expectancy_ci80_low: "CI80 floor",
  pnl_net: "Net P&L",
  pnl_gross: "Gross P&L",
  fees: "Fees",
  avg_win: "Average profit",
  avg_loss: "Average loss",
  max_drawdown: "Maximum drawdown",
  best_trade: "Best operation",
  worst_trade: "Worst operation",
  max_loss_streak: "Losing streak",
  top5_share: "Top 5 weight",
  pnl_without_top5: "P&L without top 5",
  r_median: "Median R",
  r_total: "Total R",
  avg_duration_minutes: "Average duration",
};

/**
 * The server sends the rates as a fraction (0.333 = 33.3%). spend them like this
 * which a format that adds "%" leaves them a hundred times smaller. The
 * counts, on the other hand, are integers: "9.00 operations" feigns precision
 * which does not exist.
 */
export function toEntries(values: Record<string, number>): Record<string, KvEntry> {
  const entries: Record<string, KvEntry> = {};
  // Without any loss the PF has no denominator; the motor sends 1.00 for
  // that the JSON is valid, and painting it as is would pass a full
  // hits for a tie.
  const noLosses = values.losses === 0 && (values.wins ?? 0) > 0;
  for (const [key, value] of Object.entries(values)) {
    if (typeof value !== "number") continue;
    const money = MONEY_KEYS.has(key);
    const rate = key.includes("rate") || key === "top5_share";
    const count = COUNT_KEYS.has(key);
    if (key === "profit_factor" && noLosses) {
      entries[key] = {
        label: STAT_LABELS[key] ?? key,
        value: "∞ (lossless)",
        format: "text",
        unit: null,
        tone: "neutral",
        group: null,
      };
      continue;
    }
    entries[key] = {
      label: STAT_LABELS[key] ?? key.replace(/_/g, " "),
      value: rate ? value * 100 : value,
      format: money
        ? "price"
        : rate
          ? "pct"
          : DURATION_KEYS.has(key)
            ? "duration"
            : count
              ? "text"
              : "number",
      unit: null,
      tone: money && value < 0 ? "bad" : "neutral",
      group: null,
    };
  }
  return entries;
}

/**
 * The server names the spans with their internal keys: `long` and the
 * `strftime("%a")` from the engine locale. In a translated table, "Mon" is not
 * a label and "long" is not understood without knowing English.
 */
const WEEKDAY_LABELS: Record<string, string> = {
  mon: "Monday",
  tue: "Tuesday",
  wed: "Wednesday",
  thu: "Thursday",
  fri: "Friday",
  sat: "Saturday",
  sun: "Sunday",
  lun: "Monday",
  mar: "Tuesday",
  "mi\u00e9": "Wednesday",
  mie: "Wednesday",
  jue: "Thursday",
  vie: "Friday",
  "s\u00e1b": "Saturday",
  sab: "Saturday",
  dom: "Sunday",
};

export function bucketLabel(bucket: string): string {
  const key = bucket.trim().toLowerCase();
  if (key === "long" || key === "short") return sideLabel(key);
  return WEEKDAY_LABELS[key] ?? bucket;
}

/**
 * The times of the breakdown are those of the session clock (the template of the
 * instrument), not those of the viewer's equipment. Without saying it, an "08:00" from a
 *UTC profile is read as the browser's local time and the span points to another
 * day slot.
 */
export function hourZoneNote(timezone: string | undefined): string {
  if (!timezone) {
    return "The time, day, week and month sections go by the session clock, not by your team's clock.";
  }
  return `Hour, day, week and month buckets use the session clock (${timezone}), not your machine clock: a close at 08:00 on that clock falls in "08:00".`;
}

function BreakdownTable({ rows }: { rows: Record<string, BucketStats> }) {
  const buckets = Object.entries(rows);
  if (buckets.length === 0) return <p className="empty">No data for this bucket</p>;
  return (
    <table className="dynamic-table">
      <thead>
        <tr>
          <th>Bucket</th>
          <th>Ops</th>
          <th>Win rate</th>
          <th>PF</th>
          <th>Expectancy R</th>
          <th>Net P&L</th>
        </tr>
      </thead>
      <tbody>
        {buckets.map(([bucket, stats]) => (
          <tr key={bucket}>
            <td>{bucketLabel(bucket)}</td>
            <td>{stats.trades}</td>
            <td>{formatValue(stats.win_rate * 100, "pct")}</td>
            <td
              title={
                stats.losses === 0 && (stats.wins ?? 0) > 0
                  ? "No losses yet: the profit factor has no denominator"
                  : undefined
              }
            >
              {stats.losses === 0 && (stats.wins ?? 0) > 0
                ? "∞"
                : formatValue(stats.profit_factor, "ratio")}
            </td>
            <td
              className={
                stats.expectancy_r > 0 ? "tone-good" : stats.expectancy_r < 0 ? "tone-bad" : ""
              }
            >
              {formatValue(stats.expectancy_r, "ratio")}
            </td>
            <td className={stats.pnl_net > 0 ? "tone-good" : stats.pnl_net < 0 ? "tone-bad" : ""}>
              {formatValue(stats.pnl_net, "price")}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface ValidationPayload {
  verdict: string;
  failed: string[];
  not_measured: string[];
  outcomes: { id: string; description: string; status: string; detail: string }[];
}

export interface FunnelPayload {
  stages: Record<string, number>;
  verdicts: Record<string, number>;
  survival_rate: number;
  by_strategy: Record<string, { experiments: number; verdicts: Record<string, number> }>;
}

const FUNNEL_LABELS: Record<string, string> = {
  experiments: "Registered experiments",
  strategies: "Distinct strategies",
  datasets: "Distinct datasets",
  rejected: "Rejected",
  inconclusive: "Inconclusive",
  approved: "Approved",
};

/** The server stores verdicts in Spanish; the screen shows them in English. */
export function verdictWord(verdict: string): string {
  const key = verdict.trim().toUpperCase();
  if (key === "APROBADA") return "approved";
  if (key === "RECHAZADA") return "rejected";
  if (key === "INCONCLUSO") return "inconclusive";
  return key ? key.toLowerCase() : "no verdict";
}

export function FunnelPanel({ funnel }: { funnel: FunnelPayload }) {
  const experiments = funnel.stages.experiments;
  const rows = Object.keys(FUNNEL_LABELS).map((key) => ({
    key,
    label: FUNNEL_LABELS[key],
    // A missing count is not a zero: the funnel did not measure that segment.
    value: funnel.stages[key],
  }));
  const strategies = Object.entries(funnel.by_strategy);
  return (
    <section className="card" data-funnel>
      <header className="card-header">
        <h3>Evaluation funnel</h3>
        <span className="badge">
          {typeof experiments !== "number"
            ? "no data"
            : experiments > 0
              ? typeof funnel.survival_rate === "number"
                ? `${Math.round(funnel.survival_rate * 100)} % survival`
                : "no survival data"
              : "No data"}
        </span>
      </header>
      {experiments === 0 ? (
        <p className="empty">No experiments registered yet</p>
      ) : (
        <>
          <dl className="kv">
            {rows.map((row) => (
              <div key={row.key} className="kv-row">
                <dt>{row.label}</dt>
                <dd>{row.value ?? "—"}</dd>
              </div>
            ))}
          </dl>
          <ul className="gate-list">
            {strategies.map(([id, node]) => (
              <li key={id} className="gate">
                <strong>{id}</strong> · {node.experiments}{" "}
                {node.experiments === 1 ? "experiment" : "experiments"} ·{""}
                {Object.entries(node.verdicts)
                  .map(([verdict, count]) => `${verdictWord(verdict)} ${count}`)
                  .join(", ")}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

/**
 * Does the result depend on five operations?
 *
 * `top5_share` is the share of gross profit contributed by the top five.
 * A high number with few operations is not a strategy: it is luck with
 * date. It is taught together with the P&L without those five so that the subtraction is visible.
 */
type ConcentrationInput = {
  trades?: number;
  wins?: number;
  top5_share?: number;
  pnl_without_top5?: number;
};

/** The phrase has to say what happens with *these* numbers, not with an ideal. */
export function concentrationNote(closed: ConcentrationInput): string {
  const trades = closed.trades ?? 0;
  const wins = closed.wins ?? 0;
  const share = closed.top5_share ?? 0;
  const without = closed.pnl_without_top5 ?? 0;
  const fragile = share > 0.5;
  const sample =
    trades < 10
      ? `With ${trades} trade${trades === 1 ? "" : "s"} this is still noise: useful to see the mechanics, not to conclude. `
      : "";
  if (!fragile) {
    // Little concentration does not guarantee that the subtraction remains positive: you look at it.
    if (without < 0) {
      return `${sample}Profit is not concentrated in five trades (${(share * 100).toFixed(0)}%), but without them the sign flips (${formatSigned(without)}): the rest does not stand on its own.`;
    }
    return `${sample}The result does not depend on a few trades: removing the best five leaves ${formatSigned(without)}.`;
  }
  if (wins <= 1) {
    return `${sample}All gross profit comes from ${wins === 0 ? "no trade" : "a single trade"}: that is not a strategy, it is one win. Remove it and the account is in loss.`;
  }
  return `${sample}More than half of the gain comes from five trades: without them the result is ${formatSigned(without)}. This is the G9/G10 gate and usually separates a strategy from a streak.`;
}

function Concentration({ closed }: { closed: StatsPayload["closed"] }) {
  const trades = closed.trades ?? 0;
  if (trades < 5) {
    return null;
  }
  // A filler 0 would be read as "the result does not depend on five
  // operations", which is just the conclusion that these numbers should support.
  const share =
    typeof closed.top5_share === "number" ? Math.max(0, Math.min(1, closed.top5_share)) : null;
  const without = typeof closed.pnl_without_top5 === "number" ? closed.pnl_without_top5 : null;
  const complete = share !== null && without !== null;
  const fragile = complete && share > 0.5;
  return (
    <section className="card" data-concentration>
      <header className="card-header">
        <h3>Concentration of the result</h3>
        <span className={`badge ${!complete ? "" : fragile ? "tone-bad" : "tone-good"}`}>
          {share !== null ? `${(share * 100).toFixed(0)}% in the top 5` : "no breakdown"}
        </span>
      </header>
      {share !== null ? (
        <div className="concentration-track" aria-hidden="true">
          <span style={{ width: `${share * 100}%` }} />
        </div>
      ) : null}
      <dl className="kv">
        <div className="kv-row">
          <dt>P&L total</dt>
          <dd className="mono">
            {typeof closed.pnl_net === "number" ? formatSigned(closed.pnl_net) : "—"}
          </dd>
        </div>
        <div className="kv-row">
          <dt>P&L without top 5</dt>
          <dd
            className={`mono ${
              without === null ? "" : without > 0 ? "tone-good" : without < 0 ? "tone-bad" : ""
            }`}
          >
            {without !== null ? formatSigned(without) : "—"}
          </dd>
        </div>
      </dl>
      <p className={fragile ? "tone-warn small" : "muted small"}>
        {complete
          ? concentrationNote({
              trades: closed.trades,
              wins: closed.wins,
              top5_share: closed.top5_share,
              pnl_without_top5: closed.pnl_without_top5,
            })
          : "The server did not send the concentration breakdown: without that data it cannot be said whether the result depends on five operations."}
      </p>
    </section>
  );
}

function formatSigned(value: number): string {
  return `${value > 0 ? "+" : ""}${Math.round(value)}`;
}

type EvidenceInput = {
  trades?: number;
  expectancy_r?: number;
  expectancy_ci80_low?: number;
};

/**
 * Does the average per trade show an advantage or is it luck?
 *
 * A positive average with few operations is read as "works"; the ground
 * The 80% interval is what separates that phrase from reality. Same
 * rule that the G gate of validation, said without jargon.
 */
export function evidenceNote(closed: EvidenceInput): string {
  const trades = closed.trades ?? 0;
  const expectancy = closed.expectancy_r ?? 0;
  const low = closed.expectancy_ci80_low ?? 0;
  const sample =
    trades < 30
      ? `With ${trades} ${trades === 1 ? "trade" : "trades"} the sample is short: useful to see the mechanics, not to conclude. `
      : "";
  if (low > 0) {
    return `${sample}The lower bound of the 80% interval is above zero (${formatSigned(low)} R): there are signs of edge, but more sample is needed to confirm it.`;
  }
  if (expectancy > 0) {
    return `${sample}The mean is positive (${formatSigned(expectancy)} R), but the 80% interval touches zero (${formatSigned(low)} R): the edge is not proven.`;
  }
  return `${sample}The mean is negative (${formatSigned(expectancy)} R) and the 80% interval falls to ${formatSigned(low)} R: with this data there is no proven edge; the system is losing.`;
}

function Evidence({ closed }: { closed: StatsPayload["closed"] }) {
  const trades = closed.trades ?? 0;
  if (trades === 0) return null;
  // Without mean or interval there is no verdict: saying "0.00 R" would be inventing
  // just the number that decides if the advantage is demonstrated.
  const expectancy = typeof closed.expectancy_r === "number" ? closed.expectancy_r : null;
  const low = typeof closed.expectancy_ci80_low === "number" ? closed.expectancy_ci80_low : null;
  const measured = expectancy !== null && low !== null;
  const tone = (value: number | null) =>
    value === null || value === 0 ? "" : value > 0 ? "tone-good" : "tone-bad";
  return (
    <section className="card" data-evidence>
      <header className="card-header">
        <h3>Does the system demonstrate an advantage?</h3>
        <span
          className={`badge ${
            low === null || low === 0 ? "" : low > 0 ? "tone-good" : "tone-bad"
          }`}
        >
          {low === null ? "no CI80 floor data" : `CI80 floor ${formatSigned(low)} R`}
        </span>
      </header>
      <dl className="kv">
        <div className="kv-row">
          <dt>Average result per operation</dt>
          <dd className={`mono ${tone(expectancy)}`}>
            {expectancy === null ? "—" : `${formatSigned(expectancy)} R`}
          </dd>
        </div>
        <div className="kv-row">
          <dt>Interval soil (80%)</dt>
          <dd className={`mono ${tone(low)}`}>{low === null ? "—" : `${formatSigned(low)} R`}</dd>
        </div>
        <div className="kv-row">
          <dt>Operations</dt>
          <dd className="mono">{trades}</dd>
        </div>
      </dl>
      <p className="muted small">
        {measured
          ? evidenceNote({
              trades,
              expectancy_r: closed.expectancy_r,
              expectancy_ci80_low: closed.expectancy_ci80_low,
            })
          : "The server did not send the hope or its interval: without those numbers you cannot tell if there is an advantage."}
      </p>
    </section>
  );
}

function RDistribution({ closed }: { closed: StatsPayload["closed"] }) {
  const buckets = Object.entries(closed.r_distribution ?? {});
  if (buckets.length === 0) return null;
  const total = buckets.reduce((sum, [, count]) => sum + count, 0);
  const peak = Math.max(...buckets.map(([, count]) => count), 1);
  return (
    <section className="card" data-r-distribution>
      <header className="card-header">
        <h3>Distribution of R</h3>
        <span className="muted small">
          {typeof closed.r_median === "number" ? `median ${Math.round(closed.r_median)} R` : "no median data"}
          {"·"}
          {typeof closed.expectancy_r === "number"
            ? `mean ${Math.round(closed.expectancy_r)} R`
            : "average without data"}
        </span>
      </header>
      {total === 0 ? (
        <p className="empty">No closed operations</p>
      ) : (
        <ul className="histogram">
          {buckets.map(([label, count]) => (
            <li key={label}>
              <span className="histogram-label">{label}</span>
              <span
                className="histogram-bar"
                // An empty section does not draw a bar: the minimum of 2% is so that
                // the sections with a single operation are seen, not to invent
                // presence where there is none.
                style={{
                  width: count === 0 ? "0%" : `${Math.max(2, (count / peak) * 100)}%`,
                  opacity: count === 0 ? 0 : 1,
                }}
                data-count={count}
              />
              <span className="histogram-value">{count}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function StatsPage() {
  const { snapshot } = useStore();
  const initialCapital = snapshot?.risk.limits.initial_capital ?? null;
  const [tab, setTab] = useState<Tab>("summary");
  const [stats, setStats] = useState<StatsPayload | null>(null);
  const marks = stats?.equity_marks ?? [];
  const sideBest = stats ? bestSide(stats.by_side ?? {}) : null;
  const [validation, setValidation] = useState<ValidationPayload | null>(null);
  const [funnel, setFunnel] = useState<FunnelPayload | null>(null);
  const [streaks, setStreaks] = useState<StreakSummary | null>(null);
  const [streaksError, setStreaksError] = useState(false);
  const [monteCarlo, setMonteCarlo] = useState<MonteCarloSummary | null>(null);
  const [monteCarloError, setMonteCarloError] = useState(false);
  const [riskSizing, setRiskSizing] = useState<RiskSizingSummary | null>(null);
  const [riskSizingError, setRiskSizingError] = useState(false);
  const [ratios, setRatios] = useState<RatioSummary | null>(null);
  const [ratiosError, setRatiosError] = useState(false);
  const [capture, setCapture] = useState<CaptureSummary | null>(null);
  const [captureError, setCaptureError] = useState(false);
  const [exits, setExits] = useState<ExitSummary | null>(null);
  const [exitsError, setExitsError] = useState(false);
  const [excursions, setExcursions] = useState<ExcursionSummary | null>(null);
  const [excursionsError, setExcursionsError] = useState(false);
  const [costStress, setCostStress] = useState<CostStressSummary | null>(null);
  const [costStressError, setCostStressError] = useState(false);
  const [benchmark, setBenchmark] = useState<BenchmarkSummary | null>(null);
  const [benchmarkError, setBenchmarkError] = useState(false);
  const [mcSeed, setMcSeed] = useState(1);
  const [mcBlock, setMcBlock] = useState(1);
  const [mcLot, setMcLot] = useState("");
  const [mcRetry, setMcRetry] = useState(0);
  const mcRetries = useRef(0);
  const [walkForward, setWalkForward] = useState<WalkForwardReport | null>(null);
  const [walkForwardError, setWalkForwardError] = useState<string | null>(null);
  const [wfWindows, setWfWindows] = useState(3);
  const [wfDays, setWfDays] = useState(5);
  const [wfGrid, setWfGrid] = useState("fast=5,9");
  const [wfRun, setWfRun] = useState({ windows: 3, days: 5, grid: "fast=5,9", seq: 0 });
  const [wfKeys, setWfKeys] = useState<WalkForwardKey[]>([]);
  const [wfExportError, setWfExportError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [trades, setTrades] = useState<Record<string, unknown>[] | null>(null);
  const [tradesError, setTradesError] = useState(false);
  const [loadedAt, setLoadedAt] = useState<number | null>(null);
  const [nonce, setNonce] = useState(0);
  const tick = useClock(5_000);
  // A new closure invalidates the figures: they are requested again on their own. The total does not
  // restarts with the session; using `daily_trades` would miss the first close
  // after midnight as long as it did not exceed the maximum of the previous day.
  const closed = snapshot?.stats as { closed?: { trades?: number } } | undefined;
  const closedTrades = typeof closed?.closed?.trades === "number" ? closed.closed.trades : null;
  const refreshAfter = closedTrades ?? snapshot?.risk.daily_trades ?? null;
  const entries = useMemo(() => (stats ? toEntries(stats.closed) : null), [stats]);
  const tradesSeen = useRef<number | null>(null);
  useEffect(() => {
    if (refreshAfter === null) return;
    const previous = tradesSeen.current;
    tradesSeen.current = refreshAfter;
    if (previous !== null && refreshAfter !== previous) setNonce((value) => value + 1);
  }, [refreshAfter]);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    api
      .stats()
      .then((payload) => {
        if (cancelled) return;
        setStats(payload as unknown as StatsPayload);
        setLoadedAt(Date.now());
      })
      .catch((cause: Error) => {
        if (!cancelled) setError(cause.message);
      });
    api
      .validation()
      .then((payload) => {
        if (!cancelled) setValidation(payload);
      })
      .catch(() => undefined);
    api
      .funnel()
      .then((payload) => {
        if (!cancelled) setFunnel(payload);
      })
      .catch(() => undefined);
    if (typeof api.streaks === "function") {
      api
        .streaks()
        .then((payload) => {
          if (cancelled) return;
          setStreaks(payload);
          setStreaksError(false);
        })
        .catch(() => {
          if (!cancelled) setStreaksError(true);
        });
    }
    if (typeof api.ratios === "function") {
      api
        .ratios()
        .then((payload) => {
          if (cancelled) return;
          setRatios(payload);
          setRatiosError(false);
        })
        .catch(() => {
          if (!cancelled) setRatiosError(true);
        });
    }
    if (typeof api.capture === "function") {
      api
        .capture()
        .then((payload) => {
          if (cancelled) return;
          setCapture(payload);
          setCaptureError(false);
        })
        .catch(() => {
          if (!cancelled) setCaptureError(true);
        });
    }
    if (typeof api.exits === "function") {
      api
        .exits()
        .then((payload) => {
          if (cancelled) return;
          setExits(payload);
          setExitsError(false);
        })
        .catch(() => {
          if (!cancelled) setExitsError(true);
        });
    }
    if (typeof api.excursions === "function") {
      api
        .excursions()
        .then((payload) => {
          if (cancelled) return;
          setExcursions(payload);
          setExcursionsError(false);
        })
        .catch(() => {
          if (!cancelled) setExcursionsError(true);
        });
    }
    if (typeof api.costStress === "function") {
      api
        .costStress()
        .then((payload) => {
          if (cancelled) return;
          setCostStress(payload);
          setCostStressError(false);
        })
        .catch(() => {
          if (!cancelled) setCostStressError(true);
        });
    }
    if (typeof api.benchmark === "function") {
      api
        .benchmark()
        .then((payload) => {
          if (cancelled) return;
          setBenchmark(payload);
          setBenchmarkError(false);
        })
        .catch(() => {
          if (!cancelled) setBenchmarkError(true);
        });
    }
    if (typeof api.monteCarlo === "function") {
      const lot = Number(mcLot.trim());
      api
        .monteCarlo({
          seed: mcSeed,
          ...(mcBlock > 1 ? { block: mcBlock } : {}),
          ...(Number.isInteger(lot) && lot >= 1 ? { lotSize: lot } : {}),
        })
        .then((payload) => {
          if (cancelled) return;
          mcRetries.current = 0;
          setMonteCarlo(payload);
          setMonteCarloError(false);
        })
        .catch(() => {
          if (cancelled) return;
          setMonteCarloError(true);
          // A refused or timed-out request retries by itself so the card does
          // not stay on the error line until the operator reloads the page.
          if (mcRetries.current >= 2) return;
          mcRetries.current += 1;
          window.setTimeout(() => setMcRetry((value) => value + 1), 700);
        });
    }
    if (typeof api.riskSizing === "function") {
      api
        .riskSizing()
        .then((payload) => {
          if (cancelled) return;
          setRiskSizing(payload);
          setRiskSizingError(false);
        })
        .catch(() => {
          if (!cancelled) setRiskSizingError(true);
        });
    }
    if (typeof api.walkForwardKeys === "function") {
      api
        .walkForwardKeys("reference")
        .then((payload) => {
          if (!cancelled) setWfKeys(payload.keys ?? []);
        })
        .catch(() => undefined);
    }
    if (typeof api.walkForward === "function") {
      api
        .walkForward({
          windows: wfRun.windows,
          days: wfRun.days,
          strategy: "reference",
          grid: wfRun.grid,
        })
        .then((payload) => {
          if (cancelled) return;
          setWalkForward(payload);
          setWalkForwardError(null);
        })
        .catch((cause: Error) => {
          if (cancelled) return;
          setWalkForward(null);
          setWalkForwardError(cause?.message || "request failed");
        });
    }
    api
      .trades({ limit: 500 })
      .then((rows) => {
        if (cancelled) return;
        setTrades(rows);
        setTradesError(false);
      })
      .catch(() => {
        if (!cancelled) setTradesError(true);
      });
    return () => {
      cancelled = true;
    };
  }, [nonce, mcSeed, mcBlock, mcLot, mcRetry, wfRun]);

  return (
    <div className="page">
      <h2 className="page-title">
        Statistics
        <span className="muted small">
          {/* The figures are read when you open the view: with the engine closing
              operations, keeping quiet about their antiquity would make them appear alive. */}
          {loadedAt !== null ? `read ${ageLabel(tick.getTime() - loadedAt)}` : "reading…"}
        </span>
        <button
          type="button"
          className="btn btn-ghost page-title-action"
          onClick={() => setNonce((value) => value + 1)}
        >
          Refresh
        </button>
      </h2>
      <div className="button-row" role="group" aria-label="Statistics sections">
        {TABS.map((value) => (
          <button
            key={value}
            type="button"
            className={value === tab ? "btn active" : "btn"}
            aria-pressed={value === tab}
            onClick={() => setTab(value)}
          >
            {TAB_LABELS[value]}
          </button>
        ))}
      </div>
      <div className="button-row stats-actions" role="group" aria-label="Statistics export">
        <button type="button" className="btn" data-stats-print onClick={() => window.print()}>
          export PDF
        </button>
      </div>
      {typeof api.statsSummaryCsvUrl === "function" ? (
        <div className="button-row stats-actions" role="group" aria-label="Statistics export">
          <a
            className="btn"
            href={api.statsSummaryCsvUrl()}
            download="ezur-summary.csv"
            data-stats-summary-csv
          >
            export summary csv
          </a>
        </div>
      ) : null}
      {stats && (tab === "hour" || tab === "clock" || tab === "month" || tab === "performance" || tab === "year") ? (
        <p className="muted small" data-hour-zone>
          {hourZoneNote(stats.timezone)}
        </p>
      ) : null}
      {error ? <p className="tone-bad">{error}</p> : null}
      {stats && (stats.closed.impossible_durations ?? 0) > 0 ? (
        <p className="tone-warn small" data-impossible-durations>
          {stats.closed.impossible_durations === 1
            ? "1 historical operation closes before opening."
            : `${stats.closed.impossible_durations} historical trades close before opening.`}{" "}
          These are impossible dates kept as-is. Average duration and the order of the
          curve include them, so they are not reliable to the letter.
        </p>
      ) : null}

      {validation ? (
        <section className="card" data-validation>
          <header className="card-header">
            <h3>Validation verdict</h3>
            <span
              className={
                validation.verdict === "APROBADA"
                  ? "badge tone-good"
                  : validation.verdict === "RECHAZADA"
                    ? "badge tone-bad"
                    : "badge tone-warn"
              }
            >
              {validation.verdict === "APROBADA"
                ? "Approved"
                : validation.verdict === "RECHAZADA"
                  ? "Rejected"
                  : validation.verdict}
            </span>
          </header>
          {validation.failed.length > 0 ? (
            <p className="tone-bad small">Failed: {validation.failed.join(", ")}</p>
          ) : null}
          {validation.not_measured.length > 0 ? (
            <p className="muted small">
              Not measured in this run: {validation.not_measured.join(", ")}
            </p>
          ) : null}
          <ul className="gate-list">
            {validation.outcomes.map((gate) => (
              <li key={gate.id} className={`gate gate-${gate.status}`}>
                <strong>{gate.id}</strong> {gate.description} · {gate.detail}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {funnel && tab === "summary" ? <FunnelPanel funnel={funnel} /> : null}

      {tab === "summary" && stats ? <Evidence closed={stats.closed} /> : null}

      {tab === "summary" ? (
        <RecordHalves
          trades={trades ?? []}
          loading={trades === null && !tradesError}
          error={tradesError}
        />
      ) : null}

      {tab === "hold" && stats ? <HoldTimeBands buckets={stats.hold_buckets} /> : null}

      {tab === "hold" ? (
        <section className="card">
          <header className="card-header">
            <h3>How to read the bands</h3>
            <span className="badge">fixed before the data</span>
          </header>
          <p className="muted small">
            Each band is one row from open to close. The upper bound belongs to the band: a
            60 minute trade stays in 15m to 1h. A negative duration is impossible data;
            it stays out of every band and is named by the warning above. The result describes
            this paper record only. It does not prove that a longer hold causes a better result.
          </p>
        </section>
      ) : null}

      {tab === "summary" ? (
        <section className="card">
          {stats && entries ? (
            <KvPanel
              entries={entries}
              emptyLabel="No closed operations"
            />
          ) : (
            <p className="empty">
              {error ? "Statistics could not be loaded." : "Loading…"}
            </p>
          )}
        </section>
      ) : null}

      {tab === "performance" ? (
        <GainDistribution
          trades={trades}
          loading={trades === null && !tradesError}
          error={tradesError}
        />
      ) : null}
      {tab === "year" ? (
        <YearBook trades={trades} loading={trades === null && !tradesError} error={tradesError} />
      ) : null}
      {tab === "performance" ? (
        <BestTrades trades={trades} loading={trades === null && !tradesError} error={tradesError} />
      ) : null}
      {tab === "performance" && stats ? <RDistribution closed={stats.closed} /> : null}
      {tab === "performance" && stats ? <Concentration closed={stats.closed} /> : null}
      {tab === "performance" ? (
        <StreakPanel
          summary={streaks}
          loading={streaks === null && !streaksError}
          error={streaksError}
        />
      ) : null}
      {tab === "performance" ? (
        <RatioPanel summary={ratios} loading={ratios === null && !ratiosError} error={ratiosError} />
      ) : null}
      {tab === "performance" ? (
        <CapturePanel summary={capture} loading={capture === null && !captureError} error={captureError} />
      ) : null}
      {tab === "performance" ? (
        <ExitPanel summary={exits} loading={exits === null && !exitsError} error={exitsError} />
      ) : null}
      {tab === "performance" ? (
        <MonteCarloPanel
          summary={monteCarlo}
          loading={monteCarlo === null && !monteCarloError}
          error={monteCarloError}
          onResample={() => setMcSeed((value) => value + 1)}
          block={mcBlock}
          lotSize={mcLot}
          onBlockChange={setMcBlock}
          onLotChange={setMcLot}
        />
      ) : null}
      {tab === "performance" ? (
        <RiskSizingPanel
          summary={riskSizing}
          loading={riskSizing === null && !riskSizingError}
          error={riskSizingError}
        />
      ) : null}
      {tab === "performance" ? (
        <WalkForwardPanel
          report={walkForward}
          loading={walkForward === null && walkForwardError === null}
          error={walkForwardError}
          windows={wfWindows}
          days={wfDays}
          grid={wfGrid}
          keys={wfKeys}
          onWindowsChange={setWfWindows}
          onDaysChange={setWfDays}
          onGridChange={setWfGrid}
          onRun={() => {
            setWalkForward(null);
            setWalkForwardError(null);
            setWfExportError(null);
            setWfRun((previous) => ({
              windows: wfWindows,
              days: wfDays,
              grid: wfGrid,
              seq: previous.seq + 1,
            }));
          }}
          onExport={() => {
            if (walkForward) downloadWalkForward(walkForward);
          }}
          onExportCanonical={(current) => {
            setWfExportError(null);
            const url = `${
              typeof api.walkForwardExportUrl === "function"
                ? api.walkForwardExportUrl({
                    windows: wfRun.windows,
                    days: wfRun.days,
                    strategy: current.strategy,
                    grid: wfRun.grid,
                  })
                : "/api/stats/walk-forward/export"
            }`;
            fetch(url)
              .then((response) => {
                if (!response.ok) throw new Error(`${response.status} ${response.statusText}`.trim());
                return response.text();
              })
              .then((text) => {
                const blob = new Blob([text], { type: "application/json;charset=utf-8" });
                const objectUrl = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = objectUrl;
                link.download = `ezur-bot-walk-forward-${new Date().toISOString().slice(0, 10)}.json`;
                document.body.appendChild(link);
                link.click();
                link.remove();
                window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
              })
              .catch((cause: Error) => setWfExportError(cause?.message || "export failed"));
          }}
        />
      ) : null}
      {tab === "performance" && wfExportError ? (
        <p className="muted small" data-wf-export-error>
          export failed · {wfExportError}
        </p>
      ) : null}
      {tab === "performance" && stats ? (
        <RecoveryPanel points={stats.equity} baseline={initialCapital} />
      ) : null}

      {tab === "review" ? (
        <ExcursionPanel
          summary={excursions}
          loading={excursions === null && !excursionsError}
          error={excursionsError}
        />
      ) : null}
      {tab === "review" ? (
        <CostStressPanel
          summary={costStress}
          loading={costStress === null && !costStressError}
          error={costStressError}
        />
      ) : null}
      {tab === "review" ? (
        <BenchmarkPanel
          summary={benchmark}
          loading={benchmark === null && !benchmarkError}
          error={benchmarkError}
        />
      ) : null}

      {tab === "performance" ? (
        <section className="card">
          {stats ? (
            <>
              <header className="card-header">
                <h3>Equity curve</h3>
                <span className="muted small">
                  {stats.equity.length} audited closes
                  {marks.length > 0 ? ` · ${marks.length} intraday marks (dashed)` : ""}
                  {initialCapital !== null ? ` · baseline ${formatValue(initialCapital, "price")}` : ""}
                </span>
              </header>
              <EquityChart points={stats.equity} marks={marks} baseline={initialCapital} />
              <header className="card-header underwater-head">
                <h3>Underwater</h3>
                <span className="muted small">
                  {initialCapital !== null
                    ? "distance to initial capital · peak marks 0%"
                    : "distance to first closing loaded (without initial capital) · peak marks 0%"}
                </span>
              </header>
              <Underwater points={stats.equity} baseline={initialCapital} />
              <h3>per day</h3>
              <BreakdownTable rows={stats.by_day ?? {}} />
            </>
          ) : (
            <p className="empty">
              {error ? "Statistics could not be loaded." : "Loading…"}
            </p>
          )}
        </section>
      ) : null}

      {tab === "drawdown" ? (
        stats ? (
          <DrawdownPanel points={stats.equity} baseline={initialCapital} />
        ) : (
          <p className="empty">
            {error ? "Statistics could not be loaded." : "Loading…"}
          </p>
        )
      ) : null}

      {tab === "whatif" ? (
        <WhatIfPanel rows={trades} initialCapital={initialCapital} loading={trades === null && !tradesError} />
      ) : null}

      {tab === "direction" ? (
        <section className="card">
          {stats ? (
            <>
              <BreakdownTable rows={stats.by_side ?? {}} />
              {sideBest ? (
                <p className="muted small" data-best-side>
                  Better side: {bestSideText(sideBest)}
                </p>
              ) : null}
            </>
          ) : (
            <p className="empty">
              {error ? "Statistics could not be loaded." : "Loading…"}
            </p>
          )}
        </section>
      ) : null}

      {tab === "hour" ? (
        <section className="card">
          {stats ? (
            <>
              <HourWinRate rows={stats.by_hour ?? {}} />
              <BreakdownTable rows={stats.by_hour ?? {}} />
              <h3>By day of the week</h3>
              <BreakdownTable rows={stats.by_weekday ?? {}} />
            </>
          ) : (
            <p className="empty">
              {error ? "Statistics could not be loaded." : "Loading…"}
            </p>
          )}
        </section>
      ) : null}

      {tab === "clock" ? (
        stats ? (
          <ClockHeatmap rows={stats.by_weekday_hour} timezone={stats.timezone} />
        ) : (
          <p className="empty">
            {error ? "Statistics could not be loaded." : "Loading…"}
          </p>
        )
      ) : null}

      {tab === "month" ? (
        <section className="card">
          {stats ? (
            <BreakdownTable rows={stats.by_month ?? {}} />
          ) : (
            <p className="empty">
              {error ? "Statistics could not be loaded." : "Loading…"}
            </p>
          )}
        </section>
      ) : null}

      {tab === "monthly" ? (
        <MonthlyHeatmap
          rows={trades}
          initialCapital={initialCapital}
          loading={trades === null && !tradesError}
        />
      ) : null}

      {tab === "rolling" ? (
        <RollingPanel rows={trades} loading={trades === null && !tradesError} />
      ) : null}

      {tab === "research" ? <ResearchHistoryPanel /> : null}
    </div>
  );
}