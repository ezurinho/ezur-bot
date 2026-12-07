# Post-mortem — seven families, 40 variants, no deployable edge

**Update 2026-11-27:** after this text H8 was measured (spread of
funding Binance–Hyperliquid): 17 OOS episodes, +0.32%, 0.0094 R; also failed
for sample and hope. Then H9 (spot-perp basis) was measured: 22 episodes,
-0.21%, PF 0.1356 and -0.0047 R; failed by sample, PF, hope and top-5. He
registration remains at 50 variants.

**Fecha:** 2026-11-27
**Alcance:** SMA 15 m, Donchian 1 h (H1), carry BTC (H2), momentum
cross-sectional (H3), pair reversal (H4). All pre-registered, measured and
archived. None pass the hard doors in OOS.

## What was measured

| Familia | Variantes | Mejor OOS | Veredicto |
|---|---:|---|---|
| SMA 15 m | 5 | PF 0,9763, +0,0252 R | archivada |
| Donchian 1 h | 5 | PF 0,7529, -0,0436 R | archivada |
| Carry BTC | 5 | +2,35 % anual, 4 episodios | archivada por muestra |
| Momentum cross-sectional | 5 | PF 0,7046, -30,9 % | archivada |
| Pares contra BTC | 5 | PF 0,9235, -2,75 % | archivada |
| Carry cross-sectional de funding | 5 | PF 1,1849 raw, DSR 0,54 | archivada |
| TSMOM long-only | 5 | -40,8 %, peor que BTC | archivada |
| Flujo de taker | 5 | -27,3 %, PF 0,9355 | archivada |

**Total: 40 measured variants.** The record is in `docs/TRIALS.md`.

## The pattern

1. **The gross fades out of 2020-2021.** The four families have their
   best stretch in the alt-season cycle and zero rates; 2025-2026 is negative or
   plan for everyone. It is not a problem of parameters: it is a change of regime.
2. **Cost is not to blame.** The OOS weighted cost is between 0.006 and
   0.03 R per operation, well below the gate of 0.25 R. When the signal
   it exists, friction does not eat it; When it does not exist, downloading it does not create it.
3. **Concentration reveals the lack of premium.** In H1 and H3, remove five
   operations/periods convert profit into loss. A stable advantage
   no depende de cinco rachas.
4. **The best result is the carry**, +2.35% annually with 4 episodes: positive,
   but indistinguishable from luck and below a Treasury bill.
5. **The sample is not the main problem.** H1, H3 and H4 have 227-728
   OOS trades and lose; The carry has 4 and earns little. More sample no
   fix a signal that is not there.
6. **The first near-success was killed by the DSR, not the cost.** The funding variant
   H5 gross passed PF, hope, cost and top-5 in full window
   (+36.25%, PF 1.1849), but the DSR with 30 trials is 0.54 and the top-5 is
   negative in 2025 and in 2026 separately. Furthermore, 78% of the P&L is price,
   no funding: it was alts momentum disguised as carry. Without the DSR and the
   analysis by subperiods, an illusion would have been displayed.
7. **The TSMOM long-only was beta, not alpha.** In development it multiplied by 148
   with DD -89%; in OOS it lost -40.8% compared to -18.0% for BTC and with worse
   drawdown. The 60-day variant beat BTC in net (+0.1%) but with DD
   -61.7% and P&L without top-5 of -20,400: beat BTC while remaining with more risk no
   It's an advantage. The benchmark gate was added before measuring and avoided the
   self-deception.
8. **Taker flow also does not pay in 3 days.** H7 went from +328.7% in
   development to -27.3% in OOS (PF 0.9355). The cost is 0.0075 R: the gross already
   It is negative. The only variant that does not lose (tertiles) remains at -0.17%,
   flat noise. It is confirmation that the aggregated order flow has power
   contemporary explanatory, not a premium to this horizon.

## What did improve

- Pre-registration before measuring, frozen data with SHA-256 and variants
  declaradas.
- Correction of a real measurement error: the R was calculated against the stop
  trailed and amplified the losses.
- Registration of 25 trials so that the DSR is not calculated on the variant
  conveniente.
- Separation between the order engine and the research simulators
  (carry, momentum, pairs), with own tests.

## What should be changed (requires decision, does not apply alone)

1. **Other class data:** order flow, options (Deribit), on-chain
   (MVRV, exchange flows) or liquidations. The four families use price
   and funding; The edge may be in data that the price does not contain.
2. **Universe:** get out of BTC-only and the big 7. The cross-section of
   Small altcoins have more dispersion, but also more cost and more
   supervivencia.
3. **Gate for low turnover:** the carry cannot give 100 operations in 22
   months. If you want to study, you need your own door (episodes ≥ 30,
   ≥ 5 years, net > letter + 2%, top-5 concentration). Change it without declaring it
   It would be to disguise the result.
4. **Multi-venue execution:** the carry and the pairs live off the basis and the
   funding; A model with a single venue and a funding proxy is not enough to
   poner dinero.

## Rule for next session

No other price/funding hypothesis is executed on BTC or the Big 7 without
declare the test in `docs/TRIALS.md` and without a new reason (data, universe or
microstructure). Repeating the search with another threshold is not a new hypothesis:
It is the same test with another name.

**No real money is put in.** `live_enabled=false`; the laboratory does not have one
ventaja que justifique capital.
