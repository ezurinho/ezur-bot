/**
 * Read-only view of the risk in the open paper position.
 *
 * It answers one question before the next entry: how much money is at risk
 * now, and how does it compare with the profile and with today's loss budget?
 * It decides nothing and it does not touch the engine.
 */

export type RiskGuardState = "flat" | "below" | "aligned" | "above" | "set" | "unknown";

export interface RiskGuardView {
  state: RiskGuardState;
  amount: number | null;
  pctEquity: number | null;
  pctBudget: number | null;
  configuredPct: number | null;
  nextTradeBudget: number | null;
  headline: string;
  detail: string;
  doctor: string;
  ok: boolean;
}

const BELOW_RATIO = 0.5;
const ABOVE_RATIO = 1.1;

function money(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

function pct(value: number): string {
  const rounded = Math.round(value * 10) / 10;
  return `${Number.isInteger(rounded) ? rounded : rounded.toFixed(1)}%`;
}

function finite(value: number | null | undefined): number | null {
  if (value === null || value === undefined) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

/** The daily loss limit the engine uses, from the saved limits. */
export function dailyLossLimitOf(
  limits: Record<string, number> | null | undefined,
  equity: number | null | undefined,
  dailyPnl: number | null | undefined,
  initialCapital: number | null | undefined,
): number | null {
  const explicit = finite(limits?.daily_loss_limit);
  if (explicit !== null && explicit > 0) return explicit;
  const equityValue = finite(equity);
  const pnlValue = finite(dailyPnl) ?? 0;
  const capital = (equityValue !== null ? equityValue - pnlValue : 0) || equityValue || 0;
  const base = finite(initialCapital) ?? capital;
  const limitPct = finite(limits?.max_daily_loss_pct);
  if (limitPct === null || limitPct <= 0 || !base || base <= 0) return null;
  return (base * limitPct) / 100;
}

export function riskGuardView(input: {
  openRisk: number | null | undefined;
  equity: number | null | undefined;
  configuredPct: number | null | undefined;
  dailyLossLimit: number | null | undefined;
}): RiskGuardView {
  const amount = finite(input.openRisk);
  const equity = finite(input.equity);
  const configuredPct = finite(input.configuredPct);
  const budget = finite(input.dailyLossLimit);
  const nextTradeBudget =
    equity !== null && equity > 0 && configuredPct !== null && configuredPct > 0
      ? (equity * configuredPct) / 100
      : null;

  if (amount === null || amount < 0) {
    return {
      state: "unknown",
      amount: null,
      pctEquity: null,
      pctBudget: null,
      configuredPct,
      nextTradeBudget,
      headline: "Open risk is not known",
      detail: "The engine did not send the open risk. Do not read a zero here.",
      doctor: "Open risk: not reported by the engine.",
      ok: false,
    };
  }

  if (amount === 0) {
    const detail = nextTradeBudget !== null
      ? `No money at risk. The next trade can risk up to ${money(nextTradeBudget)} (${pct(configuredPct ?? 0)} of equity).`
      : "No money at risk. The profile does not set a risk per trade.";
    return {
      state: "flat",
      amount,
      pctEquity: 0,
      pctBudget: 0,
      configuredPct,
      nextTradeBudget,
      headline: "No money at risk",
      detail,
      doctor: detail,
      ok: true,
    };
  }

  const pctEquity = equity !== null && equity > 0 ? (amount / equity) * 100 : null;
  const pctBudget = budget !== null && budget > 0 ? (amount / budget) * 100 : null;
  let state: RiskGuardState = "set";
  let headline = "Open risk is set";
  if (pctEquity !== null && configuredPct !== null && configuredPct > 0) {
    const ratio = pctEquity / configuredPct;
    state = ratio < BELOW_RATIO ? "below" : ratio > ABOVE_RATIO ? "above" : "aligned";
    headline =
      state === "below"
        ? "Below the profile risk"
        : state === "above"
          ? "Above the profile risk"
          : "Aligned with the profile";
  }

  const facts = [`${money(amount)} at risk`];
  if (pctEquity !== null) facts.push(`${pct(pctEquity)} of equity`);
  if (pctBudget !== null) facts.push(`${pct(pctBudget)} of today's loss budget`);
  const profile =
    configuredPct !== null && configuredPct > 0
      ? `The profile allows ${pct(configuredPct)} per trade.`
      : "The profile does not set a risk per trade.";
  const detail = `${facts.join(" · ")}.`;
  return {
    state,
    amount,
    pctEquity,
    pctBudget,
    configuredPct,
    nextTradeBudget,
    headline,
    detail,
    doctor: `${facts.join(" · ")}. ${headline}. ${profile}`,
    ok: state !== "above",
  };
}
