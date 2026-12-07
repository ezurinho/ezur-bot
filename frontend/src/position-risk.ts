/**
 * Actual risk of the open position, for display purposes only.
 *
 * It doesn't decide anything or touch the engine: it converts `open_risk` (money up to the
 * stop) as a percentage of equity and compares it with the configured risk. A
 * A large difference usually means that the position was opened with another profile.
 * or that the unit limit cut it off; seeing it is the only way not to read the
 * P&L as if it were that of the current profile.
 */

export type RiskComparison = "below" | "aligned" | "above";

export interface PositionRiskView {
  pct: number | null;
  configuredPct: number | null;
  comparison: RiskComparison | null;
  tone: "neutral" | "warn" | "bad" | "good";
}

// Below half of the configured risk is not a difference of
// Rounding: The position holds much less than the profile says to risk.
const BELOW_RATIO = 0.5;
// Above 110% is a deviation; the margin covers the rounding of
// lots and commissions without marking every normal transaction as an alert.
const ABOVE_RATIO = 1.1;

export function positionRiskView(
  openRisk: number | null | undefined,
  equity: number | null | undefined,
  configuredPct: number | null | undefined,
): PositionRiskView {
  if (openRisk === null || openRisk === undefined || equity === null || equity === undefined) {
    return { pct: null, configuredPct: null, comparison: null, tone: "neutral" };
  }
  const risk = Number(openRisk);
  const capital = Number(equity);
  if (!Number.isFinite(risk) || risk < 0 || !Number.isFinite(capital) || capital <= 0) {
    return { pct: null, configuredPct: null, comparison: null, tone: "neutral" };
  }

  const pct = (risk / capital) * 100;
  const configured = Number(configuredPct);
  if (!Number.isFinite(configured) || configured <= 0) {
    return { pct, configuredPct: null, comparison: null, tone: "neutral" };
  }

  const ratio = pct / configured;
  const comparison: RiskComparison =
    ratio < BELOW_RATIO ? "below" : ratio > ABOVE_RATIO ? "above" : "aligned";
  const tone = comparison === "below" ? "warn" : comparison === "above" ? "bad" : "good";
  return { pct, configuredPct: configured, comparison, tone };
}