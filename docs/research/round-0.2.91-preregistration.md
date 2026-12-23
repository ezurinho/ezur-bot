# Round 0.2.91 pre-registration

Written before the run. Paper research only: no account, no key, no order.

## Question

The 0.2.80 construction (`slots4_vol044`, brake `brake_20_100_125`, rule `year_pf16_n75`) was chosen on the 2024-2026 window. Does it hold over 7 years (2020-01-01 to 2026-12-01), and can a pre-registered change raise the annual return with controlled risk? The ideas come from the papers read for this round: Zarattini, Pagani and Barbon (2025, "Catching Crypto Trends": Donchian ensemble, volatility sizing, top liquid coins), Khan (2026, "The Turtle Strategy, Put on Trial": 200-day moving average boundary, volatility target, breakeven stop, partial profit), Bui and Nguyen (2026, "AdaptiveTrend": rolling Sharpe coin selection, asymmetric long-short), Karassavidis (2025: multi-horizon trend, ATR trailing stops), and the 2025 momentum and volatility-managed momentum papers.

## Data and costs

Same as round 0.2.80: OKX 4h files 2020-01-01..2026-12-01, 28 coins, 5 bps taker per side, one tick slippage, next-open fills, real OKX contract sizes, real Binance funding for BTC, ETH, SOL and XRP (the other coins charge none), 25,000 USDT start, sealed holdout from 2026-12-01 untouched. Single-symbol trades come from the 0.2.76 balanced runs (7-year rows, 28 coins). The coin list is chosen every January from closed trades only (rule `year_pf16_n75`: prior trades >= 75, PF >= 1.6, net > 0, drawdown <= 25% of 25,000).

## Baseline (7-year window)

Construction `slots4_vol044` (4 slots, 6% open risk, 1% risk, short weight 1.0, vol target 0.44, max correlation 0.9) with brake `brake_20_100_125` and rule `year_pf16_n75`: 589 trades, PF 1.98, net 71,286.49, CAGR 40.1% over the 4 years it trades (21.3% over the 7 calendar years), closed drawdown 17.02%, marked drawdown 26.76%, no losing year. The rule has no coins in 2020-2022 because no coin has 75 prior trades yet. The fixed 2026 list (BTC, ETH, FIL, XRP) over 7 years is reported too: 780 trades, net 209,279.21, CAGR 37.7%, closed drawdown 13.42%, marked drawdown 15.10%, no losing year.

## Stage 1: coin selection rules

One rule at a time with the 0.2.80 construction. Six rules:

- `year_pf16_n75` (the current honest rule)
- `year_pf16_n75_core_btc`: passing coins plus BTC always
- `year_pf16_n75_core_btc_eth`: passing coins plus BTC and ETH always
- `year_pf16_n75_core_funding`: passing coins plus BTC, ETH, SOL and XRP always (the four coins with a real funding file)
- `year_pf16_n50`: prior trades >= 50
- `year_pf16_n75_top5`: the top 5 passing coins by PF

## Stage 2: construction variants

One change from the 0.2.80 construction on the Stage 1 chosen rule (21 variants): max correlation 0, 0.5, 0.7, 0.8, 0.85, 0.95; short weight 0.7, 0.85, 1.1; vol target 0.36, 0.40, 0.48, 0.52; slots 3, 5, 6; risk 0.8, 1.2; open risk 4, 8; brake 20/75/125, 20/50/125, 24/100/125, no brake.

## Stage 3: combos

The passing Stage 2 changes combined with the pre-registered list (15 combos): `corr0_vol048`, `corr0_slots5`, `corr0_short11`, `corr0_vol048_short11`, `corr0_vol048_short085`, `corr0_slots5_short11`, `corr08_vol048`, `corr08_short11`, `corr08_slots5`, `corr08_vol048_short11`, `vol048_slots5`, `vol048_short11`, `vol048_short085`, `vol048_slots6`, `slots5_short11`.

## Stage 4: engine exits and timeframe (diagnostic)

The real engine on the four core coins (BTC, ETH, SOL, XRP) over 7 years, single-symbol runs with the balanced rules and one change each: `balanced`, `filter_days_200` (200-day SMA filter), `channel_20`, `trail_5`, `stop_25`, `breakeven_05`, `partial_2r_50`, `time_stop_120`. The 1d timeframe is not tested because only BTC, ETH, SOL, XRP and BNB have 1d files and the 4h panel is the strategy's home. This stage is a diagnostic: an exit change ships only if it also passes the replay acceptance below on the 28-coin panel.

## Acceptance

A candidate passes when, on the 7-year window:

1. 7-year CAGR (end equity over 25,000, raised to 1/7) is above the baseline 7-year CAGR (21.3%);
2. closed drawdown <= 17.02% and marked drawdown <= 26.76% (the baseline drawdowns);
3. no losing year;
4. at least 300 trades;
5. net without the best trade is above the baseline net (71,286.49);
6. the same candidate re-run with its single best trade removed still has 7-year CAGR above 21.3%, closed drawdown <= 17.02%, marked drawdown <= 26.76% and no losing year;
7. on the 2024-2026 fresh-start window: net above 54,589.38 (the 0.2.80 chosen), closed drawdown <= 17.02%, marked drawdown <= 28.40% and no losing year.

The highest 7-year CAGR among the passing candidates wins. If no candidate passes, the 0.2.80 construction and rule stay and only the 7-year record ships.

## Engine check

The real engine runs the chosen rule and construction: 2026 only with the 2026 list, 2024-2026 with the fixed 2026 list, and the walk-forward list one run per period (2020-2026). The engine match is accepted when the net difference is within 5% or explained by the live signal path (the engine takes live signals, so when a slot or correlation cap skips a coin it can take a later signal the single-symbol run never saw).

## Monte Carlo

2,000 draws of one year from the chosen construction's per-trade return on equity (same method as round 0.2.80).

## Limits

The 7-year window includes 2020-2023, which were used in round 0.2.76 to pick the balanced candidate, so this is still in-sample research, not a live forward record. The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding. The marked-to-market drawdown is an upper bound. The sealed holdout from 2026-12-01 is untouched. Paper only.
