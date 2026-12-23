# Round 0.2.75 pre-registration

Written before the run. Paper research only: no account, no key, no order.

## Question

What raises the annual profit of the shipped 4h BTC profile, and by how much?
The eleven ideas from the Captain and esteban are tested one by one, then
together:

1. more coins (ETH, SOL, BNB, XRP, DOGE, AVAX, LINK, LTC, ADA, DOT);
2. a 200-day trend filter (`filter_days`);
3. a trailing stop instead of the fixed target (`target_mode="trailing"`,
   `trail_atr_k`, or the risk `trail_after_r` rule);
4. more risk: 0.5%, 1%, 1.5% and 2% per trade;
5. compounding: percent of the running equity against a fixed dollar risk;
6. walk-forward: rolling 2-year fit, next year test;
7. Monte Carlo: bootstrap of one year of trades from the closed R multiples;
8. funding: real Binance BTC funding payments and a funding filter;
9. Telegram and Discord alerts (product feature, not a backtest);
10. real OKX mode with safety limits (product feature, not a backtest);
11. grid and DCA strategies for sideways markets.

## Data and costs

- OKX public 4h CSVs in `data/okx/` for 11 symbols, 2020-01-01 to 2026-12-01.
- The sealed holdout 2026-12-01 to 2027-05-31 is never opened: every run ends
  at 2026-12-01.
- 5 bps taker fee per side, explicit commission 0, one tick of slippage,
  next-open fills, 25,000 USDT start.
- Real OKX contract sizes from `data/okx/contract_specs.json` (ct_val, tick,
  lot). The shipped profile now uses the real BTC-USDT-SWAP contract: 0.01 BTC
  per contract, tick 0.1, tick value 0.001.
- Funding: `data/funding/BTCUSDT_funding_binance.csv` (Binance Vision monthly
  archives, 2020-01 to 2026-11) for BTC. The alt runs have no funding file and
  charge no funding; the report says so.
- The default profile is the base: `channel_trend` channel 30, stop 3 ATR,
  target 6R, filter 200 bars, ADX 14/25, break-even 1R, 0.5% risk, funding CSV
  with a 3 bps filter.

## Decision rules

- A candidate is better only if it raises net profit on the same window
  without a deeper drawdown than the base by more than 2 points, or if it
  raises profit with the same drawdown.
- A coin passes when the balanced candidate (trailing 4 ATR, one pyramid add at
  1R, 1% risk, funding filter 3 bps) gives PF >= 1.3, at least 100 trades,
  positive net and max drawdown <= 25%.
- Walk-forward: on each fit window the variant with the highest net profit is
  chosen; the next year of that same variant is the out-of-sample answer. No
  parameter is refit inside the test year.
- Monte Carlo: 2,000 draws of one year of trades (trades per year = total
  trades / 7) from the balanced candidate's R multiples at 1% risk. Ruin means
  equity at or below 50% of the start.
- Grid and DCA are kept only if they are positive after costs; they are not
  mixed into the trend profile.
- Nothing here is a promise. The report keeps the per-year rows and the losing
  years so the reader sees the bad years too.
