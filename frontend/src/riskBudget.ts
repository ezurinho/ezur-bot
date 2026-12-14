/** Read the daily risk budget from the snapshot. No request, no write. */

export type BudgetState = "ok" | "blocked" | "unknown";

export interface BudgetMeter {
  /** The limit in money or trades. Null means the server did not send one. */
  limit: number | null;
  used: number;
  left: number | null;
  /** 0 to 100. A missing limit is 0, not a full bar. */
  usedPct: number;
}

export interface LossStep {
  /** One full-risk loss more than the step before. */
  step: number;
  /** Room left after that loss. Zero means blocked. */
  left: number;
  blocked: boolean;
}

export interface LossRunway {
  /** Full-risk losses that fit in the room left today. */
  count: number;
  /** Money at risk on one trade, from equity and risk_per_trade_pct. */
  riskMoney: number;
  pct: number;
}

export interface RiskBudget {
  loss: BudgetMeter;
  trades: BudgetMeter;
  state: BudgetState;
  headline: string;
  detail: string;
  doctor: string;
  runway: LossRunway | null;
  runwayLabel: string;
  /** Room after one, two and three full-risk losses. Empty when unknown. */
  ladder: LossStep[];
  ladderLabel: string;
  nextLossLabel: string;
}

export interface RiskBudgetInput {
  dailyPnl: number;
  dailyTrades: number;
  equity: number;
  limits?: Record<string, number> | null;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function clampPct(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(100, value));
}

/** Whole units, matching the rest of the simple page. */
export function budgetMoney(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

function meter(limit: number | null, used: number): BudgetMeter {
  const safeLimit = limit === null ? null : Math.max(0, limit);
  const safeUsed = Math.max(0, used);
  if (safeLimit === null) {
    return { limit: null, used: safeUsed, left: null, usedPct: 0 };
  }
  return {
    limit: safeLimit,
    used: safeUsed,
    left: Math.max(0, safeLimit - safeUsed),
    usedPct: safeLimit > 0 ? clampPct((safeUsed / safeLimit) * 100) : 100,
  };
}

function leftLabel(value: number): string {
  return `${budgetMoney(value)} left`;
}

export function riskBudget(input: RiskBudgetInput): RiskBudget {
  const limits = input.limits ?? {};
  const pnl = Number.isFinite(input.dailyPnl) ? input.dailyPnl : 0;
  const closed = Math.max(0, Math.round(Number.isFinite(input.dailyTrades) ? input.dailyTrades : 0));
  const equity = Number.isFinite(input.equity) ? input.equity : 0;

  const initial = numberOrNull(limits.initial_capital);
  const base = initial !== null && initial > 0 ? initial : equity;
  const moneyLimit = numberOrNull(limits.daily_loss_limit);
  const pctLimit = numberOrNull(limits.max_daily_loss_pct);
  const lossLimit =
    moneyLimit !== null
      ? moneyLimit
      : pctLimit !== null && base > 0
        ? (base * pctLimit) / 100
        : null;
  const loss = meter(lossLimit, Math.max(0, -pnl));
  const trades = meter(numberOrNull(limits.max_trades_per_day), closed);

  const lossBlocked = loss.limit !== null && loss.left !== null && loss.left <= 0;
  const tradesBlocked = trades.limit !== null && trades.left !== null && trades.left <= 0;
  const state: BudgetState =
    lossBlocked || tradesBlocked ? "blocked" : loss.limit === null && trades.limit === null ? "unknown" : "ok";

  // One full-risk loss costs the same as the engine's risk per trade. The
  // count is a floor: a part of a loss cannot be taken.
  const riskPct = numberOrNull(limits.risk_per_trade_pct);
  const riskMoney = riskPct !== null && riskPct > 0 && equity > 0 ? (equity * riskPct) / 100 : null;
  const runway: LossRunway | null =
    state !== "blocked" && loss.left !== null && riskMoney !== null
      ? { count: Math.floor(loss.left / riskMoney), riskMoney, pct: riskPct as number }
      : null;
  const runwayLabel =
    runway === null
      ? ""
      : runway.count === 0
        ? "Less than one full-risk loss fits today."
        : `${runway.count} full-risk ${runway.count === 1 ? "loss fits" : "losses fit"} today.`;

  const room = loss.left ?? 0;
  const ladder: LossStep[] = runway
    ? [1, 2, 3].map((step) => {
        const left = Math.max(0, room - step * (riskMoney as number));
        return { step, left, blocked: left <= 0 };
      })
    : [];
  const ladderLabel = ladder.length
    ? ladder
        .map((step) =>
          step.blocked ? `loss ${step.step}: blocked` : `loss ${step.step}: ${budgetMoney(step.left)} left`,
        )
        .join(". ") + "."
    : "";
  const nextLossLabel =
    ladder.length === 0
      ? ""
      : ladder[0].blocked
        ? "One full-risk loss would reach the limit."
        : `${budgetMoney(ladder[0].left)} left after one full-risk loss.`;

  let headline: string;
  if (state === "unknown") {
    headline = "No risk budget is set.";
  } else if (lossBlocked) {
    headline = "Daily loss limit reached.";
  } else if (tradesBlocked) {
    headline = "Daily trade limit reached.";
  } else if (loss.left !== null && trades.left !== null) {
    headline = `${leftLabel(loss.left)} to lose today. ${trades.left} ${
      trades.left === 1 ? "trade" : "trades"
    } left.`;
  } else if (loss.left !== null) {
    headline = `${leftLabel(loss.left)} to lose today.`;
  } else {
    headline = `${trades.left ?? 0} ${trades.left === 1 ? "trade" : "trades"} left today.`;
  }

  const lossPart =
    loss.limit === null
      ? "No daily loss limit set."
      : `${budgetMoney(loss.used)} of ${budgetMoney(loss.limit)} loss budget used.`;
  const tradePart =
    trades.limit === null
      ? "No daily trade cap set."
      : `${trades.used} of ${trades.limit} trades used.`;
  const detail = `${lossPart} ${tradePart}${state === "blocked" ? " New entries are blocked." : ""}`;

  let doctor: string;
  if (state === "unknown") {
    doctor = "No daily loss limit or trade cap set.";
  } else if (state === "blocked") {
    doctor = "Daily limit reached. New entries are blocked.";
  } else {
    const lossText =
      loss.limit !== null ? `${budgetMoney(loss.left ?? 0)} of ${budgetMoney(loss.limit)} loss budget left` : "No loss limit";
    const tradeText =
      trades.limit !== null ? `${trades.left} of ${trades.limit} trades left` : "No trade cap";
    const runwayText = runway === null ? "" : ` ${runwayLabel}`;
    const nextText = nextLossLabel ? ` ${nextLossLabel}` : "";
    doctor = `${lossText}; ${tradeText}.${runwayText}${nextText}`;
  }

  return { loss, trades, state, headline, detail, doctor, runway, runwayLabel, ladder, ladderLabel, nextLossLabel };
}
