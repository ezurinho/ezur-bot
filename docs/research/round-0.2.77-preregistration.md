# Round 0.2.77 pre-registration

Written before the run. Paper research only: no account, no key, no order.

## Question

Can the 4h trend profile make more money per year with an honest coin list
(walk-forward, no in-sample pick) and a real multi-symbol portfolio, and does
the real multi-symbol engine match the replay? The ideas come from the papers
read for this round:

- Han, Kang and Ryu (AUT, 2025): time-series momentum is strong, cross-sectional
  momentum is weak once costs and daily price moves are counted; losers often
  rebound.
- Gbadebo (Vilnius University Press, 2026): time-series momentum (volatility
  normalized EMA) beats cross-sectional momentum on a risk-adjusted basis;
  cross-sectional momentum has deeper drawdowns because crypto coins are highly
  correlated.
- Baltas (2015): inverse-volatility weights ignore pairwise correlations; a
  risk-parity weighting that accounts for correlations helps in high-correlation
  regimes.
- LongTail Alpha (2025): risk parity with trend-following improves the
  risk-adjusted return.
- Harvey, Hoyle, Korgaonkar, Rattray, Sargaison and Van Hemert (2018): volatility
  targeting lowers the left tail; the notional is smaller when volatility is high.
- Seykota and Druz (1993): portfolio heat, the sum of the risk of the open
  trades, is the real exposure of a portfolio.
- FIA (2024): automated trading risk controls: maximum position, maximum daily
  loss, kill switch, and a stop that a person can reach.

The round tests, in this order:

1. **Honest coin list**: walk-forward coin selection rules that use only the
   trades closed before each rebalance date (yearly and quarterly). No coin is
   picked with data from the period it is traded in.
2. **Portfolio construction** on the honest rule: slots, risk per trade, open
   risk cap, volatility target, short weight, correlation cap, BTC core.
3. **Real multi-symbol engine**: the new `PortfolioEngine` runs the same rules
   on the same data and its trades are compared with the replay.
4. **Monte Carlo** on the honest portfolio and the 2026 list.
5. **Capital for 24,000 USDT a year** on the honest portfolio.

## Data and costs

- OKX public 4h CSVs in `data/okx/` for 28 symbols, 2020-01-01 to 2026-12-01,
  the same files as round 0.2.76 (each with its manifest and SHA-256).
- The sealed holdout 2026-12-01 to 2027-05-31 is never opened: every run ends
  at 2026-12-01.
- 5 bps taker fee per side, explicit commission 0, one tick of slippage,
  next-open fills, 25,000 USDT start.
- Real OKX contract sizes from `data/okx/contract_specs.json`.
- Funding: `data/funding/{BTC,ETH,SOL,XRP}USDT_funding_binance.csv` for those
  four coins (3 bps filter for BTC and ETH, no filter for SOL and XRP, the
  0.2.76 result); the other coins charge no funding.
- Base rules: the balanced candidate of round 0.2.76: `channel_trend` channel
  30, stop 3 ATR, trailing 4 ATR (no fixed target), one pyramid add at 1R,
  filter 200 bars, ADX 14/25, 1% risk per trade.
- Single-symbol trades: the balanced runs of the 0.2.76 report
  (`docs/research/round-0.2.76-report.json`, section `coins`, candidate
  `balanced`, 28 symbols). The same data, costs and rules; the new round does
  not re-run them, it replays their closed trades and runs the real engine.

## Walk-forward coin selection rules

At each rebalance date (1 January UTC for yearly rules, 1 January / 1 April /
1 July / 1 October UTC for quarterly rules) each coin is scored with its
closed trades that ended before that date only. A coin with fewer prior trades
than the rule's minimum is out. The list chosen at the rebalance is used for
the next period (one year or one quarter). The first rebalance with any coin
is 2024 because the bar asks for prior trades.

- `year_pf13_n100`: prior trades >= 100, PF >= 1.3, net > 0, drawdown <= 25%
  of 25,000 (the 0.2.76 rule).
- `year_pf12_n100`: PF >= 1.2.
- `year_pf15_n100`: PF >= 1.5.
- `year_pf13_n50`: prior trades >= 50.
- `year_pf13_n30`: prior trades >= 30.
- `year_pf13_n20`: prior trades >= 20.
- `year_positive_n50`: prior trades >= 50, net > 0 (no PF filter).
- `year_top5_n50`: top 5 by prior PF, prior trades >= 50.
- `year_top8_n50`: top 8 by prior PF, prior trades >= 50.
- `year_top5_n100`: top 5 by prior PF, prior trades >= 100.
- `year_top8_n100`: top 8 by prior PF, prior trades >= 100.
- `year_pf13_n50_btc`: BTC always in, plus the passing coins.
- `year_pf13_n50_drop`: passing coins minus the coins that lost in the prior
  year.
- `year_pf13_n50_2y`: coins that passed the rule in the prior year and in the
  year before (two years in a row).
- `quarter_pf13_n50`: quarterly rebalance, prior trades >= 50.
- `quarter_pf12_n50`: quarterly, PF >= 1.2.
- `quarter_pf13_n100`: quarterly, prior trades >= 100.
- `quarter_top5_n50`: quarterly top 5 by prior PF.
- `quarter_top8_n50`: quarterly top 8 by prior PF.
- `year_pf13_n50_vol20`: the yearly rule with volatility target 20%.
- `year_pf13_n50_vol30`: the yearly rule with volatility target 30%.
- `year_pf13_n50_slots3`: 3 concurrent slots.
- `year_pf13_n50_slots8`: 8 concurrent slots.
- `year_pf13_n50_r05`: 0.5% risk per trade.
- `year_pf13_n50_r15`: 1.5% risk per trade.
- `year_pf13_n50_short07`: shorts at 70% of the long risk.
- `year_pf13_n50_corr`: skip a new trade when the 90-day daily-return
  correlation with an open trade's coin is above 0.8 in the same direction.
- `year_pf13_n50_btc_core`: BTC plus the top 4 by prior PF (prior trades >= 50).
- `year_pf13_n50_momentum`: passing coins, and each month only the top 5 of
  them by trailing 90-day return (the 0.2.76 selection).
- `fixed_2026`: the 2026 list of the 0.2.76 walk-forward (AVAX, BTC, ETC, ETH,
  FIL, NEAR, SOL, XLM, XRP), chosen with data up to 2025-12-31, traded over
  2026 only. This is the honest forward list for the live engine.
- `fixed_2026_full`: the same 2026 list over the whole window (in-sample for
  the earlier years; shown for comparison only).

## Portfolio replay model

The same replay as round 0.2.76 (`server/portfolio.py`), fixed before the data:

- Shared equity E starts at 25,000 USDT.
- At a trade's open the risk budget is `risk_pct% * E` (default 1%), times the
  side weight (long 1.0, short `short_risk_factor`).
- At the close E grows by `R * budget`; R is the trade's net R multiple from
  its single-symbol backtest.
- Events are ordered by time; closes at a timestamp are applied before opens
  at the same timestamp.
- A trade is skipped when `max_concurrent` trades are already open (default 5),
  when the new trade would push the total open risk above `max_open_risk_pct`%
  of equity (default 6%), or when the rule's list does not include the coin.
- Volatility targeting: the budget is multiplied by
  `clamp(target_vol / realized_vol, 0.25, 2.0)`, where realized vol is the
  annualized standard deviation of the last 30 days of 4h close-to-close log
  returns of that coin at the trade's open.
- Correlation cap: the 90-day daily-return correlation of two coins at the
  trade's open; a new trade is skipped when an open trade in the same
  direction has a correlation above 0.8.

## Real multi-symbol engine

`server/portfolio_engine.py` runs one `TradingEngine` per coin on one shared
account: shared equity, shared day stats, shared peak, one risk budget per
trade, a cap on open positions and a cap on open risk. The backtest runs the
same balanced rules on the same CSVs (combined feed) with the same costs and
funding. The engine is compared with the replay on the honest rule:

- the trade count and the net P&L must be within 5% of the replay, or the
  difference must be explained by the engine's own gates (pending order
  occupies a slot, the daily loss brake, the drawdown brake);
- the engine's own numbers (PF, drawdown, losing years) are reported as they
  come out, not the replay's.

## Decision rules

- **Honest rule**: among the walk-forward rules, the one with the highest
  compounded net over 2024-2026 with at least 100 trades and max drawdown <=
  25% of the peak. Ties go to the rule with fewer trades skipped and then to
  the simpler rule (yearly before quarterly, higher minimum trades first).
- **Construction**: a variant passes only if it raises net profit over the
  honest rule's default (5 slots, 6% open risk, 1% risk) with max drawdown %
  not deeper by more than 2 points, or the same net with a lower drawdown.
  Calmar is the tie-breaker.
- **Engine match**: the engine is accepted as the real thing when its net and
  trade count are within 5% of the replay or the difference is explained by
  the engine's own gates; the engine's numbers are the ones that ship.
- **Monte Carlo**: 2,000 draws of one year of trades from the per-trade return
  on equity (same method as round 0.2.75). Ruin means equity at or below 50%
  of the start.
- **What ships**: the honest coin list (the 2026 list from the chosen rule),
  the multi-symbol engine with the honest list as the default portfolio, the
  measured numbers in the README and the presets, and the losing years shown.
- Nothing here is a promise. The report keeps the per-year rows and the
  losing years so the reader sees the bad years too.
