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

export interface BrainPayload {
  decision: BrainDecision;
  panic: BrainPanic;
  manual_panic: boolean;
  today: BrainToday;
  preset: BrainPreset;
  risk_now: { risk_per_trade_pct: number; max_trades_per_day: number; max_daily_loss_pct: number };
  stats: { trades: number; win_rate: number; expectancy_r: number; profit_factor: number; max_loss_streak: number; max_drawdown: number };
  curves?: BrainCurves;
  auto_mode?: "auto" | "manual";
  auto_live?: boolean;
  auto_changes?: import("./api").AutoChange[];
  decisions?: { ts: string | null; kind: string | null; level: string | null; message: string | null }[];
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
 * What the Auto preset moved away from the base preset (1% risk, 3 trades a
 * day), in plain words. Empty when the preset is at base or the book has no
 * closed trades yet (Auto keeps the configured base until there is a sample).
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
