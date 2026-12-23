# Round 0.2.79 pre-registration

Written before the run. Paper research only: no account, no key, no order.

## Question

Can the honest method (walk-forward coin list, closed trades only) make more
money a year than the round 0.2.78 construction (`vol_035+corr_09` on the rule
`year_pf16_n75`: 487 trades, PF 2.09, +40,262.28 USDT, closed drawdown 10.10%
of the peak, marked drawdown 34.83%, average year +13,420.76, CAGR 37.69%,
capital for 24,000 USDT a year 44,707) without a deeper drawdown?

## Data and costs

Same as round 0.2.78, unchanged:

- OKX spot 4h files `data/okx/{coin}_4h.csv`, 28 coins, 2024-01-01 to
  2026-12-01. The sealed holdout 2026-12-01..2027-05-31 is never opened.
- 5 bps taker fee per side, one tick slippage, next-open fills, real OKX
  USDT-SWAP contract sizes.
- Real Binance funding for BTC, ETH, SOL and XRP; the 3 bps filter on BTC and
  ETH; the other coins charge no funding.
- Single-symbol trades: the balanced runs of the round 0.2.76 report
  (`coins`, candidate `balanced`, 28 symbols), the same rows round 0.2.78
  used. No single-symbol backtest is re-run.
- Base rules: `channel_trend` channel 30, stop 3 ATR, trailing 4 ATR, one
  pyramid add at 1R, 1% risk, 6 trades a day, max hold 1000 bars.
- Start: 25,000.00 USDT. Target: 24,000.00 USDT a year.

## Part A: honest rule grid

The coin list is chosen at each rebalance from closed trades only: prior
trades >= `min_trades`, prior profit factor >= `min_pf`, prior net > 0, prior
drawdown <= 25% of 25,000. The list is fixed for the next period.

The round 0.2.78 yearly grid (20 rules `year_pf{pf}_n{n}` for `pf` in
{1.2, 1.3, 1.4, 1.5, 1.6} and `n` in {50, 75, 100, 125}, plus the 8 special
yearly rules `year_positive_n50`, `year_top5_n50`, `year_top8_n50`,
`year_top5_n100`, `year_top8_n100`, `year_pf13_n50_drop`, `year_pf13_n50_2y`,
`year_pf13_n50_btc`) plus 8 new yearly rules:

- `year_pf17_n75`, `year_pf18_n75`: higher profit factor threshold.
- `year_pf16_n75_top4`, `year_pf16_n75_top5`, `year_pf16_n75_top6`: top N
  passing coins by profit factor.
- `year_pf16_n75_btc`: always include BTC.
- `year_pf16_n75_2y`: pass in both of the last two years.
- `year_pf16_n75_recent`: only trades closed in the last 12 months count.

Quarterly rules (reported for reference, not eligible for the honest rule):
the 5 from round 0.2.78 plus `quarter_pf16_n75`.

Fixed lists (reported for reference, not eligible): `fixed_2026` (the 2026
list of the chosen honest rule) and `fixed_2026_full`.

Each rule is replayed with the default construction (5 slots, 6% open risk,
1% risk, short weight 1.0, no volatility target, no correlation cap).

Honest rule selection (same as round 0.2.78):

1. Only yearly rules are eligible.
2. Trades >= 100.
3. Closed max drawdown <= 25% of the peak.
4. Marked-to-market max drawdown <= 45% of the peak.
5. Highest compounded net wins. Tie-break: fewer skipped trades, higher
   `min_trades`, name.

The marked drawdown is measured with the default construction on the rule's
own coin list.

## Part B: construction on the chosen honest rule

Base construction: the round 0.2.78 chosen one, `vol_035+corr_09`
(`max_concurrent` 5, `max_open_risk_pct` 6.0, `risk_pct` 1.0, `short_weight`
1.0, `vol_target` 0.35, `max_correlation` 0.9), re-run on the chosen honest
rule.

Stage 3 variants (each changes one field of the base):

- `vol_target`: 0.36, 0.38, 0.40, 0.42, 0.44
- `risk_pct`: 1.05, 1.10, 1.15, 1.20, 1.25
- `short_weight`: 1.1, 1.2, 1.3, 1.4
- `max_correlation`: 0.85, 0.95

Acceptance rule for a variant (pre-registered):

- net > base net, AND
- closed max drawdown (peak) <= base closed drawdown + 2.0 points, AND
- marked-to-market max drawdown (peak) <= base marked drawdown + 2.0 points.

Among the passing variants the highest net wins. Tie-break: higher Calmar
(CAGR / closed drawdown), then name.

Stage 4 (combos): take the winning variant and combine it with each other
passing variant, one at a time. A combo passes under the same acceptance
rule against the base. Among the passing combos the highest net wins
(tie-break Calmar, name). If no combo passes, the stage 3 winner stands.

## Part C: market regime filter (tested, reported)

BTC 200-day simple moving average regime on the honest rule and on the base
construction:

- `above`: only take trades opened when the BTC close is above its 200-day
  simple moving average.
- `below_short`: when the BTC close is below its 200-day simple moving
  average, only shorts; otherwise all trades.

Reported for reference. It is not part of the construction choice because it
would need a new engine feature.

## Part D: the real engine against the replay

With the final chosen construction:

- 2026 only with the 2026 list of the chosen honest rule: replay against the
  real `PortfolioEngine` (`run_portfolio_backtest`). Match accepted if the net
  and trade differences are within 5%, or explained by the live signal path
  (when the slot cap or the correlation cap skips a coin, that coin can take a
  later signal the single-symbol run never saw).
- 2024-2026 with the fixed 2026 list (in-sample list): comparison only.
- Walk-forward list, one engine run per period, each at 25,000: comparison
  only.

## Part E: Monte Carlo and capital for 24,000 a year

2,000 draws of one year from the per-trade return on equity (pnl_net over
the equity before the trade), for the honest rule with the final chosen
construction and for the 2026 list. Capital for 24,000 USDT a year at the
honest rule's average year.

## Part F: walk-forward list for the next rebalance

The walk-forward rule (`min_trades` 75, `min_pf` 1.6, net > 0, drawdown <=
25% of 25,000, yearly) applied to the single-symbol trades closed before
2027-01-01 gives the 2027 list. The script writes the per-coin stats for
2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01 to `data/okx/walk_forward.json`
for the engine's yearly rebalance.

## Decision rule

Ship the final chosen construction and the 2026 list of the chosen honest
rule in the default profile when the engine match is accepted and the chosen
construction passes the acceptance rule. Otherwise keep the round 0.2.78
construction and list. The report shows every rule and every variant, not
only the winners.

## Honesty notes

- The coin list is walk-forward (closed trades only). The rule grid and the
  construction are chosen on the same 2024-2026 window, so the result is
  still in-sample research, not a live forward record.
- The number of hypotheses is reported: 20 grid rules + 8 special yearly
  rules + 8 new yearly rules + 6 quarterly rules + 2 fixed lists, 16 stage 3
  variants, and the stage 4 combos.
- The sealed holdout from 2026-12-01 stays untouched.
- Nothing here is a promise. Losing years and both drawdowns are shown on
  purpose.
