/**
 * Engine codes spelled out.
 *
 * The same map for both modes: the basic mode uses it as a phrase and the advanced mode
 * as an explanation next to the code. If each mode had its own copy, one of
 * Both of them would end up lying.
 */

const WORDS: Record<string, string> = {
  position_open: "You already have an open trade. You must close it first.",
  max_concurrent: "The bot already has as many open trades as it allows. It waits for one to close.",
  open_risk_limit: "The money at risk in open trades is already at the limit. It waits for one to close.",
  correlation: "Another open trade moves with this coin. The bot waits so it does not put all the money in the same move.",
  max_trades_reached:
    "You have already carried out the maximum number of transactions for today. The next trading day starts over.",
  daily_loss_limit:
    "You have already lost the maximum allowed today. Stop opening trades until the next session.",
  max_drawdown_reached: "The account has fallen too far from its highest point. It is being protected.",
  consecutive_losses:
    "It failed several times in a row, and today it won't open anymore. The streak resets when the next session starts, not after waiting a while.",
  cooldown_active: "You have just closed a trade. Please wait a moment before opening another one.",
  emergency_active: "The emergency stop is activated. Deactivate it to continue.",
  order_pending: "There is an order in progress; wait for it to be executed.",
  outside_window: "It is outside the hours during which operation is permitted.",
  excluded_window: "It is within the time slot that the profile excludes (e.g., market opening).",
  no_price: "It still does not have a market reference price.",
  stale_data: "The market has gone too long without delivering new candlesticks. It doesn't open trades with outdated data.",
  stale_order: "The pending order took too long and was canceled: It does not execute an old signal.",
  stale_signal: "The signal expired before reaching the risk level: Do not open a trade with an old entry.",
  below_min_notional: "The order does not meet the minimum value of the instrument and was rejected.",
  gap_through_stop: "The opening has already passed the stop: The order is rejected instead of opening an invalid trade.",
  gap_through_target: "The opening has already achieved its goal: it does not open an operation that would be born closed.",
  no_signal: "The price does not meet your entry rule right now.",
  risk_per_trade: "The trade would be too large for the allowable risk.",
  stop_too_wide: "The required stop is wider than the maximum allowed.",
  stop_too_tight:
    "The required stop is tighter than the minimum allowed: Market noise would sweep it away before the idea could be fulfilled.",
  invalid_stop: "The stop for the signal falls right on the entry: it wouldn't protect anything.",
  daily_profit_limit:
    "You have already earned the maximum amount set today. Stop opening trades so as not to have to return it.",
  size_below_minimum:
    "With the current risk and account, the trade would be less than one lot. It's not worth opening it.",
  invalid_stop_side:
    "The signal calls for the stop on the wrong side: it wouldn't protect anything. It's a flaw in the strategy, not in the market.",
  invalid_target_side:
    "The signal calls for the target behind the entry: it would close on its own on the first candlestick. It's a flaw in the strategy.",
  reward_too_small:
    "The target is closer than the minimum reward-to-risk allows: the trade would not pay for the risk it takes.",
  edge_below_cost:
    "The expected value of the framework does not exceed the cost per trade: each entry would pay more than the benefit it provides. The engine does not open until the evidence proves it.",
  equity_mismatch:
    "The saved paper account does not match the trade book. Press Rebuild account to fix it from the trade book.",
  not_selected:
    "This coin is not in this year's list. The bot watches it but does not open new trades.",
};

/** What would be needed to unlock it. Empty = unlocks automatically. */
const UNLOCK: Record<string, string> = {
  position_open: "It is unlocked when the open trade is closed.",
  max_concurrent: "It unlocks when an open trade closes.",
  open_risk_limit: "It unlocks when an open trade closes.",
  correlation: "It unlocks when the other trade closes or the coins stop moving together.",
  max_trades_reached: "unlocks in the next session",
  daily_loss_limit: "unlocks in the next session",
  daily_profit_limit: "unlocks in the next session",
  max_drawdown_reached: "requires reviewing the risk or restarting the test session",
  consecutive_losses: "unlocks at the start of the next session",
  cooldown_active: "It unlocks by itself in just a few minutes.",
  emergency_active: "You need someone to deactivate the emergency stop.",
  order_pending: "it is unlocked when the order is executed or canceled",
  outside_window: "It will be unlocked when the market opens.",
  excluded_window: "unlocks at the end of the excluded time slot",
  no_price: "unlocks when the first price arrives",
  stale_data: "It will be unlocked when fresh candles arrive again.",
  stale_order: "it unlocks with a new signal",
  stale_signal: "it unlocks with a new signal",
  below_min_notional: "unlocked with a larger order",
  gap_through_stop: "it unlocks with a new signal",
  gap_through_target: "it unlocks with a new signal",
  stop_too_tight: "It is unlocked when volatility gives a wider stop or the profile low is lowered.",
  edge_below_cost:
    "requires new evidence with expected value measured above the cost per transaction",
  equity_mismatch: "press Rebuild account to rebuild it from the trade book",
  not_selected: "unlocks at the next yearly rebalance",
};

export interface ReasonContext {
  /** minutes of pause after the streak; 0 = block until the next session */
  lossStreakCooldownMin?: number;
}

export function plainReason(code: string | null | undefined, context: ReasonContext = {}): string {
  if (!code) return "Unblocked: can operate.";
  const cooldown = context.lossStreakCooldownMin ?? 0;
  if (code === "consecutive_losses" && cooldown > 0) {
    return `It failed several times in a row and is now paused: check the market again ${cooldown} minutes after the last trade. Each new loss restarts the pause.`;
  }
  return WORDS[code] ?? `Technical reason: ${code}`;
}

/**
 * The risk reason that has most often stopped the bot, with its count.
 *
 * The engine status only shows the last rejection; the run totals
 * they say which one really weighs more. Without this, a `no_price` from ten minutes ago
 * would hide a `stop_too_wide` that repeats itself a hundred times a day.
 */
export function dominantRejection(
  counts: Record<string, number> | undefined,
): { code: string; count: number } | null {
  if (!counts) return null;
  let top: { code: string; count: number } | null = null;
  for (const [code, count] of Object.entries(counts)) {
    if (!Number.isFinite(count) || count <= 0) continue;
    if (!top || count > top.count) top = { code, count };
  }
  return top;
}

export function unblockHint(
  code: string | null | undefined,
  context: ReasonContext = {},
): string | null {
  if (!code) return null;
  const cooldown = context.lossStreakCooldownMin ?? 0;
  if (code === "consecutive_losses" && cooldown > 0) {
    return `unlocks ${cooldown} min after the last departure`;
  }
  return UNLOCK[code] ?? null;
}