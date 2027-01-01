/** Mirror of server/schemas.py. Keep field names and literals identical. */

export const SNAPSHOT_VERSION = 1;

export type PhaseStatus = "pending" | "active" | "done" | "failed" | "skipped";
export type MetricFormat =
  | "number"
  | "price"
  | "pct"
  | "ratio"
  | "text"
  | "duration"
  | "boolean";
export type MetricTone = "neutral" | "good" | "bad" | "warn";
export type ZoneKind = "band" | "line" | "box" | "region";
export type MarkerKind = "entry" | "exit" | "phase" | "note" | "warning";
export type SeriesMode = "raw" | "normalized" | "percent";
export type SeriesAxis = "overlay" | "secondary";
export type EngineStatus = "stopped" | "running" | "paused" | "error";
export type RunMode = "backtest" | "dry_run" | "paper" | "live";
export type Side = "long" | "short";

export interface Quote {
  last: number | null;
  bid: number | null;
  ask: number | null;
  spread_bps?: number | null;
  change: number | null;
  change_pct: number | null;
  ts: string | null;
}

export interface Instrument {
  symbol: string;
  role: "primary" | "context";
  enabled: boolean;
  tick_size: number;
  tick_value: number;
  point_value: number | null;
  currency: string;
  decimals: number;
}

export interface PhaseHistoryEvent {
  status: PhaseStatus;
  ts: string | null;
}

export interface Phase {
  key: string;
  label: string;
  status: PhaseStatus;
  ts: string | null;
  detail: string | null;
  /** Condition missing to proceed; published by the strategy. */
  missing?: string | null;
  /** Start of current status, measured by the engine. */
  since?: string | null;
  /** Signal candles carried over to the current state. */
  age_bars?: number | null;
  /** Transitions observed since the motor is following the phase. */
  changes?: number;
  /** Most recent transitions, from oldest to newest. */
  history?: PhaseHistoryEvent[];
}

export interface KvEntry {
  label: string;
  value: number | string | boolean | null;
  format: MetricFormat;
  unit: string | null;
  tone: MetricTone;
  group: string | null;
}

export interface Signal {
  key: string;
  side: Side;
  strength: number | null;
  reason: string | null;
  ts: string;
  valid_until: string | null;
  stop_price: number;
  target_price: number | null;
}

export interface Zone {
  id: string;
  kind: ZoneKind | string;
  from_ts: string;
  price_low: number;
  price_high: number;
  label: string | null;
  to_ts: string | null;
  style: Record<string, unknown>;
  active: boolean;
  source: "strategy" | "engine" | "user";
  meta: Record<string, unknown>;
}

export interface Marker {
  id: string;
  ts: string;
  price: number;
  kind: MarkerKind | string;
  side: Side | "none";
  label: string | null;
  source: "strategy" | "engine" | "user";
  meta: Record<string, unknown>;
}

export interface Candle {
  t: string;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

export interface SeriesValue {
  t: string;
  v: number;
}

export interface Series {
  symbol: string;
  label: string | null;
  mode: SeriesMode;
  axis: SeriesAxis;
  visible: boolean;
  values: SeriesValue[];
}

export interface Chart {
  primary: string;
  timeframe: string;
  timeframes: string[];
  candles: Candle[];
  series: Series[];
  zones: Zone[];
  markers: Marker[];
}

export interface StrategyBlock {
  id: string;
  name: string;
  version: string;
  /** Candlestick time frame used by the strategy (not the one in the chart). */
  timeframe?: string;
  state: string;
  state_label: string;
  phases: Phase[];
  metrics: Record<string, KvEntry>;
  signal: Signal | null;
  rejection: Record<string, string> | null;
  rejections?: Record<string, number>;
  /** UTC weekdays with no new entries at the fill bar (0=Monday .. 6=Sunday). */
  excluded_entry_weekdays?: number[];
  /** UTC hours with no new entries at the fill bar (0..23). */
  excluded_entry_hours?: number[];
}

export interface Position {
  symbol: string;
  side: Side;
  units: number;
  entry_price: number;
  stop_price: number;
  target_price: number | null;
  opened_ts: string;
  unrealized: number | null;
  r_open: number | null;
  breakeven?: boolean;
  trailing?: boolean;
}

export interface PaperEvent {
  kind: "opened" | "closed";
  ts: string;
  symbol: string;
  side: string;
  units: number | null;
  price: number | null;
  stop_price: number | null;
  target_price: number | null;
  pnl_net: number | null;
  r_multiple: number | null;
  exit_reason: string | null;
}

export interface Order {
  id: string;
  symbol: string;
  side: Side;
  units: number;
  kind: "market" | "limit";
  price: number;
  status: "pending" | "filled" | "cancelled" | "rejected";
  created_ts: string;
  stop_price: number | null;
  target_price: number | null;
  signal_key: string;
  /** Signal risk budget; the actual fill may reduce it. */
  risk_budget?: number;
}

export interface EdgeMeasure {
  expectancy_r: number | null;
  cost_r: number | null;
  timeframe: string | null;
  scope: string;
  passes: boolean | null;
  reason: string | null;
  detail: string;
}

export interface RejectionExplain {
  ts: string;
  code: string;
  explain: string;
}

export interface Risk {
  equity: number;
  peak_equity?: number | null;
  open_risk: number;
  daily_pnl: number;
  daily_trades: number;
  blocked: boolean;
  block_reason: string | null;
  block_count: number;
  block_detail?: string | null;
  edge?: EdgeMeasure | null;
  limits: Record<string, number>;
  rejection_recent?: RejectionExplain[];
  rejection_window?: number;
}

export interface Session {
  id: string;
  label: string;
  is_open: boolean;
  open_ts: string | null;
  close_ts: string | null;
  phase: "pre" | "open" | "close" | "closed";
}

export interface DataInfo {
  provider: string;
  quality: "ok" | "degraded" | "stale" | "unknown";
  last_bar_ts: string | null;
  staleness_ms: number;
  bars_available: number;
}

export interface UiHints {
  panels: string[];
  theme: "dark" | "light";
  locale: string;
}

export interface PromotionCheck {
  name: string;
  passed: boolean;
  value: number | string | null;
  threshold: string | null;
  reason: string | null;
}

export interface Promotion {
  required: boolean;
  passed: boolean;
  reason: string | null;
  mode: string;
  size_factor: number | null;
  configured_risk_pct: number | null;
  effective_risk_pct: number | null;
  pbo: number | null;
  pbo_threshold: string | null;
  dsr: number | null;
  dsr_threshold: string | null;
  candidate: string | null;
  stress_candidate: string | null;
  config_hash: string | null;
  wfa_oos_trades: number | null;
  wfa_folds: number | null;
  wfa_pf: number | null;
  stress_pf: number | null;
  blocking_gate: string | null;
  blocking_detail: string | null;
  blocking_value: number | string | null;
  blocking_threshold: string | null;
  checks: PromotionCheck[];
  cycle_path: string | null;
  cycle_generated_at: string | null;
  cycle_id: string | null;
}

export interface PortfolioMember {
  symbol: string;
  status: string;
  has_position: boolean;
  has_pending: boolean;
  side: string | null;
  units: number;
  open_risk: number;
  unrealized: number;
  last_price: number | null;
  block_reason: string | null;
}

export interface PortfolioInfo {
  enabled: boolean;
  symbols: string[];
  open_positions: number;
  max_concurrent: number;
  open_risk: number;
  max_open_risk_pct: number;
  unrealized: number;
  members: PortfolioMember[];
}

export interface GoalInfo {
  target_per_year: number;
  start_capital: number;
  avg_year: number;
  capital_for_target: number;
  closed_dd_pct: number;
  marked_dd_pct: number;
  profit_factor: number;
  win_rate: number;
  trades: number;
  years: Record<string, number>;
  losing_years: number[];
  rule: string;
  construction: string;
  brake: string;
}

export interface RHistogramBucket {
  key: string;
  label: string;
  count: number;
}

export interface PaperGoalInfo {
  start: string;
  target_trades: number;
  target_pf: number;
  trades: number;
  wins: number;
  losses: number;
  flat: number;
  gross_profit: number;
  gross_loss: number;
  /** Gross win over gross loss; null while there is no losing trade. */
  profit_factor: number | null;
  has_losses: boolean;
  has_wins: boolean;
  win_rate: number;
  avg_r: number;
  /** Average money of a winning trade (0 without wins). */
  avg_win: number;
  /** Average money lost on a losing trade, as a positive amount (0 without losses). */
  avg_loss: number;
  /** avg_win / avg_loss; null while there is no winning or no losing trade. */
  payoff_ratio: number | null;
  /** Win rate that breaks even at this payoff, 0 to 1; null without wins or losses. */
  breakeven_win_rate: number | null;
  /** True when the test's win rate is above the breakeven win rate. */
  beats_breakeven: boolean | null;
  /** Net money per closed trade. */
  expectancy: number;
  net: number;
  max_drawdown: number;
  /** Longest time under the best day, in days; 0 when the money never fell. */
  max_drawdown_days: number;
  /** Time under the best day right now, in days; 0 when the money is at a high. */
  drawdown_days: number;
  /** Longest run of losing trades in a row; 0 without losses. */
  longest_loss_streak: number;
  /** Money lost in the longest losing run; 0 without losses. */
  longest_loss_streak_pnl: number;
  /** Longest run of winning trades in a row; 0 without wins. */
  longest_win_streak: number;
  /** Money made in the longest winning run; 0 without wins. */
  longest_win_streak_pnl: number;
  /** Net money divided by the deepest fall; null while the money never fell. */
  recovery_factor: number | null;
  /** Shape of the test in R: five buckets from under -1R to over 2R. */
  r_histogram?: RHistogramBucket[];
  /** Profit factor after removing the single best trade; null without losses left. */
  pf_without_best?: number | null;
  /** Profit factor after removing the 3 best trades; null without losses left. */
  pf_without_top3?: number | null;
  /** Net money after removing the single best trade. */
  net_without_best?: number;
  /** Net money after removing the 3 best trades. */
  net_without_top3?: number;
  /** Profit factor after each closed trade, in close order; null before the first loss. */
  cumulative_pf?: { trade: number; pf: number | null }[];
  /** Sample standard deviation of the trade R multiples; null under two trades with an R. */
  r_std?: number | null;
  /** Average R divided by its standard error; null without a spread. */
  t_stat?: number | null;
  /** Total trades needed for the t-statistic to reach 2.0 at this average and spread; null once reached. */
  t_trades_needed?: number | null;
  /** Closed trades per day since the test started; null without trades or elapsed time. */
  trades_per_day?: number | null;
  /** Days left at this pace; null without a pace or once the test is full. */
  eta_days?: number | null;
  /** UTC date (YYYY-MM-DD) the test closes at this pace; null without a pace. */
  eta_date?: string | null;
  /** Average time in a trade in hours; null without usable open timestamps. */
  avg_hold_hours: number | null;
  avg_win_hold_hours: number | null;
  avg_loss_hold_hours: number | null;
  days: number;
  trades_to_go: number;
  progress_pct: number;
  on_track: boolean;
  reached: boolean;
  status: "empty" | "below" | "on_track" | "passed";
}

export interface PaperReplayInfo {
  available: boolean;
  computing: boolean;
  cached?: boolean;
  started?: boolean;
  key: string;
  window: { start: string; end: string };
  note: string;
  symbols?: string[];
  trades?: number;
  net?: number;
  return_pct?: number;
  profit_factor?: number;
  win_rate?: number;
  max_drawdown?: number;
  max_drawdown_pct?: number;
  fees?: number;
  funding?: number;
  years?: Record<string, number>;
  losing_years?: number[];
  goal?: PaperGoalInfo;
  computed_at?: string;
}

export interface PaperTestTrade {
  status: "open" | "closed";
  symbol: string;
  side: string;
  units: number;
  entry_price: number;
  exit_price: number | null;
  stop_price: number | null;
  target_price: number | null;
  opened_ts: string;
  closed_ts: string | null;
  pnl_net: number;
  r_multiple: number | null;
  exit_reason: string;
  unrealized?: number;
  r_open?: number | null;
}

export interface PaperEquityPoint {
  ts: string;
  net: number;
}

export interface PaperShadowInfo {
  available: boolean;
  computing: boolean;
  cached?: boolean;
  started?: boolean;
  reason?: string;
  key?: string;
  start?: string;
  end?: string | null;
  symbols?: string[];
  trades?: number;
  open?: number;
  net?: number;
  profit_factor?: number | null;
  win_rate?: number;
  avg_r?: number;
  max_drawdown?: number;
  max_drawdown_pct?: number;
  equity?: PaperEquityPoint[];
  rows?: PaperTestTrade[];
  note?: string;
  computed_at?: string;
}

export interface PaperHoldCoin {
  symbol: string;
  start_price: number;
  end_price: number;
  return_pct: number | null;
}

export interface PaperBuyHoldInfo {
  available: boolean;
  reason?: string;
  start?: string;
  end?: string | null;
  symbols?: string[];
  initial?: number;
  coins?: PaperHoldCoin[];
  equal_weight_pct?: number;
  equal_weight_net?: number;
  btc_pct?: number | null;
  equity?: PaperEquityPoint[];
  note?: string;
  computed_at?: string;
}

export interface PaperTestInfo {
  start: string;
  goal: PaperGoalInfo;
  trades: PaperTestTrade[];
  equity: PaperEquityPoint[];
  shadow: PaperShadowInfo;
  buy_hold?: PaperBuyHoldInfo;
  last_bar?: string | null;
  next_check?: string | null;
}

export interface ResearchIdea {
  name: string;
  passes: boolean;
  cagr7: number;
  why: string;
  family?: string;
  source?: string;
}

export interface ResearchNumbers {
  trades: number;
  profit_factor: number;
  win_rate: number;
  net: number;
  max_drawdown_pct: number;
  marked_max_drawdown_pct: number;
  losing_years: number[];
  cagr7: number;
}

export interface ResearchRisk {
  risk_pct: number;
  max_concurrent: number;
  max_open_risk_pct: number;
  max_correlation: number;
  short_weight: number;
  vol_target: number | null;
  brake_limit: number;
  brake_floor: number;
  brake_halt: number;
}

export interface ResearchInfo {
  available: boolean;
  round?: string;
  generated_utc?: string | null;
  window?: { start?: string; end?: string };
  hypotheses?: { rules: number; strategy: number; proposals?: number; ensemble?: number; crowd?: number; overlay?: number; day?: number; hour?: number; breadth?: number; ethbtc?: number; regime?: number; month?: number; vol?: number; sentiment?: number; onchain?: number; timeframe?: number; combo?: number };
  labels?: { rules: string; strategy: string; proposals?: string; ensemble?: string; crowd?: string; overlay?: string; day?: string; hour?: string; breadth?: string; ethbtc?: string; regime?: string; month?: string; vol?: string; sentiment?: string; onchain?: string; timeframe?: string; combo?: string };
  tested_line?: string;
  risk?: ResearchRisk | null;
  tested?: number;
  passed?: number;
  baseline?: ResearchNumbers;
  chosen?: ResearchNumbers & { name: string; stage: string };
  decision?: { ship: boolean; reason: string; name: string; stage: string; engine_match: boolean };
  rules?: ResearchIdea[];
  strategy?: ResearchIdea[];
  proposals?: ResearchIdea[];
  crowd?: ResearchIdea[];
  overlay?: ResearchIdea[];
  day?: ResearchIdea[];
  hour?: ResearchIdea[];
  breadth?: ResearchIdea[];
  ethbtc?: ResearchIdea[];
  regime?: ResearchIdea[];
  month?: ResearchIdea[];
  vol?: ResearchIdea[];
  sentiment?: ResearchIdea[];
  onchain?: ResearchIdea[];
  timeframe?: ResearchIdea[];
  combo?: ResearchIdea[];
  engine_match?: boolean;
  monte_carlo?: {
    runs: number;
    median_return_pct: number;
    median_max_drawdown_pct: number;
    chance_losing_year: number;
    chance_ruin: number;
  } | null;
  note?: string;
  source?: string;
}

export interface ResearchHistoryFamily {
  family: string;
  name: string;
  source: string;
  passes: boolean;
  cagr7: number;
  why: string;
}

export interface ResearchHistoryRound {
  round: string;
  generated_utc?: string | null;
  tested: number;
  passed: number;
  ship: boolean;
  decision: string;
  reason: string;
  baseline_cagr7: number;
  best: ResearchHistoryFamily | null;
  families: ResearchHistoryFamily[];
  prior_trials: number;
  seeded: number;
}

export interface ResearchHistoryInfo {
  available: boolean;
  rounds?: ResearchHistoryRound[];
  count?: number;
  tested?: number;
  passed?: number;
  best_round?: string;
  best_family?: ResearchHistoryFamily | null;
  note?: string;
}

export interface AgentProposalResult {
  passes?: boolean;
  why?: string;
  family?: string;
  changes?: Record<string, unknown>;
  checks?: Record<string, { passes?: boolean; why?: string }>;
  stages?: Record<string, Record<string, unknown>>;
  daily_sharpe?: number | null;
  elapsed_s?: number;
  [key: string]: unknown;
}

export interface AgentProposal {
  id: string;
  name: string;
  rule: string;
  why: string;
  expected?: { statement?: string; direction?: string; evidence?: string } | Record<string, unknown>;
  params?: Record<string, unknown>;
  status: string;
  result?: AgentProposalResult | null;
  created_ts?: string | null;
  decided_ts?: string | null;
}

export interface AgentRound {
  id: string;
  created_ts: string;
  trigger: string;
  decision?: string | null;
  proposals?: number | null;
  passed?: number | null;
  promoted?: string | null;
}

export interface AgentBucket {
  key: string;
  label: string;
  trades?: number;
  win_rate?: number | null;
  expectancy_r?: number | null;
  profit_factor?: number | null;
  net?: number;
  line?: string;
}

export interface AgentVersion {
  id: number;
  version: string;
  created_ts: string;
  status: string;
  source: string;
  proposal_id: string;
  strategy_id: string;
  params: Record<string, unknown>;
  note: string;
  metrics: Record<string, unknown>;
}

export interface AgentInfo {
  available: boolean;
  round?: Record<string, unknown> | null;
  round_id?: string | null;
  rounds?: AgentRound[];
  proposals?: AgentProposal[];
  attribution?: {
    trades?: number;
    skipped?: number;
    overall?: Record<string, number | null>;
    top_wins?: AgentBucket[];
    top_mistakes?: AgentBucket[];
    skipped_top?: Array<{ reason: string; count: number; line: string }>;
    note?: string;
  };
  memory?: {
    total: number;
    failed: number;
    passed: number;
    families?: Record<string, { failed: number; passed: number }>;
    blocked_families?: string[];
    closest?: { name?: string; why?: string; family?: string; score?: number } | null;
    prior_trials?: number;
  };
  versions?: AgentVersion[];
  active_version?: AgentVersion | null;
  running?: boolean;
  progress?: { stage?: string; detail?: string };
  schedule?: { mode?: string; next_due?: string | null; last_round?: string | null };
  note?: string;
}

export interface RepoAgentBlocked {
  kind: string;
  context: string;
  failures: number;
  since?: string;
  until?: string;
  cooldown_minutes?: number;
  retry_in_s?: number;
  cooling?: boolean;
  last_detail?: string;
  last_ts?: string;
}

export interface RepoAgentRecent {
  window?: number;
  wins?: number;
  tries?: number;
  rate?: number;
}

export interface RepoAgentTrend {
  direction?: string;
  recent_rate?: number;
  overall_rate?: number;
  delta?: number;
}

export interface RepoAgentContext {
  wins: number;
  losses: number;
  tries: number;
  rate: number;
  recency_rate?: number;
  confidence?: number;
  streak?: number;
  win_streak?: number;
  last?: string | null;
}

export interface RepoAgentKind {
  wins: number;
  losses: number;
  tries: number;
  rate: number;
  recency_rate?: number;
  streak?: number;
  win_streak?: number;
  confidence?: number;
  last?: string | null;
  recent?: RepoAgentRecent;
  contexts?: Record<string, RepoAgentContext>;
}

export interface RepoAgentLast {
  ts?: string;
  kind?: string;
  context?: string;
  title?: string;
  score?: number;
  ok?: boolean;
  detail?: string;
  probe?: boolean;
  explore?: boolean;
}

export interface RepoAgentInfo {
  available?: boolean;
  report_line?: string;
  hit_rate?: number;
  wins?: number;
  tries?: number;
  recent?: RepoAgentRecent;
  trend?: RepoAgentTrend;
  per_kind?: Record<string, RepoAgentKind>;
  blocked?: RepoAgentBlocked[];
  last?: RepoAgentLast | null;
  memory_path?: string;
  idle_cycles?: number;
  note?: string;
}

export interface RepoAgentRunResult {
  ok?: boolean;
  changed?: string[];
  detail?: string;
}

export interface RepoAgentReport {
  report_line?: string;
  chosen?: { kind?: string; context?: string; title?: string } | null;
  result?: RepoAgentRunResult | null;
  memory?: {
    hit_rate?: number;
    wins?: number;
    tries?: number;
    per_kind?: Record<string, RepoAgentKind>;
    blocked?: RepoAgentBlocked[];
    last?: RepoAgentLast | null;
  };
  dry_run?: boolean;
}

export interface SnapshotData {
  status: EngineStatus;
  mode: RunMode;
  session: Session;
  data: DataInfo;
  instruments: Instrument[];
  quotes: Record<string, Quote>;
  chart: Chart;
  strategy: StrategyBlock;
  position: Position | null;
  /** Every open trade of the account (multi-symbol portfolio). */
  positions?: Position[];
  portfolio?: PortfolioInfo | null;
  /** The 24,000 a year goal card numbers (static, from the 0.2.80 report). */
  goal?: GoalInfo | null;
  /** The paper forward test: 40 closed paper trades with a profit factor above 1.335. */
  paper_goal?: PaperGoalInfo | null;
  /** The newest paper trade opens and closes, newest first. */
  paper_events?: PaperEvent[];
  orders: Order[];
  risk: Risk;
  /** Profile gate verdict; null if no promotion required. */
  promotion?: Promotion | null;
  stats: Record<string, unknown>;
  day_stats: Record<string, unknown>;
  rejections: Record<string, number>;
  settings: Record<string, unknown>;
  ui: UiHints;
}

export interface SnapshotMessage {
  type: "snapshot";
  v: number;
  ts: string;
  data: SnapshotData;
}

export const PHASE_STATUSES: PhaseStatus[] = [
  "pending",
  "active",
  "done",
  "failed",
  "skipped",
];

export const ZONE_KINDS: ZoneKind[] = ["band", "line", "box", "region"];

export const MARKER_KINDS: MarkerKind[] = [
  "entry",
  "exit",
  "phase",
  "note",
  "warning",
];