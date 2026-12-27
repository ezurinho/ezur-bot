# Round 0.19.0 research: what the public sources say and the gate plan

Twelve families no earlier round touched: six indicators computed from the coin's own 4h bars,
six macro series from Yahoo daily closes. All Yahoo symbols were checked today.

## Indicators (from 4h candles)

1. **Twiggs Money Flow** — Colin Twiggs' volume flow: true-range weighted volume, EMA-smoothed,
   read above or below zero.
   Sources: Incredible Charts "Twiggs Money Flow"; QuantifiedStrategies "Twiggs Money Flow –
   Backtest Strategy And Trading Rules (78% win rate)".
2. **Bollinger BandWidth** — (upper - lower) / middle of the 20-bar Bollinger bands; narrow means
   a squeeze, wide means a stretched tape.
   Sources: StockCharts ChartSchool "Bollinger Band Squeeze"; CM Elite Group "Bollinger Bands:
   Settings, Squeeze, %B and Trading Uses".
3. **Donchian channel width** — highest high minus lowest low over N bars, as a percent of close.
   Sources: Trading Technologies "Donchian Width"; GoCharting "Donchian Width".
4. **Chaikin volatility** — rate of change of the EMA of (high - low).
   Sources: Fidelity "Chaikin Volatility (VT)"; LuxAlgo "Chaikin Volatility".
5. **Market Facilitation Index (Bill Williams)** — (high - low) / volume: how much price moved
   per unit of volume.
   Sources: LuxAlgo "Bill Williams Market Facilitation Index"; Capital.com "Market Facilitation
   Index: Bill Williams' Volume Efficiency Tool".
6. **Vertical Horizontal Filter (VHF)** — (highest close - lowest close) / sum of absolute
   close-to-close changes over N bars; high means trending, low means sideways.
   Sources: Trading Technologies "Vertical Horizontal Filter"; Jeroen Bouma "VHF: Formula and
   Interpretation".

## Macro series (Yahoo daily closes, 2016-12-27..2026-12-24 unless noted)

1. **MSTR** (MicroStrategy) — the most levered listed proxy for bitcoin. 2513 rows.
   Sources: Forbes 2025-03-25 "What Is The Correlation Between BTC And MSTR?"; CoinDesk
   2024-12-04 "MicroStrategy's BTC Correlation and Leverage".
2. **COIN** (Coinbase) — crypto exchange equity. Starts 2021-04-14 (1433 rows).
   Sources: Coinbase investor pages and crypto-equity correlation notes.
3. **IWM** (iShares Russell 2000) — small caps, the risk appetite sleeve of US equity. 2513 rows.
   Sources: IMF Working Paper 2023/163 "The Crypto Cycle and US Monetary Policy".
4. **VGK** (Vanguard FTSE Europe) — Europe equity. 2513 rows.
   Sources: Morningstar VGK risk page; Vanguard VGK profile.
5. **UNG** (United States Natural Gas) — natural gas, the other energy leg. 2513 rows.
   Sources: SEC UNG filing; "Hedging Bitcoin with commodity futures: copper, gas, gold and crude
   oil" (North American Journal of Economics and Finance, 2024).
6. **USDCAD** (Yahoo USDCAD=X) — the petro-currency read against oil. 2602 rows from 2016-12-26.
   Sources: Alberta Central "The Canadian dollar: A petro-currency no more"; Pomegra "How Oil
   Prices Affect USD/CAD".

## Gate plan for 0.19.0

- Baseline: the shipped strategy plus the Chandelier exit and the Know Sure Thing promotions,
  measured the same way: 706 trades, net 269,082.91, 42.21% a year, closed drawdown 14.86%,
  marked drawdown 18.95%, fresh 84,404.17 with drawdowns 14.86% / 21.69%, daily Sharpe 0.1445
  over 452 days. `PRIOR_TRIALS` will be 210 + 12 = 222 for the round.
- Probes (one per family): TMF confirms the trade; Bollinger BandWidth below its cap; Donchian
  width above its floor; Chaikin volatility below its cap; Market Facilitation Index above its
  floor; VHF above its floor; then the six macro regimes against their SMA(50) (MSTR, COIN, IWM,
  VGK, UNG above, USDCAD below or above).
- Gate: the same one every round runs (28 base coins, 40-coin pool, engine match, Monte Carlo,
  walk-forward, multiple testing). Two workers for light CPU; resume from the per-coin cache
  when paused.
- If a probe passes every bar it is promoted to the live paper profile (strategy params only).
