/**
 * Position size from money at risk, entry and stop.
 *
 * Pure function: the size comes from the stop distance and the risk budget,
 * never from a fixed lot. A missing or impossible input returns `valid: false`
 * with a short reason; it never guesses a size.
 */
export interface PositionSizeInput {
  equity: number | null | undefined;
  riskPct: number | null | undefined;
  entry: number | null | undefined;
  stop: number | null | undefined;
  target?: number | null | undefined;
}

export interface PositionSizeResult {
  valid: boolean;
  reason: string | null;
  riskMoney: number | null;
  stopDistance: number | null;
  stopPct: number | null;
  units: number | null;
  notional: number | null;
  rewardMoney: number | null;
  rewardRisk: number | null;
}

const EMPTY: Omit<PositionSizeResult, "valid" | "reason"> = {
  riskMoney: null,
  stopDistance: null,
  stopPct: null,
  units: null,
  notional: null,
  rewardMoney: null,
  rewardRisk: null,
};

function finite(value: number | null | undefined): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

/** Size in units for a stop distance, budget = equity * riskPct / 100. */
export function positionSize(input: PositionSizeInput): PositionSizeResult {
  const equity = finite(input.equity);
  const riskPct = finite(input.riskPct);
  const entry = finite(input.entry);
  const stop = finite(input.stop);
  const target = input.target === undefined || input.target === null ? null : finite(input.target);

  if (equity === null || equity <= 0) return { ...EMPTY, valid: false, reason: "equity must be above zero" };
  if (riskPct === null || riskPct <= 0 || riskPct > 100)
    return { ...EMPTY, valid: false, reason: "risk must be between 0 and 100%" };
  if (entry === null || entry <= 0) return { ...EMPTY, valid: false, reason: "entry must be above zero" };
  if (stop === null || stop <= 0) return { ...EMPTY, valid: false, reason: "stop must be above zero" };
  if (entry === stop) return { ...EMPTY, valid: false, reason: "stop equals entry" };

  const riskMoney = (equity * riskPct) / 100;
  const stopDistance = Math.abs(entry - stop);
  const units = riskMoney / stopDistance;
  const stopPct = (stopDistance / entry) * 100;
  const rewardMoney =
    target !== null && target > 0 ? Math.abs(target - entry) * units : null;
  const rewardRisk =
    target !== null && target > 0 && stopDistance > 0
      ? Math.abs(target - entry) / stopDistance
      : null;

  return {
    valid: true,
    reason: null,
    riskMoney,
    stopDistance,
    stopPct,
    units,
    notional: units * entry,
    rewardMoney,
    rewardRisk,
  };
}

/**
 * Units with a sensible number of decimals: small sizes keep four places, a
 * large one stays whole. Never `Infinity`, never `NaN`.
 */
export function unitsText(units: number | null | undefined): string {
  if (typeof units !== "number" || !Number.isFinite(units)) return "—";
  const abs = Math.abs(units);
  const decimals = abs >= 100 ? 2 : abs >= 1 ? 4 : 6;
  return units.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: decimals,
  });
}

export function moneyText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function ratioText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${value.toFixed(2)}R`;
}
