# Round 0.2.76 pre-registration

Written before the run. Paper research only: no account, no key, no order.

## Question

Can the 4h trend profile make more money per year on the same capital, with
the same or a lower drawdown, and how much capital does 24,000 USDT a year
need? The ideas come from the papers and posts read for this round:

- AdaptiveTrend (arXiv 2602.11708): 6h trend following on many perps, a
  trailing stop, a rolling asset selection and an asymmetric 70/30 long-short
  risk split.
- Johansson and Boyd (arXiv 2412.02654): simple risk allocation and a fixed
  crypto share diluted with cash.
- Janorium Donchian breakout (2026): 4h Donchian-20 + EMA200 + RSI band, 2 ATR
  stop, 3 ATR trail, short only when funding is positive; BTC looked great and
  the 20 unseen perps were mixed.
- Grobys et al. (Springer 2025): momentum crashes, volatility-managed
  momentum, momentum is a large-cap effect.
- Risk Parity with Trend-Following (JAI 2025): trend following improves risk
  parity.

Each question is tested on its own, then together:

1. more coins: 17 more OKX spot 4h symbols (XLM, ETC, ATOM, NEAR, FIL, AAVE,
   UNI, ALGO, HBAR, ICP, SHIB, APT, OP, LDO, ARB, SUI, TRX);
2. an equal-risk portfolio replay over the coins on one shared equity;
3. coin selection: each month trade only the top K coins by trailing 90-day
   return;
4. volatility targeting (`sizing="vol_target"`, `target_vol_annual`);
5. Kelly sizing (`sizing="kelly"`, `kelly_fraction`);
6. a short risk factor (shorts get a share of the long risk, 70/30 style);
7. exits: partial exit, time stop, re-entry after a stop, exit on opposite,
   break-even level, trailing distance, reward target;
8. a channel / stop / trail grid with walk-forward;
9. real Binance funding for ETH, SOL, XRP and the new passing coins;
10. timeframe: 1-day candles against 4-hour candles on BTC, ETH, SOL;
11. costs stress: 10 and 15 bps per side, 2 and 3 ticks of slippage.

## Data and costs

- OKX public 4h CSVs in `data/okx/` for 28 symbols, 2020-01-01 to 2026-12-01.
  The 11 symbols of round 0.2.75 are unchanged; the 17 new ones are fetched
  with `tools/fetch_okx_history.py` and each has a manifest with its SHA-256.
  Some new coins listed after 2022 (APT, OP, LDO, ARB, SUI), so their window
  is shorter; the report shows the first candle of each.
- 1-day CSVs for BTC, ETH, SOL (already in `data/okx/`) for the timeframe
  question.
- The sealed holdout 2026-12-01 to 2027-05-31 is never opened: every run ends
  at 2026-12-01.
- 5 bps taker fee per side, explicit commission 0, one tick of slippage,
  next-open fills, 25,000 USDT start.
- Real OKX contract sizes from `data/okx/contract_specs.json` (ct_val, tick,
  lot), extended with the new symbols.
- Funding: `data/funding/BTCUSDT_funding_binance.csv` for BTC and new
  `data/funding/{SYMBOL}USDT_funding_binance.csv` files for ETH, SOL, XRP and
  the new coins that pass the bar. A run without a funding file charges no
  funding and the report says so.
- The default profile is the base: `channel_trend` channel 30, stop 3 ATR,
  target 6R, filter 200 bars, ADX 14/25, break-even 1R, 0.5% risk, funding CSV
  with a 3 bps filter. The balanced candidate is the 0.2.75 winner: trailing
  4 ATR, one pyramid add at 1R, 1% risk, funding filter 3 bps.

## Portfolio replay model

The engine trades one symbol at a time, so the portfolio is a replay over the
closed trades of each symbol's own backtest (same rules, same window, same
costs). The replay is fixed before the data:

- Shared equity E starts at 25,000 USDT.
- At a trade's open, the risk budget is `risk_pct% * E` (default 1%), times
  the side weight (long 1.0, short `short_risk_factor`).
- At the close, E grows by `R * budget`, where R is the trade's net R multiple
  from its single-symbol backtest (it already carries fees, funding and
  slippage).
- Events are ordered by time; closes at a timestamp are applied before opens
  at the same timestamp.
- A trade is skipped when `max_concurrent` trades are already open, or when
  the new trade would push the total open risk above `max_open_risk_pct`% of
  equity.
- Coin selection: at each month start (UTC) the coins with data are ranked by
  their trailing 90-day close-to-close return; only the top K are allowed to
  open trades during that month.
- Volatility targeting in the replay: the budget is multiplied by
  `clamp(target_vol / realized_vol, 0.25, 2.0)`, where realized vol is the
  annualized standard deviation of the last 30 days of 4h close-to-close log
  returns of that coin at the trade's open.
- Cost stress in the replay: an extra fee of `x` bps per side subtracts
  `2 * x / 10000 * entry / |entry - stop|` R from each trade.

Variants: BTC alone (the 0.2.75 baseline), the 11 coins of 0.2.75, the coins
that pass the bar with 3, 5 and 8 concurrent slots, no cap, shorts at 70%,
top 5 and top 8 by momentum, vol target 20% and 30%.

## Decision rules

- A coin passes when the balanced candidate gives PF >= 1.3, at least 100
  trades, positive net and max drawdown <= 25%. Coins listed after 2022 keep
  the same bar; the report shows their trade count.
- A candidate is better only if it raises net profit on the same window
  without a deeper drawdown than the base by more than 2 points, or if it
  raises profit with the same drawdown. Calmar (CAGR / max drawdown %) is the
  tie-breaker for the sizing questions.
- Vol targeting and Kelly pass only if Calmar is higher than the fixed 1%
  balanced candidate and max drawdown % is not deeper by more than 2 points.
  Kelly needs at least 20 closed trades; before that it uses the fixed risk
  percent. The Kelly fraction is `f* = max(0, p - (1 - p) / b)` from the
  closed book's R multiples, the same formula as the risk sizing lab.
- The short risk factor passes only if Calmar is higher and max drawdown % is
  not deeper by more than 2 points.
- Exits pass only if net profit is higher with max drawdown % not deeper by
  more than 2 points, or net profit is the same with a lower drawdown.
- Grid walk-forward: on each 2-year fit window the combo with the highest net
  profit is chosen; the next year of that same combo is the out-of-sample
  answer. The grid passes only if the sum of the 5 test years is positive and
  at least 4 of 5 test years are positive.
- Funding for alts: keep the 3 bps filter only if it does not cut net profit
  by more than 10% and it lowers the funding paid.
- Timeframe: 1-day replaces 4-hour only if it raises net profit with max
  drawdown % not deeper by more than 2 points.
- Costs stress: a candidate stays only if it is still positive at 10 bps per
  side and 2 ticks of slippage.
- Monte Carlo: 2,000 draws of one year of trades from the per-trade return on
  equity (same method as round 0.2.75). Ruin means equity at or below 50% of
  the start.
- Nothing here is a promise. The report keeps the per-year rows and the
  losing years so the reader sees the bad years too.
