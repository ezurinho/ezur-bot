# Post-mortem — seven families, 40 variants, no deployable edge

**Update 2026-11-27:** after this text H8 was measured (spread of
funding Binance–Hyperliquid): 17 OOS episodes, +0.32%, 0.0094 R; also failed
for sample and expectancy. Then H9 (spot-perp basis) was measured: 22 episodes,
-0.21%, PF 0.1356 and -0.0047 R; failed on sample, PF, expectancy and top-5. The
record remains at 50 variants.

**Date:** 2026-11-27
**Scope:** SMA 15 m, Donchian 1 h (H1), carry BTC (H2), momentum
cross-sectional (H3), pair reversal (H4). All pre-registered, measured and
archived. None pass the hard gates in OOS.

## What was measured

| Family | Variants | Best OOS | Verdict |
|---|---:|---|---|
| SMA 15 m | 5 | PF 0.9763, +0.0252 R | archived |
| Donchian 1 h | 5 | PF 0.7529, -0.0436 R | archived |
| Carry BTC | 5 | +2.35% annually, 4 episodes | archived for sample |
| Momentum cross-sectional | 5 | PF 0.7046, -30.9% | archived |
| Pairs against BTC | 5 | PF 0.9235, -2.75% | archived |
| Cross-sectional funding carry | 5 | PF 1.1849 raw, DSR 0.54 | archived |
| TSMOM long-only | 5 | -40.8%, worse than BTC | archived |
| Taker flow | 5 | -27.3%, PF 0.9355 | archived |

**Total: 40 measured variants.** The record is in `docs/TRIALS.md`.

## The pattern

1. **The gross fades out of 2020-2021.** The four families have their
   best stretch in the alt-season cycle and zero rates; 2025-2026 is negative or
   bad for everyone. It is not a problem of parameters: it is a change of regime.
2. **Cost is not to blame.** The OOS weighted cost is between 0.006 and
   0.03 R per trade, well below the gate of 0.25 R. When the signal
   exists, friction does not eat it; when it does not exist, making it cheaper does not create it.
3. **Concentration reveals the lack of premium.** In H1 and H3, removing five
   trades/periods turns profit into loss. A stable edge
   does not depend on five streaks.
4. **The best result is the carry**, +2.35% annually with 4 episodes: positive,
   but indistinguishable from luck and below a Treasury bill.
5. **The sample is not the main problem.** H1, H3 and H4 have 227-728
   OOS trades and lose; the carry has 4 and earns little. More sample does not
   fix a signal that is not there.
6. **The first near-success was killed by the DSR, not the cost.** The funding variant
   H5 gross passed PF, expectancy, cost and top-5 in the full window
   (+36.25%, PF 1.1849), but the DSR with 30 trials is 0.54 and the top-5 is
   negative in 2025 and in 2026 separately. Furthermore, 78% of the P&L is price,
   not funding: it was alt momentum disguised as carry. Without the DSR and the
   analysis by subperiod, an illusion would have been displayed.
7. **The TSMOM long-only was beta, not alpha.** In development it multiplied by 148
   with DD -89%; in OOS it lost -40.8% compared to -18.0% for BTC and with worse
   drawdown. The 60-day variant beat BTC in net (+0.1%) but with DD
   -61.7% and P&L without top-5 of -20,400: beating BTC while taking more risk is not
   an edge. The benchmark gate was added before measuring and avoided the
   self-deception.
8. **Taker flow also does not pay in 3 days.** H7 went from +328.7% in
   development to -27.3% in OOS (PF 0.9355). The cost is 0.0075 R: the gross already
   is negative. The only variant that does not lose (tertiles) stays at -0.17%,
   flat noise. It confirms that aggregated order flow has
   explanatory power in the present, not a premium at this horizon.

## What did improve

- Pre-registration before measuring, frozen data with SHA-256 and variants
   declared.
- Correction of a real measurement error: the R was calculated against the stop
  trailed and amplified the losses.
- Registration of 25 trials so that the DSR is not calculated on the variant
   that is convenient.
- Separation between the order engine and the research simulators
  (carry, momentum, pairs), with own tests.

## What should be changed (requires decision, does not apply alone)

1. **Other data classes:** order flow, options (Deribit), on-chain
   (MVRV, exchange flows) or liquidations. The four families use price
   and funding; the edge may be in data that price does not contain.
2. **Universe:** move beyond BTC-only and the big 7. The cross-section of
   small altcoins has more dispersion, but also more cost and more
   survivorship.
3. **Gate for low turnover:** the carry cannot give 100 operations in 22
   months. To study it, you need your own gate (episodes ≥ 30,
   ≥ 5 years, net > Treasury bill + 2%, top-5 concentration). Changing it without declaring it
   would be disguising the result.
4. **Multi-venue execution:** carry and pairs live off the basis and
   funding; a model with a single venue and a funding proxy is not enough to
   risk money.

## Rule for next session

No other price/funding hypothesis is run on BTC or the Big 7 without
declaring the test in `docs/TRIALS.md` and without a new reason (data, universe or
microstructure). Repeating the search with another threshold is not a new hypothesis:
It is the same test with another name.

**No real money is put in.** `live_enabled=false`; the lab has no
edge that justifies capital.
