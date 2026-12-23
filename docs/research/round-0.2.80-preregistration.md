# Round 0.2.80 pre-registration

Written before the run. Paper research only: no account, no key, no order.

## Question

Round 0.2.79 chose the construction `vol_042` (5 slots, vol target 42%, max correlation 0.9) on a replay that did not model the engine's soft drawdown brake. The real engine made 50,139.13 USDT over 2024-2026 with the fixed 2026 list against the replay's 52,894.62 (5.21% gap). Does modeling the brake in the replay close the gap, and does a looser brake with fewer slots and a higher vol target raise the net with the same or lower drawdown?

## Data and costs

Same as round 0.2.79: OKX spot 4h files 2024-01-01..2026-12-01, 28 coins, 5 bps taker per side, one tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP (FIL charges none), 25,000 USDT start, sealed holdout from 2026-12-01 untouched. Single-symbol trades come from the 0.2.76 balanced runs (same rows as round 0.2.79). The coin list is chosen every January from closed trades only (rule `year_pf16_n75`: prior trades >= 75, PF >= 1.6, net > 0, drawdown <= 25% of 25,000).

## New in this round: the engine's soft brake in the replay

`server/portfolio.py` `replay()` gains `drawdown_limit_pct`, `drawdown_floor` and `drawdown_halt_multiple`, the same soft brake as `server/risk.py` `_drawdown_size`: full size until half the limit, linear down to the floor at the limit, and no new trades past `limit x halt_multiple` of drawdown from the peak closed equity. The engine's profile uses `risk.max_drawdown_pct`, `risk.soft_brake_floor` and `risk.soft_brake_halt_multiple`.

## Stage 1: brake settings on the 0.2.79 chosen construction

Construction fixed at the 0.2.79 chosen: 5 slots, 6% open risk, 1% risk, short weight 1.0, vol target 0.42, max correlation 0.9. Brake grid: limit 20, 24, 30, 40 x floor 0.25, 0.5, 0.75, 1.0 x halt multiple 1.25, 1.5 (32 settings), plus no brake as the reference. The brake is chosen as the tightest setting (lowest limit, then lowest floor, then lowest halt) whose net is at least 99.9% of the no-brake net and whose closed and marked drawdowns are not deeper than the 0.2.79 chosen (12.01% and 33.46%). Engine check: the old brake (20, 0.25, 1.5) must reproduce the engine's 2024-2026 run (50,139.13) within 2%.

## Stage 2: construction variants with the chosen brake

One change from the 0.2.79 chosen: slots 3, 4, 6; vol target 0.40, 0.41, 0.43, 0.44, 0.45, 0.46; risk 0.95, 1.05; short weight 0.9, 1.1; max correlation 0.88, 0.92 (15 variants).

## Stage 3: combos

The passing variants combined: slots 4 + vol 0.43, 0.44, 0.45; slots 4 + vol 0.44 + risk 1.02, 1.05; slots 4 + vol 0.44 + short 1.05; slots 4 + vol 0.44 + corr 0.88, 0.92; slots 3 + vol 0.48, 0.50 (10 combos).

## Acceptance

A variant passes when net > 51,567.70 (the 0.2.79 chosen, no brake) AND closed drawdown <= 12.01% of the peak AND marked drawdown <= 33.46% of the peak. The highest net among the passing variants wins. If no variant passes, the 0.2.79 construction stays and only the brake fix ships.

## Engine check

The real engine runs 2024-2026 with the fixed 2026 list (BTC, ETH, FIL, XRP) and the chosen construction and brake; the replay runs the same list and brake. The engine match is accepted when the net difference is within 5% or explained by the live signal path (the engine takes live signals, so when a slot or correlation cap skips a coin it can take a later signal the single-symbol run never saw). Also: 2026 only with the 2026 list, and the walk-forward list one run per period.

## Monte Carlo

2,000 draws of one year from the chosen construction's per-trade return on equity (same method as round 0.2.79), plus the honest rule for reference.

## Honest rule and 2027 list

The honest rule `year_pf16_n75` and the 2027 list (BTC, ETH, FIL) do not change; the round reports them again for the record.

## Limits

Same as round 0.2.79: the coin list uses past closed trades only, but the rules and the construction are chosen on the same 2024-2026 window (in-sample research); 2025 is weak; the marked-to-market drawdown is deeper than the closed one; only BTC, ETH, SOL and XRP have a funding file; paper only; the sealed holdout from 2026-12-01 is untouched.
