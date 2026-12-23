import type { GoalInfo } from "./types";

/**
 * The 0.2.80 report numbers. The server sends the same block in the snapshot;
 * this copy keeps the goal card working with an older server or a test
 * snapshot. `tests/test_round280.py` checks both against the report.
 */
export const DEFAULT_GOAL: GoalInfo = {
  target_per_year: 24_000,
  start_capital: 25_000,
  avg_year: 18_196.46,
  capital_for_target: 32_973,
  closed_dd_pct: 11.94,
  marked_dd_pct: 28.4,
  profit_factor: 2.139,
  win_rate: 0.2796,
  trades: 447,
  years: { "2024": 20_178.87, "2025": 2_212.64, "2026": 32_197.87 },
  losing_years: [],
  rule: "year_pf16_n75",
  construction: "slots4_vol044",
  brake: "brake_20_100_125",
};

export interface GoalProgress {
  /** Bar width, 0 to 100. */
  pct: number;
  /** Real percentage of the goal, can be negative or above 100. */
  rawPct: number;
  reached: boolean;
  /** Money still needed this year; 0 once the goal is reached. */
  left: number;
}

export function goalProgress(pnl: number, target: number): GoalProgress {
  const safeTarget = Number.isFinite(target) && target > 0 ? target : 0;
  const safePnl = Number.isFinite(pnl) ? pnl : 0;
  const rawPct = safeTarget > 0 ? (safePnl / safeTarget) * 100 : 0;
  return {
    pct: Math.max(0, Math.min(100, rawPct)),
    rawPct,
    reached: safeTarget > 0 && safePnl >= safeTarget,
    left: safeTarget > 0 ? Math.max(0, safeTarget - safePnl) : 0,
  };
}

export function goalYearsLine(goal: GoalInfo): string {
  const rows = Object.entries(goal.years ?? {}).sort(([a], [b]) => a.localeCompare(b));
  const years = rows
    .map(([year, value]) => `${year} ${value > 0 ? "+" : ""}${Math.round(value).toLocaleString("en-US")}`)
    .join(" · ");
  const losing = goal.losing_years ?? [];
  const tail =
    losing.length === 0
      ? "No losing year in the test."
      : `Losing years in the test: ${losing.join(", ")}.`;
  return `Test years: ${years}. ${tail} Not a promise.`;
}
