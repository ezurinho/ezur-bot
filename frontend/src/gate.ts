/** The real-money gate and the unseen-coin holdout in plain words. */

export interface GateHoldout {
  coins: string[];
  window?: { start?: string | null; end?: string | null; folds?: string[] | null } | null;
  pf_oos: number | null;
  trades: number | null;
  win_rate?: number | null;
  net: number | null;
  max_drawdown?: number | null;
  max_drawdown_pct: number | null;
  fees: number | null;
  funding?: number | null;
  baseline_pf_oos: number | null;
  baseline_trades?: number | null;
  baseline_net?: number | null;
  baseline_max_drawdown_pct?: number | null;
  verdict?: string | null;
  reason?: string | null;
}

export interface GateInfo {
  target_trades: number;
  target_pf: number;
  trades_done: number;
  trades_left: number;
  paper_profit_factor: number | null;
  paper_win_rate?: number | null;
  paper_net?: number | null;
  reached: boolean;
  pf_oos: number | null;
  oos_trades: number | null;
  oos_win_rate?: number | null;
  oos_net?: number | null;
  holdout?: GateHoldout | null;
  accepted_ideas?: string[];
  verdict: string;
}

function money(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "n/a";
  const number = Number(value);
  const sign = number < 0 ? "-" : number > 0 ? "+" : "";
  return `${sign}${Math.abs(number).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function fixed(value: number | null | undefined, digits: number): string {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "n/a";
  return Number(value).toFixed(digits);
}

/** The gate chip: passed or still on paper. */
export function gateChip(gate: GateInfo): string {
  return gate.reached ? "paper gate passed" : "no real money";
}

/** One line: closed paper trades, the bar and the out-of-sample profit factor. */
export function gateLine(gate: GateInfo): string {
  if (gate.reached) {
    return `${gate.trades_done} paper trades closed. Paper profit factor ${fixed(
      gate.paper_profit_factor,
      2,
    )} is above ${gate.target_pf}. OOS profit factor ${fixed(gate.pf_oos, 3)}${
      gate.oos_trades ? ` over ${gate.oos_trades} trades` : ""
    }.`;
  }
  const paper =
    gate.paper_profit_factor === null || gate.paper_profit_factor === undefined
      ? "none yet"
      : fixed(gate.paper_profit_factor, 2);
  const oos = fixed(gate.pf_oos, 3);
  const oosTrades = gate.oos_trades ? ` over ${gate.oos_trades} trades` : "";
  return `${gate.trades_done} of ${gate.target_trades} paper trades closed, ${gate.trades_left} left to the gate. Paper profit factor ${paper} (need above ${gate.target_pf}). OOS profit factor ${oos}${oosTrades}.`;
}

/** The holdout headline: confirmed or weak, on how many coins. */
export function holdoutHeadline(holdout: GateHoldout): string {
  const coins = holdout.coins?.length ?? 0;
  const verdict = holdout.verdict === "confirmed" ? "confirmed" : "weak";
  return `Unseen-coin holdout: ${verdict} on ${coins} coins`;
}

/** The holdout numbers: profit factor, trades, net, drawdown, fees and the baseline. */
export function holdoutLine(holdout: GateHoldout): string {
  const pf = fixed(holdout.pf_oos, 3);
  const base = fixed(holdout.baseline_pf_oos, 3);
  const trades = holdout.trades ?? 0;
  const dd = holdout.max_drawdown_pct === null ? "n/a" : `${fixed(holdout.max_drawdown_pct, 1)}%`;
  const verdict = holdout.verdict === "confirmed" ? "above the 1.335 bar" : "below the 1.335 bar";
  return `Profit factor ${pf} over ${trades} trades, net ${money(holdout.net)}, max drawdown ${dd}, fees ${money(
    holdout.fees,
  )}. Baseline ${base}. ${verdict}.`;
}

/** The holdout note: coins, window and the reason. */
export function holdoutNote(holdout: GateHoldout): string {
  const coins = (holdout.coins ?? []).join(", ");
  const window = holdout.window ?? {};
  const span = window.start && window.end ? `${window.start} to ${window.end}` : "the test window";
  const reason = holdout.reason ? ` ${holdout.reason}.` : "";
  return `Coins: ${coins}. Window: ${span}.${reason} Nothing new ships from this: the holdout is a check, not a promise.`;
}
