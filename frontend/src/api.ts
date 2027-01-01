import type { GateInfo } from "./gate";
import type { PaperReplayInfo, SnapshotData, SnapshotMessage } from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    // FastAPI responds with `{"detail": "..."}`: display the raw JSON in an alert
    // It only states the reason, and it gets in the way of reading it.
    const body = await response.text();
    let detail = body;
    try {
      const parsed = JSON.parse(body) as { detail?: unknown };
      if (typeof parsed?.detail === "string") detail = parsed.detail;
    } catch {
      // A body that is not JSON (proxy, error HTML) is displayed as is.
    }
    throw new Error(detail ? `${response.status}: ${detail}` : `${response.status}`);
  }
  return (await response.json()) as T;
}

export interface TradeQuery {
  limit?: number;
  offset?: number;
  mode?: string;
  side?: string;
  start?: string;
  end?: string;
}

function tradeQuery(params: TradeQuery, withLimit = false): string {
  const query = new URLSearchParams();
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  else if (withLimit) query.set("limit", "200");
  if (params.offset !== undefined) query.set("offset", String(params.offset));
  if (params.mode) query.set("mode", params.mode);
  if (params.side) query.set("side", params.side);
  if (params.start) query.set("start", params.start);
  if (params.end) query.set("end", params.end);
  return query.toString();
}

export interface AutoRiskPreset {
  risk_per_trade_pct: number;
  max_daily_loss_pct: number;
  max_trades_per_day: number;
  no_trade_after_consecutive_losses: number;
  loss_streak_cooldown_min?: number;
  cooldown_minutes: number;
  max_concurrent_positions: number;
  reasons: string[];
}

export interface AutoChange {
  ts: string;
  line: string;
  changed: Record<string, [number, number]>;
  before: Record<string, number>;
  after: Record<string, number>;
  effect?: string;
  reasons: string[];
  numbers: {
    trades: number;
    win_rate: number;
    expectancy_r: number;
    profit_factor: number;
    drawdown_pct: number;
    loss_streak: number;
    volatility: number | null;
    bucket: string | null;
  };
}

export interface AutoModeResponse {
  mode: "auto" | "manual";
  live: boolean;
  changes: AutoChange[];
  risk_now: { risk_per_trade_pct: number; max_trades_per_day: number; max_daily_loss_pct: number };
}

export interface HistoryLabYear {
  year: number;
  symbol: string;
  trades: number;
  win_rate: number;
  profit_factor: number;
  net_pct: number;
  buy_hold_pct: number;
  sharpe: number;
  max_drawdown_pct: number;
}

export interface HistoryLabResponse {
  available: boolean;
  generated_at?: string | null;
  method?: string | null;
  symbols?: string[];
  range?: { start?: string; end?: string; interval?: string } | null;
  rounds?: { split: string; train_years: string; test_year: number; winner: Record<string, number> }[];
  oos?: {
    trades?: number;
    win_rate?: number;
    profit_factor?: number;
    net_pct?: number;
    end_equity?: number;
    max_drawdown_pct?: number;
    sharpe?: number;
    bootstrap?: { draws: number; mean_r: number; p_value: number; significant: boolean };
    yearly?: HistoryLabYear[];
  };
  curve?: { t: number; equity: number }[];
  memory?: { strategy?: string; params?: Record<string, number>; enabled?: boolean; reason?: string } | null;
  preregistration_sha256?: string | null;
  preset?: { strategy: string; params: Record<string, number>; source: string; oos_net_pct?: number | null } | null;
}

export interface AnnualYearRow {
  year: number;
  trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  profit_factor: number;
  pnl_net: number;
  return_pct: number;
  max_drawdown: number;
  max_drawdown_pct: number;
  fees: number;
  start_equity: number;
  end_equity: number;
}

export interface AnnualMonteCarlo {
  runs: number;
  trades_per_year: number;
  risk_pct: number;
  seed: number;
  return_pct?: { p5: number; p25: number; median: number; p75: number; p95: number };
  max_drawdown_pct?: { median: number; p95: number };
  chance_losing_year?: number;
  chance_drawdown_over_20?: number;
  chance_ruin?: number;
  ruin_pct?: number;
}

export interface AnnualBacktestResponse {
  available: boolean;
  generated_at?: string;
  primary?: string;
  monte_carlo?: AnnualMonteCarlo;
  dataset?: {
    name: string;
    id: string;
    rows: number | null;
    first_ts: string | null;
    last_ts: string | null;
    sha256: string | null;
  };
  window?: { start: string | null; end: string | null };
  strategy?: { id: string; version: string };
  initial_capital?: number;
  risk_per_trade_pct?: number;
  breakeven_at_r?: number;
  fee_taker_bps?: number;
  years?: AnnualYearRow[];
  total?: AnnualYearRow;
  average?: {
    years: number;
    trades: number;
    win_rate: number;
    profit_factor: number;
    pnl_net: number;
    return_pct: number;
    cagr_pct: number;
  };
  best_year?: number | null;
  worst_year?: number | null;
  losing_years?: number[];
}

export interface PortfolioVariant {
  id: string;
  name: string;
  summary: string;
  slots: number;
  risk_pct: number;
  trades: number;
  profit_factor: number;
  pnl_net: number;
  avg_year: number;
  cagr_pct: number;
  max_drawdown_pct: number;
  peak_drawdown_pct: number;
  losing_years: number[];
  capital_for_24k: number | null;
}

export interface PortfolioCoin {
  symbol: string;
  trades: number;
  win_rate: number;
  profit_factor: number;
  pnl_net: number;
  max_drawdown_pct: number;
  avg_year: number;
  cagr_pct: number;
  losing_years: number[];
}

export interface PortfolioResponse {
  available: boolean;
  window?: { start: string; end: string; holdout: string };
  start_capital?: number;
  target_per_year?: number;
  note?: string;
  variants?: PortfolioVariant[];
  passing?: string[];
  coins?: PortfolioCoin[];
  walk_forward_coins?: {
    rows: Array<{
      year: number;
      passing: string[];
      trades: number;
      pnl: number;
      profit_factor: number;
      start_equity: number;
      end_equity: number;
    }>;
    total_pnl: number;
    end_equity: number;
    return_pct: number;
    years: number;
    cagr_pct: number;
  };
}

export interface JournalEntry {
  trade_id: number;
  note: string;
  tags: string[];
  updated_ts: string;
  cleared?: boolean;
}

export interface JournalInsightGroup {
  tag: string;
  trades: number;
  measured: number;
  wins: number;
  losses: number;
  flats: number;
  win_rate: number | null;
  net_pnl: number | null;
  avg_r: number | null;
  expectancy: number | null;
}

export interface JournalInsights {
  journaled: number;
  groups: JournalInsightGroup[];
  untagged: JournalInsightGroup;
  start?: string | null;
  end?: string | null;
}

export interface JournalTagRename {
  from: string;
  to: string;
  updated: number;
}

export interface JournalDigestEntry {
  trade_id: number;
  symbol: string;
  side: string;
  opened_ts: string | null;
  closed_ts: string | null;
  r_multiple: number | null;
  pnl_net: number | null;
  exit_reason: string | null;
  note: string;
  tags: string[];
}

export interface JournalDigestDay {
  date: string;
  trades: number;
  measured: number;
  wins: number;
  losses: number;
  flats: number;
  win_rate: number | null;
  net_pnl: number | null;
  avg_r: number | null;
  notes: number;
  entries: JournalDigestEntry[];
}

export interface JournalDigestWeek {
  week_start: string;
  week_end: string;
  trades: number;
  measured: number;
  wins: number;
  losses: number;
  flats: number;
  win_rate: number | null;
  net_pnl: number | null;
  avg_r: number | null;
  notes: number;
}

export interface JournalDigestTotals {
  trades: number;
  measured: number;
  wins: number;
  losses: number;
  flats: number;
  win_rate: number | null;
  net_pnl: number | null;
  avg_r: number | null;
  journaled: number;
  notes: number;
}

export interface JournalDigest {
  entries: JournalDigestEntry[];
  days: JournalDigestDay[];
  weeks: JournalDigestWeek[];
  totals: JournalDigestTotals;
  tags: JournalInsightGroup[];
  start?: string | null;
  end?: string | null;
}

export interface CalendarDay {
  date: string;
  trades: number;
  measured: number;
  wins: number;
  losses: number;
  net_pnl: number | null;
}

export interface CalendarMonth {
  month: string;
  days: CalendarDay[];
  start?: string;
  end?: string;
}

export interface StreakOutcome {
  trades: number;
  wins: number;
  win_rate: number | null;
}

export interface StreakSpan {
  count: number;
  started_ts?: string | null;
  ended_ts?: string | null;
}

export interface StreakSummary {
  trades: number;
  measured: number;
  flats: number;
  unmeasured: number;
  current: { kind: "win" | "loss" | "none"; count: number; started_ts?: string | null };
  longest_win: StreakSpan;
  longest_loss: StreakSpan;
  after_loss: StreakOutcome;
  after_win: StreakOutcome;
  after_two_losses: StreakOutcome;
  first_ts?: string | null;
  last_ts?: string | null;
}

export interface RatioSummary {
  trades: number;
  measured: number;
  unmeasured: number;
  wins: number;
  losses: number;
  initial_capital: number;
  mean_return_pct: number | null;
  std_return_pct: number | null;
  downside_pct: number | null;
  sharpe: number | null;
  sortino: number | null;
  calmar: number | null;
  max_drawdown_pct: number | null;
  profit_factor: number | null;
  expectancy: number | null;
  ready: boolean;
}

export interface CaptureTopRow {
  sum: number;
  count: number;
  share_pct: number | null;
  without_pnl: number | null;
}

export interface CaptureRankRow {
  rank: number;
  id: number;
  pnl_net: number;
  date: string | null;
  exit_reason: string | null;
  share_pct: number | null;
  cumulative_pct: number | null;
}

export interface CaptureSummary {
  trades: number;
  measured: number;
  unmeasured: number;
  wins: number;
  losses: number;
  gross_profit: number;
  gross_loss: number;
  net_pnl: number | null;
  top: Record<"1" | "3" | "5", CaptureTopRow>;
  rows: CaptureRankRow[];
  rows_total: number;
  ready: boolean;
}

export interface ExitBucket {
  reason: string;
  trades: number;
  unmeasured: number;
  wins: number;
  losses: number;
  win_rate: number | null;
  gross_profit: number;
  gross_loss: number;
  net_pnl: number | null;
  profit_factor: number | null;
  avg_pnl: number | null;
  avg_r: number | null;
}

export interface ExitSummary {
  trades: number;
  measured: number;
  unmeasured: number;
  reasons: ExitBucket[];
  best: string | null;
  worst: string | null;
  all: ExitBucket;
  ready: boolean;
}

export interface ExcursionRow {
  id: number | null;
  symbol: string;
  side: string;
  opened_ts: string | null;
  closed_ts: string | null;
  exit_reason: string;
  realized_r: number | null;
  mfe_r: number | null;
  mae_r: number | null;
  capture: number | null;
  giveback_r: number | null;
  bars: number;
  covered: boolean;
  reason: string | null;
}

export interface ExcursionGroup {
  count: number;
  avg_mfe_r: number | null;
  avg_mae_r: number | null;
  avg_realized_r: number | null;
  avg_giveback_r?: number | null;
  avg_capture_pct?: number | null;
  pct_went_negative?: number | null;
}

export interface ExcursionStopped {
  count: number;
  avg_mfe_r: number | null;
  avg_mae_r: number | null;
  pct_mfe_above_half_r: number | null;
}

export interface ExcursionSummary {
  trades: number;
  covered: number;
  uncovered: number;
  misaligned: number;
  no_risk: number;
  invalid: number;
  measured: number;
  unmeasured: number;
  available: boolean;
  reason: string | null;
  source: string;
  timeframe: string;
  symbol: string;
  ready: boolean;
  avg_mfe_r: number | null;
  avg_mae_r: number | null;
  avg_realized_r: number | null;
  winners: ExcursionGroup;
  losers: ExcursionGroup;
  stopped: ExcursionStopped;
  left_on_table_r: number | null;
  rows: ExcursionRow[];
  rows_total: number;
  rows_truncated: boolean;
  note: string;
}

export interface CostScenario {
  multiple: number;
  net: number;
  delta: number;
  net_pct: number | null;
  profit_factor: number | null;
  wins: number;
  losses: number;
  measured: number;
}

export interface SlippageScenario {
  bps_per_side: number;
  extra_cost: number;
  net: number;
  delta: number;
  net_pct: number | null;
  profit_factor: number | null;
  wins: number;
  losses: number;
  measured: number;
  skipped: number;
}

export interface CostStressSummary {
  trades: number;
  measured: number;
  unmeasured: number;
  initial_capital: number;
  net_total: number;
  net_total_pct: number | null;
  fees_total: number;
  net_before_fees: number;
  fees_per_trade: number | null;
  fees_share_of_gross_pct: number | null;
  break_even_fee_multiple: number | null;
  profitable_before_fees: boolean;
  scenarios: CostScenario[];
  slippage_scenarios: SlippageScenario[];
  slippage_skipped: number;
  ready: boolean;
  note: string;
}

export interface BenchmarkWindow {
  start_ts: string | null;
  end_ts: string | null;
  start_price: number | null;
  end_price: number | null;
  bars: number;
}

export interface BenchmarkSummary {
  available: boolean;
  reason: string | null;
  symbol: string;
  timeframe: string;
  source: string;
  trades: number;
  measured: number;
  unmeasured: number;
  initial_capital: number;
  ready: boolean;
  window: BenchmarkWindow | null;
  bot_pnl: number | null;
  bot_return_pct: number | null;
  buy_hold_pnl: number | null;
  buy_hold_return_pct: number | null;
  difference_pct: number | null;
  outperformed: boolean | null;
  bot_max_drawdown_pct: number | null;
  buy_hold_max_drawdown_pct: number | null;
  note: string;
}

export interface MonteCarloLotRounding {
  lot_size: number;
  active: boolean;
  rounded_trades: number;
  skipped_trades: number;
  unscalable_trades: number;
  skipped_draw_pct: number | null;
  mean_final_unrounded: number | null;
  mean_final_rounded: number | null;
  mean_final_delta: number | null;
  final_net_rounded: {
    p05: number | null;
    p25: number | null;
    p50: number | null;
    p75: number | null;
    p95: number | null;
  };
  drawdown_pct_rounded: { p50: number | null; p95: number | null; worst: number | null };
  loss_probability_rounded: number | null;
  ruin_probability_rounded: number | null;
  note: string;
}

export interface MonteCarloSummary {
  rows: number;
  trades: number;
  measured: number;
  unmeasured: number;
  runs: number;
  horizon: number;
  seed: number;
  initial_capital: number | null;
  ruin_pct: number;
  small_sample: boolean;
  final_net: {
    p05: number | null;
    p25: number | null;
    p50: number | null;
    p75: number | null;
    p95: number | null;
  };
  drawdown_pct: { p50: number | null; p95: number | null; worst: number | null };
  loss_probability: number | null;
  ruin_probability: number | null;
  note: string;
  method: string;
  block?: number;
  lot_rounding?: MonteCarloLotRounding;
}

export interface TradeReplayBar {
  t: string;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
  r_close: number | null;
  r_high: number | null;
  r_low: number | null;
  in_trade: boolean;
}

export interface TradeReplayTrade {
  id: number | null;
  symbol: string;
  side: string;
  units: number | null;
  entry_price: number | null;
  exit_price: number | null;
  stop_price: number | null;
  target_price: number | null;
  opened_ts: string | null;
  closed_ts: string | null;
  pnl_net: number | null;
  r_multiple: number | null;
  exit_reason: string;
}

export interface TradeReplaySummary {
  available: boolean;
  reason: string | null;
  trade: TradeReplayTrade;
  bars: TradeReplayBar[];
  open_index: number | null;
  close_index: number | null;
  padding: number;
  risk_distance: number | null;
  realized_r: number | null;
  best_r: number | null;
  worst_r: number | null;
  bars_total: number;
  trade_bars: number;
  note: string;
  source?: string;
  timeframe?: string;
  symbol?: string;
}

export interface RiskSizingLevel {
  risk_pct: number;
  ruin_probability: number | null;
  loss_probability: number | null;
  median_final_multiple: number | null;
  p05_final_multiple: number | null;
  p95_final_multiple: number | null;
  median_max_drawdown_pct: number | null;
  p95_max_drawdown_pct: number | null;
  expected_growth_pct: number | null;
}

export interface RiskSizingSummary {
  trades: number;
  measured: number;
  unmeasured: number;
  wins: number;
  losses: number;
  flats: number;
  initial_capital: number | null;
  current_risk_pct: number | null;
  win_rate: number | null;
  loss_rate: number | null;
  avg_win_r: number | null;
  avg_loss_r: number | null;
  payoff: number | null;
  expectancy_r: number | null;
  kelly_pct: number | null;
  half_kelly_pct: number | null;
  quarter_kelly_pct: number | null;
  levels: RiskSizingLevel[];
  runs: number;
  horizon: number;
  ruin_pct: number;
  seed: number;
  ready: boolean;
  small_sample: boolean;
  method: string;
  note: string;
}

export interface WalkForwardWindowRun {
  window: number;
  params: Record<string, string | number | boolean>;
  trades: number;
  expectancy_r: number;
  profit_factor: number;
  pnl_net: number;
  max_drawdown: number;
  verdict: string;
  first_day: string;
  last_day: string;
}

export interface WalkForwardCombination {
  params: Record<string, string | number | boolean>;
  windows: number;
  trades: number;
  mean_expectancy_r: number;
  worst_window_pnl: number;
  consistency: number;
  runs: WalkForwardWindowRun[];
}

export interface WalkForwardWindow {
  window: number;
  days: number;
  first_day: string;
  last_day: string;
}

export interface WalkForwardGridAxis {
  key: string;
  values: Array<string | number>;
  count: number;
}

export interface WalkForwardGridOverview {
  axes: WalkForwardGridAxis[];
  trials: number;
  summary: string;
}

export interface WalkForwardDeflated {
  mean_r: number;
  trials: number;
  windows: number;
  spread_r: number;
  penalty_r: number;
  deflated_r: number;
  spread_known: boolean;
}

export interface WalkForwardKey {
  key: string;
  type: "integer" | "number";
  default: string | number | null;
  minimum: string | number | null;
  maximum: string | number | null;
  exclusive_minimum?: string | number | null;
  description?: string;
}

export interface WalkForwardReport {
  schema?: string;
  strategy: string;
  windows: WalkForwardWindow[];
  combinations: WalkForwardCombination[];
  ranking: Record<string, string | number | boolean>[];
  note: string;
  experiments: string[];
  grid?: WalkForwardGridOverview;
  deflated?: WalkForwardDeflated | null;
  request?: {
    strategy: string;
    windows: number;
    days_per_window: number;
    bars: number;
    grid: Record<string, Array<string | number>>;
  };
}

export interface UpdateInfo {
  current: string;
  latest: string | null;
  available: boolean;
  installable?: boolean;
  url: string | null;
  notes: string | null;
  local_notes?: string | null;
  asset_name?: string | null;
  asset_url?: string | null;
  digest?: string | null;
  size?: number | null;
  signature_ok?: boolean;
  signature_error?: string | null;
  blocked_reason?: string | null;
  auto_update?: boolean;
  auto_state?: string | null;
  auto_error?: string | null;
  auto_version?: string | null;
  auto_last_check?: string | null;
  checked_at: string | null;
  error: string | null;
}

export const api = {
  health: () =>
    request<{ status: string; storage?: { db: string; pid: number } }>("/api/health"),
  status: () => request<SnapshotMessage>("/api/status"),
  riskDrawdown: (window: "24h" | "7d" | "all" = "all") =>
    request<RiskDrawdownResponse>(`/api/dashboard/risk?window=${window}`),
  update: () => request<UpdateInfo>("/api/update"),
  doctor: () =>
    request<{ ok: boolean; checks: { label: string; value: string; ok: boolean }[] }>(
      "/api/doctor",
    ),
  installUpdate: () =>
    request<{ installed: boolean; version: string; restart: boolean; staged?: string | null; target?: string }>(
      "/api/update/install",
      { method: "POST" },
    ),
  brain: () => request<import("./brain").BrainPayload>("/api/brain"),
  paperGoal: () => request<import("./types").PaperGoalInfo>("/api/paper-goal"),
  paperTest: () => request<import("./types").PaperTestInfo>("/api/paper-test"),
  paperShadow: () => request<import("./types").PaperShadowInfo>("/api/paper-shadow"),
  runPaperShadow: (force = false) =>
    request<import("./types").PaperShadowInfo>(`/api/paper-shadow${force ? "?force=true" : ""}`, {
      method: "POST",
    }),
  paperReplay: () => request<PaperReplayInfo>("/api/paper-replay"),
  gate: () => request<GateInfo>("/api/gate"),
  research: () => request<import("./types").ResearchInfo>("/api/research"),
  researchHistory: () => request<import("./types").ResearchHistoryInfo>("/api/research/history"),
  agent: () => request<import("./types").AgentInfo>("/api/agent"),
  runAgent: (maxProposals = 3) =>
    request<{ started: boolean; running: boolean; progress?: { stage?: string; detail?: string } }>(
      "/api/agent/run",
      { method: "POST", body: JSON.stringify({ max_proposals: maxProposals }) },
    ),
  rollbackAgent: (versionId: number) =>
    request<{ active: import("./types").AgentVersion | null; agent: import("./types").AgentInfo }>(
      "/api/agent/rollback",
      { method: "POST", body: JSON.stringify({ version_id: versionId }) },
    ),
  repoAgent: () => request<import("./types").RepoAgentInfo>("/api/repo-agent"),
  runRepoAgent: (dryRun = false) =>
    request<import("./types").RepoAgentReport>("/api/repo-agent/run", {
      method: "POST",
      body: JSON.stringify({ dry_run: dryRun }),
    }),
  runPaperReplay: (force = false) =>
    request<PaperReplayInfo>(`/api/paper-replay${force ? "?force=true" : ""}`, {
      method: "POST",
    }),
  autoMode: () => request<AutoModeResponse>("/api/auto-mode"),
  setAutoMode: (mode: "auto" | "manual") =>
    request<AutoModeResponse & { applied?: unknown }>("/api/auto-mode", {
      method: "POST",
      body: JSON.stringify({ mode }),
    }),
  historyLab: () => request<HistoryLabResponse>("/api/history-lab"),
  annualBacktest: () => request<AnnualBacktestResponse>("/api/backtest/annual"),
  runAnnualBacktest: (datasetPath?: string) =>
    request<AnnualBacktestResponse>("/api/backtest/annual", {
      method: "POST",
      body: JSON.stringify(datasetPath ? { dataset_path: datasetPath } : {}),
    }),
  presets: () =>
    request<{
      presets: Array<{
        id: string;
        name: string;
        summary: string;
        risk_pct: number;
        coin: string;
        measured: {
          trades: number;
          win_rate: number;
          profit_factor: number;
          pnl_net: number;
          return_pct: number;
          max_drawdown: number;
          max_drawdown_pct: number;
          avg_year: number;
          cagr_pct: number;
          losing_years: number[];
          capital_for_24k: number | null;
        };
        patch: Record<string, unknown>;
      }>;
    }>("/api/presets"),
  applyPreset: (id: string) =>
    request<{ preset: string; config: Record<string, unknown> }>("/api/presets/apply", {
      method: "POST",
      body: JSON.stringify({ id }),
    }),
  portfolio: () => request<PortfolioResponse>("/api/portfolio"),
  panicOn: () => request<{ panic: boolean }>("/api/panic", { method: "POST" }),
  panicOff: () => request<{ panic: boolean }>("/api/panic", { method: "DELETE" }),
  autostart: () =>
    request<{ supported: boolean; enabled: boolean; command: string | null; expected?: string }>("/api/autostart"),
  setAutostart: (enabled: boolean) =>
    request<{ supported: boolean; enabled: boolean; command: string | null }>("/api/autostart", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  restart: () =>
    request<{ running: boolean; restarts: number; crashes: number; last_error: string | null }>("/api/restart"),
  funnel: () =>
    request<{
      stages: Record<string, number>;
      verdicts: Record<string, number>;
      survival_rate: number;
      by_strategy: Record<string, { experiments: number; verdicts: Record<string, number> }>;
    }>("/api/funnel"),
  strategyComparison: () => request<StrategyComparisonResponse>("/api/strategies/comparison"),
  systemAlerts: () => request<SystemAlertsResponse>("/api/dashboard/alerts"),
  ackSystemAlert: (id: string) =>
    request<{ acked: number; id: string; acked_at: string | null }>("/api/dashboard/alerts/ack", {
      method: "POST",
      body: JSON.stringify({ id }),
    }),
  setAlertThresholds: (drawdown_alert_pct: number, drawdown_critical_pct: number) =>
    request<{ saved: boolean; thresholds: { drawdown_alert_pct: number; drawdown_critical_pct: number } }>(
      "/api/dashboard/alerts/thresholds",
      {
        method: "POST",
        body: JSON.stringify({ drawdown_alert_pct, drawdown_critical_pct }),
      },
    ),
  alerts: () =>
    request<{
      enabled: boolean;
      reason?: string;
      config_enabled?: boolean;
      channel?: string;
      min_level?: string;
      url_configured?: boolean;
      file_path?: string | null;
      desktop_toast?: boolean;
      dedupe_window_s?: number;
      queued?: number;
      sent?: number;
      failed?: number;
      dropped?: number;
      deduped?: number;
      filtered?: number;
    }>("/api/alerts"),
  liveStatus: () =>
    request<{
      mode: string;
      broker: string;
      environment: string;
      can_start: boolean;
      live_enabled: boolean;
      adapter_implemented: boolean;
      confirmation_set: boolean;
      dry_run: boolean;
      keys_present: boolean;
      kill_switch: boolean;
      kill_switch_file: string;
      limits: {
        max_order_notional_usd: number;
        max_position_notional_usd: number;
        max_daily_loss_usd: number;
        max_orders_per_day: number;
        allowed_symbols: string[];
        leverage: number;
        margin_mode: string;
        attach_tp_sl: boolean;
      };
      status: Record<string, unknown> | null;
      recent_orders?: Array<Record<string, unknown>>;
      funding?: {
        rate_bps_8h: number | null;
        next_utc: string;
        filter_bps_8h: number;
        source: string;
        file: string | null;
      };
    }>("/api/live/status"),
  liveKill: () =>
    request<{ kill_switch: boolean; path: string }>("/api/live/kill", { method: "POST" }),
  liveKillOff: () =>
    request<{ kill_switch: boolean; path: string }>("/api/live/kill", { method: "DELETE" }),
  liveArm: (confirm: boolean) =>
    request<{
      armed: boolean;
      missing: string[];
      restarting: boolean;
      written?: boolean;
      mode: string;
    }>("/api/live/arm", { method: "POST", body: JSON.stringify({ confirm }) }),
  liveDisarm: () =>
    request<{ armed: boolean; restarting: boolean; written?: boolean; mode: string }>(
      "/api/live/disarm",
      { method: "POST" },
    ),
  config: () => request<Record<string, unknown>>("/api/config"),
  patchConfig: (patch: Record<string, unknown>) =>
    request<Record<string, unknown>>("/api/config", {
      method: "PUT",
      body: JSON.stringify({ patch }),
    }),
  riskAutoPreview: () => request<AutoRiskPreset>("/api/risk/auto"),
  riskAutoApply: () =>
    request<{ preset: AutoRiskPreset; config: Record<string, unknown> }>("/api/risk/auto", {
      method: "POST",
    }),
  statsResetPreview: () =>
    request<{ trades: number; backtests: number; events: number }>("/api/stats/reset/preview"),
  resetStats: (includeBacktests = false) =>
    request<{ deleted: Record<string, number> }>("/api/stats/reset", {
      method: "POST",
      body: JSON.stringify({ include_backtests: includeBacktests }),
    }),
  resetConfig: () =>
    request<Record<string, unknown>>("/api/config/reset", { method: "POST" }),
  strategySchema: (id?: string) =>
    request<{
      available: string[];
      active: string;
      id: string;
      params_schema: Record<string, unknown>;
    }>(`/api/strategy/schema${id ? `?strategy_id=${encodeURIComponent(id)}` : ""}`),
  bot: (action: string) =>
    request<{ status: string }>(`/api/bot/${action}`, { method: "POST" }),
  rebuildEquity: () =>
    request<{
      rebuilt: boolean;
      ok: boolean;
      started: boolean;
      backup: string | null;
      issues: string[];
      equity: number | null;
      error: string | null;
    }>("/api/equity/rebuild", { method: "POST" }),
  closePosition: () =>
    request<{ closed: boolean }>("/api/position/close", { method: "POST" }),
  cancelOrders: () =>
    request<{ cancelled: boolean; count: number }>("/api/orders/cancel", { method: "POST" }),
  emergency: (on: boolean) =>
    request<{ emergency: boolean }>("/api/emergency", {
      method: on ? "POST" : "DELETE",
    }),
  trades: (params: TradeQuery = {}) =>
    request<Record<string, unknown>[]>(`/api/trades?${tradeQuery(params, true)}`),
  tradesCsvUrl: (params: TradeQuery = {}) => {
    const query = tradeQuery(params);
    return `/api/trades/export.csv${query ? `?${query}` : ""}`;
  },
  tradeReplay: (tradeId: number | string, padding = 3) =>
    request<TradeReplaySummary>(
      `/api/trades/${encodeURIComponent(String(tradeId))}/replay?padding=${padding}`,
    ),
  journal: () => request<{ entries: Record<string, JournalEntry> }>("/api/journal"),
  saveJournal: (tradeId: number, entry: { note: string; tags: string[] }) =>
    request<JournalEntry>(`/api/journal/${tradeId}`, {
      method: "PUT",
      body: JSON.stringify(entry),
    }),
  clearJournal: (tradeId: number) =>
    request<JournalEntry>(`/api/journal/${tradeId}`, { method: "DELETE" }),
  renameJournalTag: (from: string, to: string) =>
    request<JournalTagRename>("/api/journal/tags/rename", {
      method: "POST",
      body: JSON.stringify({ from, to }),
    }),
  journalInsights: (params: { start?: string; end?: string } = {}) => {
    const query = new URLSearchParams();
    if (params.start) query.set("start", params.start);
    if (params.end) query.set("end", params.end);
    const suffix = query.toString();
    return request<JournalInsights>(`/api/journal/insights${suffix ? `?${suffix}` : ""}`);
  },
  journalDigest: (params: { start?: string; end?: string } = {}) => {
    const query = new URLSearchParams();
    if (params.start) query.set("start", params.start);
    if (params.end) query.set("end", params.end);
    const suffix = query.toString();
    return request<JournalDigest>(`/api/journal/digest${suffix ? `?${suffix}` : ""}`);
  },
  journalExportUrl: (params: { start?: string; end?: string } = {}) => {
    const query = new URLSearchParams();
    if (params.start) query.set("start", params.start);
    if (params.end) query.set("end", params.end);
    const suffix = query.toString();
    return `/api/journal/export.md${suffix ? `?${suffix}` : ""}`;
  },
  statsCalendar: (month: string) =>
    request<CalendarMonth>(`/api/stats/calendar?month=${encodeURIComponent(month)}`),
  streaks: () => request<StreakSummary>("/api/stats/streaks"),
  ratios: () => request<RatioSummary>("/api/stats/ratios"),
  capture: () => request<CaptureSummary>("/api/stats/capture"),
  exits: () => request<ExitSummary>("/api/stats/exits"),
  excursions: () => request<ExcursionSummary>("/api/stats/excursions"),
  costStress: () => request<CostStressSummary>("/api/stats/cost-stress"),
  benchmark: () => request<BenchmarkSummary>("/api/stats/benchmark"),
  monteCarlo: (params: {
    seed?: number;
    runs?: number;
    horizon?: number;
    ruinPct?: number;
    lotSize?: number;
    block?: number;
  } = {}) => {
    const query = new URLSearchParams();
    if (params.seed !== undefined) query.set("seed", String(params.seed));
    if (params.runs !== undefined) query.set("runs", String(params.runs));
    if (params.horizon !== undefined) query.set("horizon", String(params.horizon));
    if (params.ruinPct !== undefined) query.set("ruin_pct", String(params.ruinPct));
    if (params.lotSize !== undefined) query.set("lot_size", String(params.lotSize));
    if (params.block !== undefined) query.set("block", String(params.block));
    const suffix = query.toString();
    return request<MonteCarloSummary>(`/api/stats/monte-carlo${suffix ? `?${suffix}` : ""}`);
  },
  riskSizing: (params: { seed?: number; runs?: number; horizon?: number; ruinPct?: number } = {}) => {
    const query = new URLSearchParams();
    if (params.seed !== undefined) query.set("seed", String(params.seed));
    if (params.runs !== undefined) query.set("runs", String(params.runs));
    if (params.horizon !== undefined) query.set("horizon", String(params.horizon));
    if (params.ruinPct !== undefined) query.set("ruin_pct", String(params.ruinPct));
    const suffix = query.toString();
    return request<RiskSizingSummary>(`/api/stats/risk-sizing${suffix ? `?${suffix}` : ""}`);
  },
  walkForward: (params: {
    windows?: number;
    days?: number;
    bars?: number;
    strategy?: string;
    grid?: string;
  } = {}) => {
    const query = new URLSearchParams();
    if (params.windows !== undefined) query.set("windows", String(params.windows));
    if (params.days !== undefined) query.set("days", String(params.days));
    if (params.bars !== undefined) query.set("bars", String(params.bars));
    if (params.strategy) query.set("strategy", params.strategy);
    if (params.grid !== undefined) query.set("grid", params.grid);
    const suffix = query.toString();
    return request<WalkForwardReport>(`/api/stats/walk-forward${suffix ? `?${suffix}` : ""}`);
  },
  walkForwardExportUrl: (params: {
    windows?: number;
    days?: number;
    bars?: number;
    strategy?: string;
    grid?: string;
  } = {}) => {
    const query = new URLSearchParams();
    if (params.windows !== undefined) query.set("windows", String(params.windows));
    if (params.days !== undefined) query.set("days", String(params.days));
    if (params.bars !== undefined) query.set("bars", String(params.bars));
    if (params.strategy) query.set("strategy", params.strategy);
    if (params.grid !== undefined) query.set("grid", params.grid);
    const suffix = query.toString();
    return `/api/stats/walk-forward/export${suffix ? `?${suffix}` : ""}`;
  },
  walkForwardKeys: (strategy = "reference") => {
    const query = new URLSearchParams();
    if (strategy) query.set("strategy", strategy);
    const suffix = query.toString();
    return request<{ schema: string; strategy: string; keys: WalkForwardKey[] }>(
      `/api/stats/walk-forward/keys${suffix ? `?${suffix}` : ""}`,
    );
  },
  statsSummaryCsvUrl: (params: { start?: string; end?: string } = {}) => {
    const query = new URLSearchParams();
    if (params.start) query.set("start", params.start);
    if (params.end) query.set("end", params.end);
    const suffix = query.toString();
    return `/api/stats/summary.csv${suffix ? `?${suffix}` : ""}`;
  },
  events: (options: number | { limit?: number; level?: string } = 200) => {
    const { limit, level } = typeof options === "number" ? { limit: options, level: undefined } : options;
    const params = new URLSearchParams({ limit: String(limit ?? 200) });
    if (level) params.set("level", level);
    return request<Record<string, unknown>[]>(`/api/events?${params.toString()}`);
  },
  stats: () => request<Record<string, unknown>>("/api/stats"),
  validation: () =>
    request<{
      verdict: string;
      failed: string[];
      not_measured: string[];
      outcomes: {
        id: string;
        description: string;
        status: string;
        measured: number | null;
        threshold: string;
        detail: string;
      }[];
    }>("/api/validation"),
  chart: (tf: string, limit = 500, symbol?: string | null) =>
    request<{
      primary: string;
      symbol?: string;
      timeframe: string;
      candles: SnapshotData["chart"]["candles"];
    }>(
      `/api/chart/history?tf=${tf}&limit=${limit}${
        symbol ? `&symbol=${encodeURIComponent(symbol)}` : ""
      }`,
    ),
  validate: (path: string) =>
    request<Record<string, unknown>>("/api/data/validate", {
      method: "POST",
      body: JSON.stringify({ path }),
    }),
  datasets: () => request<string[]>("/api/datasets"),
  runBacktest: (
    datasetPath: string,
    options: { stress?: boolean; save?: boolean; start?: string; end?: string } = {},
  ) =>
    request<BacktestRunResponse>("/api/backtest/run", {
      method: "POST",
      body: JSON.stringify({
        dataset_path: datasetPath,
        stress: options.stress ?? true,
        save: options.save ?? true,
        ...(options.start ? { start: options.start } : {}),
        ...(options.end ? { end: options.end } : {}),
      }),
    }),
  backtestStrategies: () =>
    request<{ active: string; items: { id: string; version: string; params: Record<string, unknown> }[] }>(
      "/api/backtest/strategies",
    ),
  compareBacktests: (datasetPath: string, strategies: string[]) =>
    request<CompareResponse>("/api/backtest/compare", {
      method: "POST",
      body: JSON.stringify({ dataset_path: datasetPath, strategies }),
    }),
  backtestRuns: () =>
    request<{
      runs: Record<string, unknown>[];
      has_more: boolean;
      next_cursor: string | null;
    }>("/api/backtest/runs"),
  alertsTest: () =>
    request<{ sent: boolean; reason: string | null; config_enabled?: boolean }>("/api/alerts/test", {
      method: "POST",
    }),
};

export interface GateOutcome {
  id: string;
  description: string;
  status: string;
  measured: number | null;
  threshold: string;
  detail: string;
}

export interface ValidationReport {
  verdict: string;
  failed: string[];
  not_measured: string[];
  outcomes: GateOutcome[];
}

export interface CompareRow {
  run_id: string;
  strategy_id: string;
  strategy_version: string;
  dataset_id: string;
  run_group: string;
  verdict: string;
  trades: number;
  gates: ValidationReport;
  metrics: Record<string, number | null>;
  rejections?: Record<string, number>;
}

export interface CompareResponse {
  dataset_id: string;
  run_group: string;
  rows: CompareRow[];
}

export interface StrategyComparisonMetrics {
  trades: number | null;
  win_rate: number | null;
  profit_factor: number | null;
  expectancy_r: number | null;
  max_drawdown: number | null;
  pnl_net: number | null;
  pnl_gross: number | null;
  fees: number | null;
  top5_share: number | null;
}

export interface StrategyComparisonRow {
  strategy_id: string;
  strategy_version: string;
  active: boolean;
  error?: string;
  trades: number;
  metrics: StrategyComparisonMetrics | Record<string, never>;
  gates: { verdict: string; failed: string[]; not_measured: string[] };
  equity: number[];
}

export interface StrategyComparisonResponse {
  dataset: { name: string; label: string; id: string; rows: number | null; note: string };
  active: string;
  generated_at: string;
  rows: StrategyComparisonRow[];
}

export interface DrawdownPoint {
  ts: string | null;
  equity: number;
  peak: number;
  drawdown_pct: number;
}

export interface DrawdownPeriod {
  depth_pct: number;
  peak_equity: number;
  trough_equity: number;
  peak_ts: string | null;
  trough_ts: string | null;
  recovered: boolean;
  duration_s: number | null;
  recovery_s: number | null;
}

export interface RiskDrawdownResponse {
  status: "ok" | "attention" | "critical";
  generated_at: string;
  mode: string | null;
  engine_status: string;
  blocked: boolean;
  points: number;
  equity: number | null;
  peak_equity: number;
  current_drawdown_pct: number;
  max_drawdown_pct: number;
  max_drawdown_usd: number;
  recovery_pct?: number;
  underwater?: boolean;
  worst_periods?: DrawdownPeriod[];
  drawdown_alert_pct: number;
  drawdown_critical_pct: number;
  window?: "24h" | "7d" | "all";
  windows?: string[];
  range_start?: string | null;
  thresholds?: { drawdown_alert_pct: number; drawdown_critical_pct: number };
  curve: DrawdownPoint[];
  risk: {
    equity: number | null;
    open_risk: number;
    open_risk_pct: number | null;
    daily_pnl: number;
    daily_trades: number;
    daily_loss_limit: number;
    daily_loss_used: number;
    daily_loss_pct_used: number | null;
    trades_pct_used: number | null;
    risk_per_trade_pct: number;
    max_daily_loss_pct: number;
    max_trades_per_day: number;
    max_drawdown_limit_pct: number;
    initial_capital: number;
    consecutive_losses: number;
    no_trade_after_consecutive_losses: number;
  };
  auto_preset: AutoRiskPreset | null;
  note: string;
}

export interface SystemAlert {
  id: string;
  severity: "warning" | "critical";
  title: string;
  detail: string;
  value?: number | null;
  acked?: boolean;
}

export interface SystemAlertHistoryEntry {
  id: string;
  severity: "warning" | "critical";
  title: string;
  detail: string;
  first_seen: string | null;
  last_seen: string | null;
  resolved_at: string | null;
  acked_at: string | null;
  count: number;
}

export interface SystemAlertsResponse {
  status: "ok" | "attention" | "critical";
  summary: string;
  checked_at: string;
  alerts: SystemAlert[];
  history?: SystemAlertHistoryEntry[];
  checks: {
    engine_status: string | null;
    engine_mode: string | null;
    ready: boolean;
    ready_reasons: string[];
    last_bar_age_s: number | null;
    feed_status: string | null;
    feed_record_age_s: number | null;
    recent_errors: number;
    recent_error_window_min: number;
    drawdown_pct: number | null;
    drawdown_alert_pct: number;
    drawdown_critical_pct?: number;
    notifier_failed: number;
    notifier_dropped: number;
  };
  thresholds?: { drawdown_alert_pct: number; drawdown_critical_pct: number };
}

export interface BacktestRunResponse {
  run_id: string;
  dataset_id: string;
  config_hash: string;
  run_group: string | null;
  trades: number;
  metrics: Record<string, number>;
  metrics_closed?: Record<string, number>;
  diagnostics?: {
    rejections?: Record<string, number>;
    rows?: number;
    dataset_sessions?: number;
    gaps?: number;
    open_position?: Record<string, unknown> | null;
    pending_orders?: number;
    marked_to_market?: boolean;
  };
  verdict: string;
  validation: ValidationReport;
  experiment_id: string;
}

export type ConnectionState = "connecting" | "open" | "closed";

export function connectSnapshotStream(
  onSnapshot: (data: SnapshotData) => void,
  onState: (state: ConnectionState) => void,
  timing: { baseMs?: number; maxMs?: number } = {},
): () => void {
  const baseMs = Math.max(100, timing.baseMs ?? 2000);
  const maxMs = Math.max(baseMs, timing.maxMs ?? 30_000);
  let socket: WebSocket | null = null;
  let closed = false;
  let retry: ReturnType<typeof setTimeout> | null = null;
  let failures = 0;
  // Whether a snapshot ever arrived on the current/successful link. A failed
  // reconnect attempt is a retry ("connecting"), not a fresh first load: the
  // red "No connection to ezur" banner must only appear when the retry loop
  // has actually given up (socket error) or before any data has ever arrived.
  let received = false;
  let gaveUp = false;

  const open = () => {
    if (closed) return;
    onState("connecting");
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${protocol}://${window.location.host}/api/ws`);
    socket = ws;
    ws.onopen = () => {
      if (ws !== socket) return;
      failures = 0;
      gaveUp = false;
      onState("open");
    };
    ws.onmessage = (event) => {
      if (ws !== socket) return;
      try {
        const message = JSON.parse(event.data) as SnapshotMessage;
        if (message.type === "snapshot") {
          received = true;
          onSnapshot(message.data);
        }
      } catch {
        // A corrupt frame should not crash the stream or prevent the next one.
      }
    };
    ws.onclose = () => {
      // A socket that a newer attempt replaced must not schedule a retry, or
      // two loops end up connecting to the same server.
      if (ws !== socket) return;
      socket = null;
      if (closed) {
        onState("closed");
        return;
      }
      // Data already on screen + a dropped link + an automatic retry pending:
      // the amber "Reconnecting with ezur" banner is the right one, not red.
      if (received && !gaveUp) {
        onState("connecting");
      } else {
        onState("closed");
      }
      if (closed) return;
      failures += 1;
      const step = Math.min(maxMs, baseMs * 2 ** (failures - 1));
      // Jitter keeps several open tabs from retrying in lockstep.
      const wait = Math.round(step * (0.8 + Math.random() * 0.4));
      retry = setTimeout(open, wait);
    };
    ws.onerror = () => {
      // The error belongs to this socket only. Reading the shared variable
      // here would close a newer, working connection. A socket error marks
      // the retry loop as given up for this round: the red banner is honest.
      if (ws === socket) {
        gaveUp = true;
        ws.close();
      }
    };
  };

  open();
  return () => {
    closed = true;
    if (retry) clearTimeout(retry);
    const ws = socket;
    socket = null;
    ws?.close();
  };
}