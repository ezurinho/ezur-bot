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

/** The live preset differs from the running risk: the brain panel says so. */
export function presetMoves(preset: BrainPreset | null | undefined, now: BrainPayload["risk_now"] | null | undefined): string | null {
  if (!preset || !now) return null;
  if (preset.risk_per_trade_pct === now.risk_per_trade_pct && preset.max_trades_per_day === now.max_trades_per_day) return null;
  return `${now.risk_per_trade_pct}% → ${preset.risk_per_trade_pct}% · ${preset.max_trades_per_day} trades/day`;
}
