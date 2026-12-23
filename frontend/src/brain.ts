/** Types and tiny helpers for the visible "brain" panel. Mirrors `server/brain.py`. */

export type BrainTone = "ok" | "watch" | "bad" | "off";
export type BrainAction = "trade" | "wait" | "brake" | "off";

export interface BrainDecision {
  sentence: string;
  tone: BrainTone;
  action: BrainAction;
  reasons: string[];
  panic: boolean;
  bucket: "open" | "midday" | "close" | string;
}

export interface BrainPanic {
  on: boolean;
  reasons: string[];
  drawdown_pct: number;
  daily_loss_pct: number;
  loss_streak: number;
}

export interface BrainToday {
  trades: number;
  wins: number;
  losses: number;
  pnl: number;
  best: number;
  worst: number;
  sentence: string;
  day: string;
}

export interface PresetEvidence {
  label: string;
  text: string;
  tone?: "plain" | "good" | "bad" | string;
}

export interface PresetBase {
  risk_per_trade_pct: number;
  max_trades_per_day: number;
  max_daily_loss_pct: number;
}

export interface PresetBasis {
  trades: number;
  min_sample: number;
  win_rate_pct: number;
  expectancy_r: number;
  profit_factor: number;
  drawdown_pct: number;
  loss_streak: number;
  volatility: number | null;
  bucket: string;
}

export interface BrainPreset {
  risk_per_trade_pct: number;
  max_daily_loss_pct: number;
  max_trades_per_day: number;
  no_trade_after_consecutive_losses: number;
  loss_streak_cooldown_min?: number;
  cooldown_minutes: number;
  max_concurrent_positions: number;
  reasons: string[];
  bucket?: string;
  volatility?: number | null;
  changed?: Record<string, [number, number]>;
  base?: PresetBase;
  basis?: PresetBasis;
  explained?: PresetEvidence[];
  forward?: PresetForward;
}

export interface PresetForward {
  trades: number;
  min_trades: number;
  profit_factor: number;
  win_rate_pct: number;
  expectancy_r: number;
  min_profit_factor: number;
  costs: string;
  clears: boolean;
  text: string;
}

export interface BrainCurves {
  equity: [string, number][];
  drawdown: [string, number][];
  risk: [string, number][];
  equity_now: number | null;
  drawdown_now_pct: number;
  peak: number | null;
  points: number;
}

export interface ForwardTrade {
  ts: string;
  symbol: string;
  side: string;
  r: number;
  pnl: number;
  outcome: "win" | "loss" | "flat" | string;
  exit_reason: string;
}

export interface EquityPoint {
  ts: string;
  value: number;
}

export interface ForwardEquity {
  points: EquityPoint[];
  trades: number;
  change: number;
  best: number;
  worst: number;
}

export interface SparkGeometry {
  /** SVG path of the equity line in a `width` x `height` box. */
  d: string;
  /** Closed area between the line and the zero line (or the bottom edge). */
  area: string;
  min: number;
  max: number;
  lastX: number;
  lastY: number;
  /** Y of the zero line inside the box. */
  zeroY: number;
}

/**
 * Map the equity points onto a small SVG box. Pure: junk values are dropped,
 * fewer than two points returns null, a flat series sits on the middle line
 * and the zero line is kept inside the box when the series crosses it.
 */
export function sparkGeometry(points: EquityPoint[] | null | undefined, width = 600, height = 120, pad = 10): SparkGeometry | null {
  const rows = (points ?? []).filter((row) => row && Number.isFinite(row.value));
  if (rows.length < 2) return null;
  const w = Math.max(20, width);
  const h = Math.max(20, height);
  const p = Math.max(0, Math.min(pad, h / 2 - 1));
  const values = rows.map((row) => row.value);
  let min = Math.min(0, ...values);
  let max = Math.max(0, ...values);
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const inner = h - p * 2;
  const xOf = (index: number) => (rows.length === 1 ? w / 2 : (index / (rows.length - 1)) * w);
  const yOf = (value: number) => p + ((max - value) / (max - min)) * inner;
  const xy = rows.map((row, index) => [xOf(index), yOf(row.value)] as const);
  const d = xy.map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  const zeroY = yOf(0);
  const area = `${d} L${w.toFixed(1)} ${zeroY.toFixed(1)} L0 ${zeroY.toFixed(1)} Z`;
  return {
    d,
    area,
    min,
    max,
    lastX: xy[xy.length - 1][0],
    lastY: xy[xy.length - 1][1],
    zeroY,
  };
}

export interface UnderwaterGeometry {
  /** SVG path of the drawdown line in a `width` x `height` box (zero at the top). */
  d: string;
  /** Closed area between the zero line and the drawdown line. */
  area: string;
  /** Deepest fall from the best day, as a positive amount. */
  maxDrop: number;
  /** Fall from the best day at the last point, as a positive amount. */
  lastDrop: number;
  lastX: number;
  lastY: number;
  zeroY: number;
}

/**
 * How far the curve sat under its best day at each point. Zero when the curve
 * makes a new high; the deeper the fall, the lower the line. Null with fewer
 * than two points or when the curve never went under its best day.
 */
export function underwaterGeometry(
  points: EquityPoint[] | null | undefined,
  width = 640,
  height = 56,
  pad = 6,
): UnderwaterGeometry | null {
  const rows = (points ?? []).filter((row) => row && Number.isFinite(row.value));
  if (rows.length < 2) return null;
  const w = Math.max(20, width);
  const h = Math.max(20, height);
  const p = Math.max(0, Math.min(pad, h / 2 - 1));
  let peak = 0;
  const drops: number[] = [];
  for (const row of rows) {
    if (row.value > peak) peak = row.value;
    drops.push(row.value - peak);
  }
  const maxDrop = Math.max(0, ...drops.map((drop) => -drop));
  if (maxDrop <= 0) return null;
  const inner = h - p * 2;
  const xOf = (index: number) => (index / (rows.length - 1)) * w;
  const yOf = (drop: number) => p + (Math.max(0, -drop) / maxDrop) * inner;
  const xy = drops.map((drop, index) => [xOf(index), yOf(drop)] as const);
  const d = xy
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");
  const zeroY = p;
  const area = `${d} L${w.toFixed(1)} ${zeroY.toFixed(1)} L0 ${zeroY.toFixed(1)} Z`;
  return {
    d,
    area,
    maxDrop,
    lastDrop: Math.max(0, -drops[drops.length - 1]),
    lastX: xy[xy.length - 1][0],
    lastY: xy[xy.length - 1][1],
    zeroY,
  };
}

function money2(value: number): string {
  return Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

/** Plain line for the drawdown strip under the account curve. */
export function underwaterLine(geo: UnderwaterGeometry | null): string {
  if (!geo) return "The curve never went under its best day.";
  const head = `Deepest fall from the best day: ${money2(geo.maxDrop)}.`;
  if (geo.lastDrop < 0.005) return `${head} Right now it is at its best day.`;
  return `${head} Right now ${money2(geo.lastDrop)} under the best day.`;
}

/** Short signed money label: `+128.4`, `-24.5`, `0.0`. */
export function signedValue(value: number): string {
  if (!Number.isFinite(value)) return "0.0";
  const rounded = Math.round(value * 100) / 100;
  return `${rounded > 0 ? "+" : ""}${rounded.toFixed(1)}`;
}

export function equityChangeText(equity: ForwardEquity | null | undefined): string {
  if (!equity || !Array.isArray(equity.points) || equity.points.length < 2) return "";
  const change = Number.isFinite(equity.change) ? equity.change : equity.points[equity.points.length - 1].value;
  const n = equity.points.length;
  return `${n} closed paper trades · net ${signedValue(change)}`;
}


export interface FeedStatus {
  ts: string | null;
  age_s: number | null;
  state: "ok" | "delayed" | "stale" | "unknown" | string;
  text?: string;
}

/**
 * One line that says how fresh the market feed is: `feed ok · last candle 42s
 * ago`, `feed delayed · last candle 4 min ago`, `feed stale · last candle 21
 * min ago`. The server builds the sentence; the page only falls back when an
 * older payload has no text, and never invents an age.
 */
export function feedText(feed: FeedStatus | null | undefined): string {
  if (!feed || typeof feed !== "object") return "";
  const text = typeof feed.text === "string" ? feed.text.trim() : "";
  if (text) return text;
  const state = String(feed.state ?? "unknown");
  if (state === "stale") return "feed stale";
  if (state === "delayed") return "feed delayed";
  if (state === "ok") return "feed ok";
  return "feed unknown · waiting for the first candle";
}

/** Local clock time of the last candle the engine received, or empty. */
export function feedClock(feed: FeedStatus | null | undefined): string {
  if (!feed || typeof feed !== "object") return "";
  const ts = (feed as { ts?: unknown }).ts;
  if (typeof ts !== "string" || !ts.trim()) return "";
  const stamp = new Date(ts);
  if (Number.isNaN(stamp.getTime())) return "";
  return stamp.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

/** CSS tone for the feed chip: good, watch, bad or off. */
export function feedTone(feed: FeedStatus | null | undefined): "good" | "watch" | "bad" | "off" {
  const state = String(feed?.state ?? "unknown");
  if (state === "ok") return "good";
  if (state === "delayed") return "watch";
  if (state === "stale") return "bad";
  return "off";
}

export interface BrainPayload {
  decision: BrainDecision;
  panic: BrainPanic;
  manual_panic: boolean;
  today: BrainToday;
  feed?: FeedStatus;
  forward_trades?: ForwardTrade[];
  forward_equity?: ForwardEquity;
  preset: BrainPreset;
  risk_now: { risk_per_trade_pct: number; max_trades_per_day: number; max_daily_loss_pct: number };
  stats: { trades: number; win_rate: number; expectancy_r: number; profit_factor: number; max_loss_streak: number; max_drawdown: number };
  curves?: BrainCurves;
  auto_mode?: "auto" | "manual";
  auto_live?: boolean;
  auto_changes?: import("./api").AutoChange[];
  decisions?: { ts: string | null; kind: string | null; level: string | null; message: string | null }[];
}

/**
 * The plain reason the bot is not trading right now, or null when it is.
 *
 * `decide()` already builds the sentence and the chips: a non-trade action
 * (off, wait, brake) always explains itself. A trade action is silent unless
 * the strategy's confirmation filter is still waiting (the sentence says
 * "waiting for confirmation" and one chip reads `confirm: ADX 18 below 25`).
 */
export function blockedReason(decision: BrainDecision | null | undefined): { sentence: string; reasons: string[]; action: BrainAction } | null {
  if (!decision) return null;
  const waiting = (decision.reasons ?? []).some((reason) => typeof reason === "string" && reason.startsWith("confirm:") && !/^confirm:\s*passed/i.test(reason));
  const blocked = decision.action !== "trade" || decision.panic || waiting;
  if (!blocked) return null;
  const sentence = typeof decision.sentence === "string" && decision.sentence.trim() ? decision.sentence.trim() : "The bot is not trading right now.";
  const reasons = (decision.reasons ?? []).filter((reason): reason is string => typeof reason === "string" && reason.trim().length > 0);
  return { sentence, reasons, action: decision.action };
}

/** R multiple in one short word: `+1.9R`, `-1.0R`, `0.0R`. */
export function rText(value: number): string {
  if (!Number.isFinite(value)) return "0.0R";
  const rounded = Math.round(value * 100) / 100;
  return `${rounded > 0 ? "+" : ""}${rounded.toFixed(1)}R`;
}

/** The values of one chart series: `[ts, value]` rows to plain numbers. */
export function curveValues(curves: BrainCurves | null | undefined, key: "equity" | "drawdown" | "risk"): number[] {
  const rows = curves?.[key];
  if (!Array.isArray(rows)) return [];
  return rows.map((row) => row[1]).filter((value) => Number.isFinite(value));
}

/** Short chip label for the action, in one or two words. */
export function actionWord(action: BrainAction): string {
  switch (action) {
    case "trade":
      return "trading";
    case "brake":
      return "brake";
    case "wait":
      return "waiting";
    default:
      return "off";
  }
}

/**
 * What the Auto preset moved away from the profile's base preset (its own
 * risk and trades a day), in plain words. Empty when the preset is at base or
 * the book has no closed trades yet (Auto keeps the configured base until
 * there is a sample).
 */
export function presetFromBase(preset: BrainPreset | null | undefined): string[] {
  if (!preset?.base) return [];
  const basis = preset.basis;
  if (basis && basis.trades <= 0) return [];
  const out: string[] = [];
  const base = preset.base;
  if (base.risk_per_trade_pct !== preset.risk_per_trade_pct) {
    out.push(`risk ${base.risk_per_trade_pct}% → ${preset.risk_per_trade_pct}%`);
  }
  if (base.max_trades_per_day !== preset.max_trades_per_day) {
    out.push(`${base.max_trades_per_day} → ${preset.max_trades_per_day} trades/day`);
  }
  if (base.max_daily_loss_pct !== preset.max_daily_loss_pct) {
    out.push(`daily cap ${base.max_daily_loss_pct}% → ${preset.max_daily_loss_pct}%`);
  }
  if (preset.no_trade_after_consecutive_losses > 0) {
    out.push(`brake after ${preset.no_trade_after_consecutive_losses} losses`);
  }
  if (preset.cooldown_minutes > 0) {
    out.push(`${preset.cooldown_minutes} min cooldown`);
  }
  return out;
}

/** The live preset differs from the running risk: the brain panel says so. */
export function presetMoves(preset: BrainPreset | null | undefined, now: BrainPayload["risk_now"] | null | undefined): string | null {
  if (!preset || !now) return null;
  if (preset.risk_per_trade_pct === now.risk_per_trade_pct && preset.max_trades_per_day === now.max_trades_per_day) return null;
  return `${now.risk_per_trade_pct}% → ${preset.risk_per_trade_pct}% · ${preset.max_trades_per_day} trades/day`;
}

export interface PresetProgress {
  sampleTrades: number;
  sampleNeed: number;
  samplePct: number;
  sampleToGo: number;
  forwardTrades: number;
  forwardNeed: number;
  forwardPct: number;
  forwardToGo: number;
  forwardClears: boolean;
  headline: string;
}

/**
 * How far the live book is from the two gates the Auto preset uses:
 *
 * - sample gate: under 10 closed trades the bot keeps the base preset; the
 *   preset is recomputed on every closed trade, so there is no timer to wait
 *   for, only trades to close;
 * - forward bar: 40 closed trades with PF above 1.335 on real and double costs.
 *
 * Pure: numbers come from the Brain payload only, nothing is projected.
 */
export function presetProgress(preset: BrainPreset | null | undefined): PresetProgress | null {
  const basis = preset?.basis;
  const forward = preset?.forward;
  if (!basis && !forward) return null;
  const sampleNeed = Math.max(1, Math.round(basis?.min_sample ?? 10));
  const sampleTrades = Math.max(0, Math.round(basis?.trades ?? forward?.trades ?? 0));
  const forwardNeed = Math.max(1, Math.round(forward?.min_trades ?? 40));
  const forwardTrades = Math.max(0, Math.round(forward?.trades ?? sampleTrades));
  const pct = (have: number, need: number) => Math.max(0, Math.min(100, Math.round((have / need) * 100)));
  const sampleToGo = Math.max(0, sampleNeed - sampleTrades);
  const forwardToGo = Math.max(0, forwardNeed - forwardTrades);
  const forwardClears = Boolean(forward?.clears);
  let headline: string;
  if (sampleToGo > 0) {
    headline = `next evaluation after ${sampleToGo} more closed ${sampleToGo === 1 ? "trade" : "trades"} (${sampleTrades}/${sampleNeed}); base preset stays until then`;
  } else if (forwardToGo > 0) {
    headline = `sample ready · forward bar needs ${forwardToGo} more closed ${forwardToGo === 1 ? "trade" : "trades"} (${forwardTrades}/${forwardNeed})`;
  } else if (forwardClears) {
    headline = `forward bar cleared (${forwardTrades}/${forwardNeed} closed, PF above ${forward?.min_profit_factor ?? "1.335"})`;
  } else {
    headline = `forward bar reached ${forwardTrades}/${forwardNeed} but PF is not above ${forward?.min_profit_factor ?? "1.335"}; base preset stays`;
  }
  return {
    sampleTrades,
    sampleNeed,
    samplePct: pct(sampleTrades, sampleNeed),
    sampleToGo,
    forwardTrades,
    forwardNeed,
    forwardPct: pct(forwardTrades, forwardNeed),
    forwardToGo,
    forwardClears,
    headline,
  };
}
