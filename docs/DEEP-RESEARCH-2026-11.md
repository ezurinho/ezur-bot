# Background research: what the evidence says about carry and where the money is

External review done on 2026-11-27 on four fronts—academic and
industria sobre carry de funding, rendimientos reales de estrategias
market-neutral, statistical validation practice and data sources
available—to contrast the laboratory file against what has been published. No
It is a systematic review: it is a reading with primary sources as long as
They existed, and with the provenance marked when they did not.

---

## 1. The bonus was compressed to a T-bill

| Fuente | Muestra | Resultado |
|---|---|---|
| Zetlin-Jones, *The Crypto Carry Trade* (CMU, 2022) | Binance 2020-08/2022-06, 8 hours, no costs | BTC **21.84%/year, SR 11.47**; funding contributes 21.3 of the 21.9 points; the last subperiod falls to **7.63%/year** |
| He, Manela, Ross & von Wachter, *Fundamentals of Perpetual Futures* (arXiv 2212.06888) | Binance 2020-2024, with costs | Always-On Carry: BTC **SR 2.24, 10.18%/yr, DD −5.33%**; BNB **SR −0.66**. The threshold variant: **SR 3.35, 12.96%/year** |
| Schmeling, Schrimpf & Todorov, *Crypto Carry*, BIS WP 1087 (rev. 2025) | BTC/ETH, CME + offshore | Average carry **>10%/year, up to 60%**; high carry **predicts crashes**; This is explained by the shortage of arbitrage capital and margin frictions |
| Fluxy, *Perp Funding Almanac* (2026) | Suma de liquidaciones Binance BTC | 2021 **+30,6 %**, 2022 +4,2 %, 2023 +7,9 %, 2024 +12,0 %, 2025 **+5,1 %**, ene-ago 2026 **+1,7 %** |
| Amberdata (Oct-2025) | Basis for 30 days | Low **1.17%**, bounce to 4.46%, **below 5% breakeven** |
| CFTC COT (dic-2024 → nov-2026) | CME BTC, leveraged funds | Short bruto **26.850 → 7.705 contratos (−89 %)**; el trade se ha desmontado |

**What this says about the lab:** the two-digit Sharpes that are circulating are
from 2020-2022, without costs and without margin. Net and in 2025-2026, the carry of majors
paga lo que un T-bill. Que H2 (carry BTC) diera +2,35 % anual con 4 episodios y
H5 measuring 0.0301 R is not a laboratory failure: it is the level reported by the
literature when costs are subtracted.

## 2. The formula change on September 18, 2025 (the most important for our measure)

Binance changed the funding calculation to

```
F = [P + clamp(0,01 % − P, ±0,05 %)] / (8 / N)
```

with N the interval in hours. Official example: for a 4-hour contract,
`F = [P + clamp(...)] / 2`. Before that change, a 4-hour contract printed the
full premium every 4 hours; then print half. Direct consequence: **the
daily cash (sum of rates) is the only interval-invariant measure**, and the
equivalent to 8 h is obtained by multiplying the rate by `8/N` **only if that
`/N` is no longer applied** — which is exactly what the new formula does.

Along with that, the chronology that explains the series: October 12, 2023 perpetual fifteen
they go to 4 hours; May 2, 2025 a settlement that touches the cap changes the contract to **1 hour**;
1-Sep-2025 returns to 4 hours after 36 cycles with |funding| ≤ 0.002%; 18-Sep-2025
formula above.

**Lo que esto dice del laboratorio:**

1. The plan convention (daily cash) is not a preference: it is the only one that
   survives the formula change. Our `rate8h = rate × 8/intervalo` is
   correct as *equivalent rate* but **doubles** the cash when added per day.
2. The 2026 dispersion burst (**30.25 bp/day**, 309 bp per window) **no
   It is an interval artifact**: after Sep-2025 the daily cash is already
   interval invariant by construction, and still rose 3×.
3. The peak of 2025-2026 coincides with the dismantling of the institutional basis
   (−89% shorts on CME): is the residual premium of a trade that is closed, not
   a new and stable regime.

## 3. H8 is not an outlier: it is what the literature finds

The toughest study on funding arbitration between venues (MDPI *Mathematics*
14(2):346, 2026) uses 35.7 M observations per minute, 749 symbols and 26
exchanges: **17 % de las observaciones superan 20 pb** de spread (≈219 %
annualized), but when simulating portfolios of 10,000 USD per leg with costs
Realistically, **8 out of 20 are profitable, the average P&L is +22 USD and the average Sharpe
−7.40**; 95% of opportunities are reversed and the round trip cost in
Illiquid pairs (~220 USD) take 3.7 days of funding to pay off.

Nuestro H8: +0,32 %, PF 10,46, 17 episodios, 0,0094 R. Misma forma: la
The opportunity exists, the sample and the cost make it unexecutable.

## 4. The concentration that matters is that of the price leg

Hyperliquid analysis (preprint 2026) documents that **BTC/ETH/SOL are trading
near 0% annualized as small caps and memecoins show premiums
from +6% to +35%**, and that the funding clamp is tied 96.8% of
hours in AAVE versus 6.4% in BTC. The premium, per notional unit, lives
in small names; per drop down dollar, it only exists by diversifying
docenas.

Our measurement (`scripts/carry_concentration.py`, 95 weeks of 2025-2026):

- the biggest name contributes **24.8%** of the differential, the top-3 the **47.3%**,
  the top-5 **61.6%**; **9 names** are needed for 80%; no week
  with a single name above 50%.
- capacity: **2.26 M USD** gross at 1% of median volume per position.

**What this says:** The carry of the long leg is reasonably distributed. It
What concentrates the P&L of H5 is not the funding, it is the **price leg** (H5 is
long of one quintile and short of another, not delta-neutral). That reframes the
file: The family that failed by top-5 failed by cross-beta, not carry.

## 5. Where the real money is (and why it's not a sign)

The full Hyperliquid record (729,540 wallets, 15 months, AFT 2026):

| Grupo | P&L neto | Comisiones |
|---|---:|---:|
| Algorithmic market makers | **+208 M USD** | 50M (0.16 bp) |
| Algorithmic takers | ≈ 0 | 55M (2.17 bp) |
| Retail | **−1.110 M USD** | **725 M (2,99 pb)** |

Retail loses by demanding immediacy, crossing the spread and paying the tier of
more expensive commissions**, not for information. In options, the best documented net
(Anchorage, 37,000 backtests on Deribit, with 1 slippage point) is a
Covered call at 20 delta and 30 days: **+5.5% net** in the last year, **−0.5% in
the complete cycle 2021-2026**, with profit factor 1.00. Ethena, the best
natural experiment on a scale basis, went from **37.7% APY in March 2024 to
6,5 % en 2025 y 4,0 % en el primer trimestre de 2026**.

**What this says, without embellishment:** in 2026 the money of the strategies
market-neutral is not a sign of funding than a $25,000 lab
can capture. It is in market making (where the advantage is the commission tier
and latency) and in selling volatility with filters (where the net of the cycle is
zero). A funding edge of 40 bp per week on 25,000 USD is 100 USD per
week before costs: it is not a business, it is an exercise.

## 6. What statistical practice requires and the laboratory can already do

- **Potencia primero**: `n ≈ (z_α + z_β)² / SR²`. Con α = 5 % y potencia 80 %,
  detecting an annual SR of 0.5 requires **31 years**; 1.0, about 8 years. That's why H2
  (4 episodes) and H8 (17) were not measurable: it was not a result, it was a design
  inviable. Implementado en `scripts/power_gate.py`.
- **DSR with the honest denominator**: the number of trials is the data that almost
  It is never published and the one who decides the borderline cases (H5 raw, DSR 0.54).
  Implementado en `scripts/lab_ledger.py` con cadena de hash.
- **Baseline null due to permutation**: the pairing must be shuffled
  signal-market, **not** the series of returns of the strategy (the Sharpe is
  order invariant: that null is degenerate). Implemented in
  `scripts/validation_suite.py`; on H10 the observed dispersion remains in the
  **percentil 100** de 50 permutaciones (p = 0,0196).
- **PBO**: 0.5 is the null baseline, not a pass. Our 0.4087 grid
  SMA is read as "no evidence of overfitting", not "okay".

## 7. Data that would be needed for a new family

| Signal | Free font | From |
|---|---|---|
| Imbalance / depth L2 | Bybit (public file), OKX | 2023-01 / 2023-03 |
| CVD/taker aggression | Binance Vision `aggTrades` | 2017-08 |
| Volatility surface, skew, DVOL | Public deribit | 2021 (DVOL) |
| Funding cross-venue horario | Hyperliquid `fundingHistory` | 2023-05 |
| Trades y OI de un venue nuevo | Lighter (AWS Open Data, parquet) | 2025-01 |
| Liquidations with history | **nothing free** (CoinGlass 35 USD/month at 4 hours+) | — |

Look-ahead notice in each one: Hyperliquid funding is scheduled and charged
at closing time (for signal you have to use *predicted funding*); the trades
Deribit's Block RFQs are inserted retroactively; liquidation aggregates
They are a minimum, not a total.

## 8. What changes for the laboratory

1. **Nothing from the verdict.** Ten families archived, none deployable. The
   literatura no ofrece ninguna que hayamos medido mal.
2. **The cash convention is reinforced**: the formula change on September 18, 2025
   hace obligatoria, no preferible.
3. **H5 is reframed**: it failed because of the price leg, not because of the carry; the carry
   estaba repartido en 9 nombres.
4. **The door to carry majors is closed for an external reason**: it is a trade
   which has been compressed to T-bill and is being disassembled.
5. **If it ever reopens**, the only three addresses with free data and
   mecanismo plausible son microestructura (L2/CVD), volatilidad (Deribit) y
   cross-venue with schedule funding — and all three need the power gate
   before playing a backtest.

## Fuentes

- Zetlin-Jones, *The Crypto Carry Trade* — andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf
- He, Manela, Ross & von Wachter, *Fundamentals of Perpetual Futures* — arxiv.org/html/2212.06888v7
- Schmeling, Schrimpf & Todorov, *Crypto Carry*, BIS WP 1087 — bis.org/publ/work1087.htm
- Chi, *J. Futures Markets* (2023) — onlinelibrary.wiley.com/doi/full/10.1002/fut.22425
- Fluxy, *Perp Funding Almanac 2020-2026* — fluxy.io/blog/perp-funding-almanac-2020-2026
- Amberdata, basis y breakeven — blog.amberdata.io/the-etf-exodus-decoded-basis-arbitrage-not-capitulation
- COT de CME y desmontaje del basis — hedgeco.net/news/11/2026/... ; howdoescryptowork.com/articles/the-crypto-basis-trade
- MDPI *Mathematics* 14(2):346 (2026), funding cross-venue — mdpi.com/2227-7390/14/2/346
- Jia, Moallemi et al., AFT 2026, Hyperliquid — drops.dagstuhl.de/.../LIPIcs.AFT.2026.36.pdf
- Anchorage, covered calls — anchorage.com/insights/synthetic-yield-on-bitcoin...
- Binance, interval and formula announcements — binance.com/en/support/announcement/detail/c00588a7e8504b3eb28d02a2da00530b (Sep 18, 2025); .../98d6b24d3e5c4f84a8ed04087997d8d0 (Oct 12, 2023); .../3243c81a35bd4f0c86a37315c3dc96cc (May 2, 2025)
- Bailey & López de Prado, PSR and DSR — davidhbailey.com/dhbpapers/sharpe-frontier.pdf ; .../deflated-sharpe.pdf
- Bailey, Borwein, López de Prado & Zhu, PBO — davidhbailey.com/dhbpapers/backtest-prob.pdf
- Aronson, *Monte-Carlo Evaluation of Trading Systems* — evidencebasedta.com/montedoc12.15.06.pdf
- Fuentes de datos — bybit.com/derivatives/en/history-data ; github.com/binance/binance-public-data ; docs.deribit.com ; hyperliquid.gitbook.io/hyperliquid-docs/historical-data ; docs.lighter.xyz
