# Families with new data after H7

**Fecha:** 2026-11-27
**Status:** H8 and H9 measured and filed on 2026-11-27. The advance review
from 2026-11-27 (`docs/REVISION-DISENO-H10.md`) **discards on-chain as a family**
and sets H10 = universe extension of H5 to the long section. Any execution
Future starts with a hashed pre-registration.

## Criterio de valor

I don't order by how interesting it sounds, but by:

1. **Out-of-sample evidence with costs** (not just contemporaneous).
2. **Really new data**, not another price/funding transformation on the
   mismos 20 nombres.
3. **Deployability with this bot** (spot/perp on Binance; two venues like
   reasonable maximum).
4. **Effort/benefit ratio** and free availability of data.

The 50 variants already measured teach three things that determine the list:
single venue carry is arbitraged (H2/H5), price momentum is beta
or it is dead (H3/H6), and the 3-day taker flow fades (H7). A
new family has to be **orthogonal** to those three.

## Ranking original (2026-11-27, antes de medir H8 y H9)

| # | Family | New data | Evidence | Effort | Drop down? | Value |
|---|---|---|---:|---:|---|---|
| 1 | Funding spread between venues | Hyperliquid/Bybit/OKX funding, not just Binance | Lau 2026: 4.6% in 2025, t HAC 4-8, 4-5/5 folds | 2-3 weeks | Yes, two venues | **High** |
| 2 | Basis spot-perp in 20 alts | Alts spot prices; the basis is not funding | Chi 2023: t=7.10; BIS carry | 1-2 weeks | Yes, spot+perp | **High-medium** |
| 3 | Stablecoin on-chain flows | Stablecoin supply, TVL, DEX volume | JBF 2022 (reservations), Grobys 2026 (MVRV) | 1-2 weeks | As filter | **Medium** |
| 4 | Macro liquidity | DXY, real rates, Fed balance sheet, TGA | Mixed; is beta timing | 1 week | As filter | **Medium-Low** |
| 5 | Options Volatility Premium | DVOL/IV from Deribit | QF 2024, JEF 2023; decay 2024-2026 | 3-4 weeks | Not without options | **Medium (research)** |
| 6 | Waterfalls and open interest | OI and settlements | Real reversal, not payable | 2 weeks + data lock | No | **Low** |
| 7 | Sentiment (Google/Twitter) | Search terms, posts | Weak and noisy | 1-2 weeks | No | **Low** |

---

## Current ranking (revision of 2026-11-27)

| # | Family | Premium per episode | Fake with doors? | Drop down? | Verdict |
|---|---|---:|---|---|---|
| 1 | Cross-sectional carry on the long stretch (H5 extension) | High: funding dispersion grows as capitalization decreases | Yes | Yes, only perpetual | **H10** |
| 2 | Spread between venues in the long stretch | High | **No**: Hyperliquid has no history of small caps | Yes | out for data |
| 3 | Stablecoin on-chain flows | Beta, not prime | **No**: neither 100 ops nor DD 2.5% | Filter only | discarded as family |
| 4 | Macro liquidity | Beta | Yes, but it is timing of an asset | Yes | discarded (already H6) |

Options and waterfalls are still out due to infrastructure and truncated history.
The full justification is in `docs/REVISION-DISENO-H10.md`.

---

## 1. Funding spread between venues — the best bet

**Why.** He is the only carry that survived an OOS test with costs in the
research: Lau (2026, SSRN 6993978) finds that Hyperliquid pays 14.7%
annualized more than Binance/Bybit in 2024 and 4.6% in 2025, with t HAC 4-8 and 4-5 of
5 walk-forward folds. It is not the level carry of H2 nor the cross-section of H5:
is the **same active in two venues**, delta-neutral, without exposure to
price direction or momentum sorting.

**New data.** Historical funding of Hyperliquid (`fundingHistory`) and Binance,
more mark price of each venue. Bybit (CloudFront blocking) and OKX checked
(only 67 days of history); both were left out before measuring. All public and
free; froze with hash panel.

**Esbozo de regla (no pre-registrada).** Spread anualizado = funding del venue
expensive − funding of the cheap. Enter when the spread exceeds 10-15% annualized and
there is liquidity; long perp in the cheap venue, short in the expensive one, same
notional; exit when it drops below 3%. Costs 6 bp per leg and side, plus a cost of
transferencia declarado (no se transfiere en cada rebalanceo).

**Which would kill her.** Less than 100 OOS operations; net after costs
transfer below T-bill + 2%; DSR < 0.95 with 45 trials; spread
comprimido a <3 % en 2025-2026 (que es lo que sugiere Talos).

**Resultado H8 (2026-11-27):** Binance + Hyperliquid, 5 majors, 17 episodios
OOS (34 operaciones) y 0,0094 R. +0,32 % neto, PF 10,46, funding +179,90 USD y
costs 119 USD. Failure shows and hope; the spread exists but it is too much
rare and small. Filed in `docs/ARCHIVO-H8.md`.

**Riesgos.** Riesgo de venue (solvencia, retiradas), latencia de transferencia,
misalignment of funding intervals, Hyperliquid capacity outside of BTC and
ETH. It is the family with the most moving parts; also the one with the most evidence
recent and specific.

## 2. Basis spot-perp en 20 alts

**Why.** Chi (2023) finds that the basis factor is the predictor
strongest cross-sectional (t=7.10, 305% net at 5 bp, 1-day hold); the BIS
documents average carry >10%. H5 ordered by **funding**, not by basis, and his paw
short was momentum. Here the position is long spot / short perp per asset: no
There is a short leg of price, only basis collection and funding.

**New data.** Daily spot prices of the 20 alts (Binance Vision, free),
which were not used in H1-H7; The basis is calculated against the perp that we already have.
Funding continues to be an input, but the signal is the spot-perp premium.

**Rule sketch.** Annualized basis = (perp/spot − 1) × 365 / days of
holding company. Sort the 20 alts; long spot / short perp in the top quintile;
exit when the basis falls below 3%; weekly rebalancing; 6 bp per
leg and side. Single asset alternative with threshold (only when the basis
supere 10 %).

**What would kill her.** Less than 100 OOS operations (if using high threshold); net
< T-bill + 2%; PF < 1.10; DSR < 0.95. The 2025-2026 basis is 3-5%:
there may not be enough episodes, and that would be the result, not a failure of
implementation.

**Riesgos.** Capacidad, fees, slippage en spot, funding que cambia, y solapamiento
economical with H2/H5 (although the construction is different). It is the most family
easy to implement and the quickest to discard.

**Resultado H9 (2026-11-27):** 20 alts, 22 episodios OOS (44 operaciones),
-0.21%, PF 0.1356 and -0.0047 R. The funding per episode (5.56 USD) does not cover the
cost ($8.75); the five variants lose and the top quintile concentrates
on BNB (13 of 22 episodes). The entry score falls from 10.8 bp/day in
development to 4.9 in OOS. Filed in `docs/ARCHIVO-H9.md`; does not open
holdout.

## 3. Flujos on-chain de stablecoins

**Why.** It's a different kind of data: stablecoin supply and flow
towards exchanges they measure liquidity and risk appetite, not price. literature
encuentra que las reservas de exchanges predicen retornos y volatilidad
(Journal of Banking & Finance 2022) y que MVRV/NUPL baten a buy-and-hold
(Grobys et al. 2026), although with in-sample thresholds and few cycles.

**New data.** DefiLlama (free): stablecoin supply by chain, TVL, volume
de DEX; complemento on-chain de USDT/USDC. Los flujos de exchange etiquetados
They are still paid (CryptoQuant/Glassnode), so the free version is
weaker: stablecoin and TVL supply, not exchange netflows.

**Rule outline.** Weekly signal: stablecoin supply growth to 7 and
30 days; long BTC/ETH when growth exceeds its historical median, cash yes
no. Puerta de benchmark obligatoria: batir a BTC buy-and-hold en neto y en DD.

**What would kill it.** Not beating BTC in net or having worse DD; DSR < 0.95; that the
signal is just a proxy for beta. It will probably end up being a filter
regime, not a strategy.

**Risks.** Beta, confusion with the cycle, on-chain data revisions and
historia corta de algunas cadenas.

## 4. Liquidez macro

**Why.** Crypto is sensitive to global liquidity and real rates;
FRED is free and daily/weekly. Can reduce drawdowns from long exposure
BTC, although it does not generate a market-neutral premium.

**New data.** DXY, 10-year real yield (DFII10), Fed balance sheet
(WALCL), TGA (WTREGEN) and RRP (RRPONTSYD). None were used in H1-H7.

**Rule outline.** Risk-on when real yield falls or liquidity becomes
expande; long BTC, cash si no. Rebalanceo semanal; benchmark BTC; 5 variantes.

**What would kill it.** Not beating BTC in net, or beating it with worse DD; DSR < 0.95.
It is a timing strategy: the risk of overfitting with 5 macro variables is
alto.

**Risks.** Beta, regime, data review and seasonality of the Fed. Value
medium-low; It serves more as a filter for another strategy than as its own family.

## 5. Prima de volatilidad de opciones

**Why.** The volatility risk premium in BTC is real and higher than in the
S&P 500; vender volatilidad paga a largo plazo (Quantitative Finance 2024;
Journal of Empirical Finance 2023). It's a totally new kind of data.

**New data.** Deribit DVOL and the current options chain; the history of
executable surfaces are not rebuilt for free, so the backtest would be with
DVOL and realized variance, not with historical option prices.

**Problem.** This bot is spot/perp: there is no option execution, margin or
liquidation of short options. Without that infrastructure, the family is research,
not a deployable strategy. In addition, the harvest is concentrated in 2021-2023 and
declines to ~0 in 2024-2026 based on unreviewed evidence.

**Which would kill it.** Not being able to rebuild an executable surface; negative net
with conservative costs; DSR < 0.95; dependence on the volatility estimator.

**Risks.** Incomplete execution, margin, queue, and historical data.

## 6. Cascadas y open interest

**Why.** Reversal after cascades is mechanically well documented
(negative autocorrelation at 1-30 minutes; rebounds of 4% in 24 hours after
massive liquidations). But the edge lives in minutes, the spread multiplies
×20 just when you want to enter and the `forceOrders` history is truncated.

**New data.** Historical open interest and liquidations; Binance OI is
free but limited to 30 days, and full settlements are not
available via public API.

**What would kill her.** Not getting the history; cost > expected return; spread
waterfall; insufficient sample. It is the family with the worst relationship
evidencia/disponibilidad para un bot lento.

## 7. Sentimiento (Google/Twitter)

**Why.** It's new and cheap data, but the evidence is weak and noisy; Google
Trends has review and sampling, and Twitter/X limits the API. The data risk
mining is high.

**What would kill it.** Lack of OOS, cost, and the signal being a proxy for attention
which is already in the price. I wouldn't put it ahead of the previous ones.

---

## What not to try again

- Another variant of Donchian, SMA, momentum or funding on the same 20 names:
  It's already in the 40s and only inflates the DSR.
- Coinbase premium or ETF flows: research shows the effect is
  vanishes by aligning timestamps and that flows do not Granger-predict returns.
- Intraday seasonality as a directional signal: it is not robust; it only works
  to execute when the spread is lower.
- Order flow less than 1 hour: the edge is of the order of the cost and the bot is not of
  latencia.
- Pairs against BTC: H4 showed that spreads trend, not revert, to 30 days.

## Sequence recommendation

1. **H8: funding spread between venues.** Measured and archived: failed by sample
   and hope, not because of the sign of funding. It is not retried with another threshold.
2. **H9: basis spot-perp.** Measured and archived: failed by sample, PF, hope
   and top-5. The 2025-2026 carry does not cover 28 bp of cost. No retry with
   otro umbral.
3. **H10: it is not on-chain.** The advance review of 2026-11-27 rules out
   on-chain (it is not falsifiable with these gates and is beta with another name) and fixed
   H10 = universe extension of H5 to the long section of perpetuals. The pause of two
   weeks remains until 12-11-2026; then, pre-registration, measurement and
   archive. If the panel does not include the listed ones, H10 is not measured and is closed
   the search. Macro and options remain ruled out.

Each one starts with pre-registration and hash, 5 variants maximum, all 10
plan doors and same day filing rule. No exceptions.
