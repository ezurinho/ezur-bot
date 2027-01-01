/** The real-money gate, the unseen-coin holdout and the nested walk-forward in plain words. */

export interface GateCoin {
  symbol: string;
  trades: number | null;
  profit_factor: number | null;
  net: number | null;
  funding?: number | null;
}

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
  funding_files?: string[] | null;
  by_coin?: GateCoin[] | null;
  baseline_pf_oos: number | null;
  baseline_trades?: number | null;
  baseline_net?: number | null;
  baseline_max_drawdown_pct?: number | null;
  verdict?: string | null;
  reason?: string | null;
}

export interface GateNestedFold {
  fold?: string | null;
  chosen_id?: string | null;
  pf?: number | null;
  trades?: number | null;
  baseline_pf?: number | null;
  verdict?: string | null;
}

export interface GateNested {
  pf_oos: number | null;
  trades: number | null;
  net: number | null;
  fees?: number | null;
  funding?: number | null;
  max_drawdown_pct?: number | null;
  baseline_pf_oos: number | null;
  baseline_trades?: number | null;
  folds_passed?: number | null;
  folds_total?: number | null;
  verdict?: string | null;
  reason?: string | null;
  folds?: GateNestedFold[] | null;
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
  nested?: GateNested | null;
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

/** The holdout funding line: how much real funding the unseen coins paid or charged. */
export function holdoutFunding(holdout: GateHoldout): string {
  const files = holdout.funding_files?.length ?? 0;
  const label = files === 0 ? "no Binance funding files" : `${files} Binance funding files`;
  return `Funding ${money(holdout.funding)} with ${label}.`;
}

/** The per-coin holdout breakdown: diagnostic only, never used to pick a coin. */
export function holdoutCoins(holdout: GateHoldout): GateCoin[] {
  return holdout.by_coin ?? [];
}

/** One line of the per-coin breakdown. */
export function coinLine(coin: GateCoin): string {
  const pf = fixed(coin.profit_factor, 2);
  const trades = coin.trades ?? 0;
  return `${coin.symbol}: PF ${pf} · ${trades} trades · net ${money(coin.net)} · funding ${money(coin.funding)}`;
}

/** The holdout note: coins, window and the reason. */
export function holdoutNote(holdout: GateHoldout): string {
  const coins = (holdout.coins ?? []).join(", ");
  const window = holdout.window ?? {};
  const span = window.start && window.end ? `${window.start} to ${window.end}` : "the test window";
  const reason = holdout.reason ? ` ${holdout.reason}.` : "";
  return `Coins: ${coins}. Window: ${span}.${reason} Nothing new ships from this: the holdout is a check, not a promise.`;
}

/** The nested headline: accepted or rejected, on how many folds. */
export function nestedHeadline(nested: GateNested): string {
  const verdict = nested.verdict === "accepted" ? "accepted" : "rejected";
  return `Nested walk-forward: ${verdict} on ${nested.folds_total ?? 0} folds`;
}

/** The nested numbers: profit factor, trades, net, baseline and folds passed. */
export function nestedLine(nested: GateNested): string {
  const pf = fixed(nested.pf_oos, 3);
  const base = fixed(nested.baseline_pf_oos, 3);
  const trades = nested.trades ?? 0;
  const passed = nested.folds_passed ?? 0;
  const total = nested.folds_total ?? 0;
  return `Profit factor ${pf} over ${trades} trades, net ${money(nested.net)}, baseline ${base}. ${passed} of ${total} folds passed.`;
}

/** The nested note: the train-only choice of each fold and the reason. */
export function nestedNote(nested: GateNested): string {
  const folds = (nested.folds ?? [])
    .map(
      (fold) =>
        `${fold.fold ?? "?"}: chose ${fold.chosen_id ?? "?"}, PF ${fixed(fold.pf, 2)} vs ${fixed(
          fold.baseline_pf,
          2,
        )}`,
    )
    .join(". ");
  const reason = nested.reason ? ` ${nested.reason}.` : "";
  return `Base params chosen on train only, judged on the next unseen period. ${folds}.${reason} No profile change.`;
}
