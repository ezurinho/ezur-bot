# H8 design review — funding spread between venues

**Date:** 2026-11-27  
**Brings forward** the review scheduled for 2026-12-04.
**Decision:** H8 is the funding spread of the same asset between Binance and
Hyperliquid. Options and on-chain data are not chosen in this round.

## Why H8

It is the only family in the post-H7 ranking with evidence outside of a recent sample.
and specific: Lau (2026, SSRN 6993978) documents a premium of Hyperliquid over
Binance/Bybit of 14.7% annualized in 2024 and 4.6% in 2025, with t HAC 4-8 and
4-5 of 5 walk-forward folds. The position is **the same asset in two venues**,
delta-neutral: it is not the H2 level carry, nor the funding cross-section of
H5, not a directional bet. Attack a different return source.

The premium has a specific economic explanation: the funding is the price that
The leveraged parties of each venue pay, and the arbitrage capital does not flow freely
between platforms for counterparty risk, transfer latency, collateral
fragmented and operational limits. Whoever collects the premium assumes risk of venue and
execution, not price risk.

## Why not the alternatives

- **Options (DVOL):** there is no options execution in this bot, no margin, no
  short volatility liquidation. It would be research, not a deployable strategy.
- **On-chain of stablecoins:** the free data is stablecoins and TVL offer, not
  tagged netflows from exchanges; the probable signal is a proxy for beta and the
  useful history is short.
- **Macro:** is beta timing, not a market-neutral premium.
- **Waterfalls/OI:** the public history is truncated and the edge lives in minutes,
  outside the horizon of this bot.

## Venues and data

- **Binance USD-M:** funding and daily closes already frozen in
  `data/funding_xs/` for 20 symbols.
- **Hyperliquid:** funding schedule and daily candles via public API. The endpoint
  returns at most 500 events per call; is paged by `startTime`.
- **OKX is out:** it was downloaded, but its public API only retains 67 days of
  funding (2026-08-26/2026-10-31), insufficient for 2023-2026. It is excluded before
  to measure, without using a partial section.
- **Bybit is out:** your API returns a CloudFront lock for this
  region. There is no attempt to bypass the block or use of a proxy. The absence is
  declared as a coverage limit, not as a result.

Universe: **BTC, ETH, SOL, XRP and DOGE**, the five largest with common history in
the two venues. The common window starts on 05-2023-12 (first funding of
Hyperliquid). Warmup has been used since that date, development since 2023-07-01 and
validation until 2026-11-01. The holdout 2026-12-01/2027-05-31 is not touched.

## Why it may fail

- The 2025-2026 spread may be compressed below costs, as
  Talos suggests. If so, it is archived; the threshold is not lowered to rescue it.
- Hyperliquid outside of BTC/ETH has less capacity depth and risk.
- There are only two venues: the spread is a single pair per asset, without a third
  reference that diversifies counterparty risk.
- Funding intervals do not match (1 h vs 8 h); they are summed daily,
  but the payment moment and the mark of each venue introduce noise.
- Venue risk is not observable in a backtest: bankruptcy or withdrawal
  blocked does not appear in the historical P&L.

## Stop criterion

If the candidate does not pass PF, expectancy, top-5 or sample in OOS, the
same day and goes to H9 (spot-perp basis). No additional thresholds are tested
after seeing the results. Pre-registration with the five variants remains in
`docs/PRE-REGISTRO-H8.md`.

## Result (2026-11-27)

It was measured and filed the same day. Candidate H8-S7-W-12 gained +0.32% on OOS
(PF 10.46), but only had 17 episodes (34 operations) and 0.0094 R: failure
sample and expectancy. None of the five variants reached 100 trades. The
detail is in `docs/ARCHIVO-H8.md`; the holdout did not open.
