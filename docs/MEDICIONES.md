# Out-of-sample measurements

Each row comes from a backtest with `--split 2024-01-01` on Binance data and from
the promotion gate (`python -m server.promotion`). All are saved
measurements, including those that lose: if an idea is discarded, the number remains
who discarded it.

Reading rule: **no configuration is promoted** until meeting, at the same time,
Out-of-sample PF > 1 with 100+ operations, weighted cost < 0.25 R
(total fees / total risk), PF > 1 with duplicate cost, PBO ≤ 0.2 and
DSR ≥ 0.95 in its cycle. PBO and DSR come out of `config/gates.json`, the same
file that the strategy engine reads.

The operating profile also applies `risk.max_cost_r = 0.25`: a signal whose round-trip
cost (commission + spread) eats more than a quarter of the risk is not
opened, even though the backtest would have deemed it good.

The 1h and 1d rows were measured with the **nominal cost** of that time
(fees / operations / budget), not with the real risk weighted one that
apply the gate today. The nominal underestimates the cost when the real stop is more
narrower than the budget: 0.052 R nominal is not comparable with the 0.4635 R
weighted paper profile. The conclusions from this cost table are
historical; for a current verdict you have to re-measure with `--split`.

## 1 h · BTC

| strategy | config | IS ops | IS PF | OOS ops | OOS PF | OOS exp. | nominal cost |
|---|---|---|---|---|---|---|---|
| donchian | ch40 · sa1.5 · rr2.0 (the one that operates) | 694 | 0.666 | 521 | 0.979 | −0.012 R | 0.025 R |
| donchian | ch20 · sa2.5 · rr1.5 | 675 | 0.701 | 508 | 1.014 | +0.018 R | 0.052 R |
| donchian | ch20 · sa1.5 · rr2.5 | 880 | 0.634 | 567 | 0.996 | +0.008 R | 0.057 R |
| donchian | ch20 · sa1.5 · rr1.5 | 973 | 0.509 | 377 | 0.941 | −0.026 R | 0.056 R |
| cross + tide | fast9 · slow21 · tide100 | 672 | 0.531 | 406 | 0.859 | −0.099 R | — |
| cross + tide | fast9 · slow21 · tide200 | 684 | 0.619 | 493 | 0.860 | −0.094 R | — |
| channel + trend | ch20 · tide200 | 761 | 0.620 | 554 | 0.969 | −0.019 R | — |
| channel + trend | ch40 · tide200 | 605 | 0.671 | 464 | 0.990 | +0.001 R | — |
| fade | p20 · s2.0 · sa1.5 | 1255 | 0.411 | 176 | 0.706 | −0.118 R | — |
| fade | p20 · s2.5 · sa1.5 | 1126 | 0.435 | 180 | 0.586 | −0.222 R | — |

The best 1 h candidate (ch20 · sa2.5 · rr1.5) **is not promoted**. Output of the gate at that time, which measured the nominal cost:

```
oos_profit_factor             1.014          > 1.0  yes
oos_trades        508         >= 100  yes
cost_per_trade             0.052       < 0.25 R  yes
pf_doubled_cost          0.915          > 1.0  NO
cycle_pbo                   0.976         <= 0.2  NO
```

## 1 d · BTC

| config | IS ops | IS PF | OOS ops | OOS PF | OOS exp. | nominal cost |
|---|---|---|---|---|---|---|
| ch20 · sa1.5 · rr2.0 | 66 | 1.293 | 51 | 0.947 | −0.014 R | 0.030 R |
| ch40 · sa1.5 · rr2.0 | 52 | 1.141 | 36 | **1.134** | +0.069 R | 0.028 R |

The 1 d timeframe reduces the cost by half and the out-of-sample PF improves, but
**36 trades prove nothing** and the PBO for cycle 1d is 0.976. The gate
rejects it for sample, not for profitability: to gather 100 operations outside
sample on a 1 d timeframe would take more than ten years.

## 15 m · BTC · current cycle and profile candidate

The current cycle `CYCLE-BOT-15M` sweeps five variants of `fast` (4, 5, 7, 10 and
14) over the 15 m universe. Its current figures are:

- **PBO 0.782** for the selection on the five variants.
- **DSR 0.020** for the best variant of the cycle (`fast5`). The profile that operates
  is `fast7`, whose specific DSR is **0.0006**.
- **Stress 2x 0.827** for `fast5`; for `fast7` it is **0.7606**. None of the
  five variants survives doubled cost.

Source: `data/research/cycles/CYCLE-BOT-15M.json`. The PBO measures the universe; the
DSR and profile stress are measured on its fixed candidate, `fast7`.

### Cycle extended to 2026-11-24

On 2026-11-26 the cycle was repeated with `data/btc_5m.pkl` until 2026-11-24
(`CYCLE-BOT-15M-2026-11-24`). The PBO drops to **0.7262** and the DSR of the best
variant (`fast5`) rises to **0.0161**, but still far from 0.20/0.95; stress
2x of `fast5` is **0.8255**, WFA adds 501 OOS operations with PF **0.8581**
and the CPCV leaves **82.22%** of negative OOS paths. It doesn't change the verdict.
That cycle uses futures (`btc_5m.pkl`) and its `candidate` is `null`; should not
replace the active cycle without matching strategy and source.

The current `profiles/okx/config.json` profile is `reference v0.1.0` at 15m,
`fast7`/`slow21`, stop 10 ATR, `rr 1.0`, with
`config_hash 6a599496fbf3a324`. Its active evidence is
`data/research/promotion/profile-15m-2026-11-24.json`; it is not the old run
of 105 trades.

### Re-measurement of active evidence (2026-11-26)

The evidence used by the gate was regenerated with the new fingerprints, without
promoting anything. It was first measured with the complete execution model and
then the slippage by size was left at 0 (see below); this is the run
that remains active:

```
python -m server.backtest --dataset data/BTC_15m_2025_20261124.csv \
    --config profiles/okx/config.json --split 2026-01-01 --gates \
    --out data/research/promotion/profile-15m-2026-11-24.json
```

- `research_hash 27cfe57836921488`, `profile_hash 01c86ce397b02642`,
  `config_hash bfebe1755b9d51a1`.
- 241 total trades, PF 1.024; **109 OOS, PF 1.053, expectancy +0.0347 R,
  P&L +163.70, DD 440.66 and cost R0.047**. The figures are the same as with
  `slippage_ticks_per_100_units = 0.25`: to 1 unit the term added 0.0025
  ticks (0.000025 USD), below the fill precision. PF OOS drops
  compared to 1,068, but that drop is not attributable to the size term: with 0
  and with 0.25 the same figure comes out. The November block already documented (10
  operations, PF 0.365) remains the recorded explanation for the previous
  deterioration; this change does not add a new cause.
- The gate no longer rejects by format (`config_evidence` stops rejecting
  fail) and remains **REJECTED** for performance: PF with cost ×2 0.7606, PBO
  0.782 and DSR 0.0006. Mode `reduce` and factor 0.25 are unchanged.
- Zero rejections by `max_trades_reached` and zero operations stopped by
  units.

The active artifact (`profile-15m-2026-11-24.json`) was overwritten with this
run; the version before this re-measurement remained in
`.build/evidence-backup/profile-15m-2026-11-24.pre-slippage0.json`, and the one from the
previous re-measurement, in
`.build/evidence-backup/profile-15m-2026-11-24.pre-remesa.json`.

### Execution model: fees, spread, slippage by size and funding

The paper profile charges `commission_per_unit_side = 0.049` per side (taker),
`half_spread_bps = 0.07` and a **1 tick base** slippage, capped at 5 ticks.
The component by size (`slippage_ticks_per_100_units`) is at **0**: there is no
OKX spot historical depth in repo — public API only serves book
live and OKX historical L2 is for VIP and futures/perpetuals—so 0.25
ticks/100 u was an uncalibrated assumption. For 1 unit it added 0.0025 ticks
(0.000025 USD), below the fill precision. It will be activated only when
there is a calibration artifact with tbbo/mbp-1 and sizes comparable to those
from the bot; until then, 0. The book impact (`impact_model`) remains at
`none`: Without measured depth, inventing a curve would be false precision.

Perpetual funding is already modeled (`funding_rate_bps_8h`, positive = the length
pays) at each border of 8 h UTC. The active profile is **spot**, so
`funding = "none"` and rate 0: funding is not charged when the instrument does not
have it. When a perpetual is measured, it is activated without touching the rest. The assumptions
are in the research hash: changing any requires re-measuring, not
re-interpret.

### Historical: 105 / 1.308 / 0.049 is not evidence of the current profile

The following table is historical. leaves
`data/research/promotion/reference-15m-paper-regime-rr10-stop10.json`, measured
with the hash **`5b125857cfeb46f2`**, not with the current profile
(**`6a599496fbf3a324`**). The gate evaluates
`config_evidence` and rejects it for that hash: **105 operations,
PF 1.308 and cost 0.049 R are not valid to justify the current profile** and are not
They are used to promote it. Nor are they the active evidence of the panel.

That old run used `config/okx-15m-paper-regime.json`, not
`profiles/okx/config.json`:

| run | ops | win rate | PF | expectancy | net P&L | gross P&L | fees | DD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| full, 1× cost | 233 | 56.7% | 1.204 | +0.092 R | +5,327.74 | +7,693.36 | 2,365.62 | 3,755.53 |
| out of sample | 105 | — | 1.308 | +0.132 R | — | — | — | — |
| out of sample, cost ×2 | 105 | — | 1.184 | — | — | — | — | — |

The histogram of results of those 233 operations explains why the cut did not
enough: they fall in two bars, 132 near +0.95 R and 101 near −1.03 R. It is a
bet 1:1 with a 56.7% success rate when the tie is 52.6% (cost
including); with 233 throws the difference is z ≈ 1.4, and the IC80 of the expectation
(0.007 R) is close to zero. **Indistinguishable from noise.**

It was reproduced with the engine of that time:

```
python -m server.backtest --dataset data/BTC_15m_2025.csv \
    --config config/okx-15m-paper-regime.json --split 2026-01-01 \
    --out data/research/promotion/reference-15m-paper-regime-rr10-stop10.json
```

That selection cycle could only be measured in its own frame when `bars_for`
learned to resample to 15m (pandas 3 removed the minutes alias); not before
existed. Its PBO 0.441 corresponds to a previous regeneration of the cycle, not to the
0.782 that rules today.

The active evidence of the profile (`profile-15m-2026-11-24.json`) is also not
promoted: has 109 OOS operations, PF 1.053 and cost 0.047 R (re-measured on
2026-11-26). It already exceeds
minimum sample of 100, but still rejected by the PBO 0.782, the DSR 0.0006 and
stress 0.7606. The profile uses
`"mode": "reduce"` with `"size_factor": 0.25`, not `"mode": "block"`; the bot runs
in paper with reduced risk.

### Cap of 4 daily trades: does not trim the sample

`config/okx-validation.json` and the paper profile set `max_trades_per_day = 4`.
The 15 m run with that validation profile gives **109 OOS operations and
no rejection `max_trades_reached`** on `diagnostics.rejections`: no signal
was left out by the daily limit, so the limit did not truncate the sample or
explains its size. Increasing it does not add operations either - with 8 a day the
same 109—and lowering it would only cut days that do not exist today. whoever wants
moving this number should bring a run showing rejections for that code;
today there are none.

Be careful with the name: `trades_at_cap: 0`/`cap_rate: 0.0` **do not** measure the stop
daily, but the operations whose size touched `max_units_per_trade` (300
units). The reference artifact
(`data/research/promotion/profile-15m-2025-2026-years.json`, `config_hash
6a599496fbf3a324`, on `data/BTC_15m_2025.csv`) also leaves them at 0, but that
talks about the size cap. The daily limit is reported as
`trades_blocked_by_daily_cap` and its computation is tested with synthetic rejections,
without depending on `data/`.

The fall of the PF OOS from **1.18198 to 1.06750** is explained by the 10 trades
closed in November: 3 winners and 7 losers, PF **0.3651**, expectancy
**−0.4578 R**, P&L **−276.23** and local DD **277.49**. OOS maximum DD does not change
(**440,16**): The new block dilutes the PF, it does not worsen the drawdown. Detail:
`data/validation/profile-15m-2026-11-nov-trades.json`.

Promotion gate fails stress, PBO and DSR. They also fail in the OOS block
G5, G9/G10 and G11. The G6 that appears in the `gates` of the artifact is from the full
run (DD 947.26), not from OOS (DD 440.16).

## The minimum stop, measured in 1 m

`risk.min_stop_ticks` rejects a signal whose stop is closer than N ticks to
the input (0 = off, the default value). On the 1 m candles, with
15,000 ticks (150 $ with a 0.01 tick):

| run | ops | win rate | PF | net P&L | gross P&L | fees | worst streak |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 m base | 5,149 | 42.2% | 0.476 | −144,328.79 | +7,051.81 | 151,380.60 | 27 |
| 1 m with minimum 15,000 ticks | 4,769 | 45.5% | 0.512 | −139,734.55 | +474.05 | 140,208.60 | 11 |

The filter removes the signals with the closest stop, which is exactly what the noise
sweeps, and improves PF and streak. But **the cost is still the strategy**: the
commissions (151,381 and 140,209) eat up a gross that was positive. In 1 m there is no
edge that pays to operate; the brake remains as a parameter, not as a rescue.
## What the numbers together say

- Cost is not the main killer: lowering it from 0.05 R to 0.03 R does not change the
  conclusion.
- No proven price signal family wins out of sample with enough
  sample.
- Touching parameters on the same signals only produces candidates that die
  by doubling the cost or looking at your PBO.

The next idea would have to be another signal source, not another grid.

## The configuration that operates, measured

`profiles/okx/config.json` operates `reference v0.1.0` with **15 m candles**: the
OKX feed arrives in 1 m (`bar=1m`) and the engine groups it before evaluating
(`strategy.timeframe`). The profile **is not promoted**: its active evidence
has 109 OOS operations, PF 1.053 and cost 0.047 R (re-measured on 2026-11-26
with the current execution model). It passes the minimum sample
of 100, but the PBO 0.782, the DSR 0.0006 and the stress 0.7606 fail. That is why it uses
`"mode": "reduce"` with `"size_factor": 0.25` and the bot runs on paper with
reduced risk; it is not in `"mode": "block"`. Measurement with the previous
1-minute profile:

| dataset | IS ops | IS PF | OOS ops | OOS PF | cost |
|---|---|---|---|---|---|
| BTC 1 m 2025-01..2026-10, cut 2026-01-01 | 234 | 0.447 | 0 | — | 0.038 R |
| the same with cost ×2 | 139 | 0.219 | 0 | — | 0.073 R |

```
python -m server.backtest --dataset data/BTC_1m_2025.csv   --config profiles/okx/config.json --split 2026-01-01   --out data/research/promotion/reference-1m-1x.json
```

There are no out-of-sample operations because **it does not arrive**: the hard brake of
drawdown (5% × 2 = 10%) is triggered within the sample and, by no longer opening
operations, equity cannot be recovered. There are 51,858 rejections left
`max_drawdown_reached` and the run ends there. In 1 hour the config is not either
evaluable: cap `max_stop_ticks 40000` ($400 fixed, does not scale with
price) rejects 3,108 signals and leaves 1 operation out of sample.

Conclusion of that run: in 1 m the config lost 0.404 R per operation and
the hard drawdown brake needed to be reset by hand with
`python -m server.equity --profile profiles/okx --reset-peak` (with backup and
event), or the bot would freeze forever as soon as you touched it. The current
profile attacks the two causes another way: `max_stop_ticks` at 400,000 (four thousand
dollars, which already scales with the price), `min_stop_ticks` to 0 and `soft_brakes: true`,
which cuts the size when touching the drawdown (100% → 25% → double hard stop)
instead of closing the gate after the first loss.

## 2025 complete OKX profile, with commission charged once

The previous measurements in this paper have two method flaws: the
OKX profile paid the stock commission twice per side (~10.6 bps instead of
~5.6, see ADR 0.16) and the runs did not record the interval or overrides,
so they could not be repeated. This table was measured with the corrected cost and leaves
written records.

Profile `profiles/okx/config.json`, Binance Vision candles 2025-01 → 2025-12,
IS/OOS cut 2025-07-01 and `strategy.timeframe` set in the overrides. Run
with workflow `backtest` on Nov 25, 2026 on commit `de56339b`.

| frame | ops | PF | gross | fees | net | DD | cost | IS ops | IS PF | OOS ops | OOS PF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 m | 927 | 0.826 | +418.17 | 2,547.16 | −2,128.98 | 2,477.62 | 0.121 R | 490 | 0.867 | 437 | 0.724 |
| 15 m | 132 | 1.030 | +361.84 | 254.22 | +107.61 | 947.26 | 0.037 R | 67 | 0.786 | 65 | 1.451 |
| 1 h | 41 | 0.612 | −527.70 | 84.42 | −612.12 | 616.13 | 0.039 R | 19 | 0.691 | 22 | 0.544 |

Data identity (report `dataset_id`): 1 m
`4fbd7c9349d2e93f…`, 15 m `8b5808d2a4364da9…`, 1 h `46a740f54f7d8497…`.
Rows: 525,600, 35,040 and 8,760; 365 sessions in all three cases.

The commission is already charged once: a unit pays 0.0496 USD upon entry (0.049 of
commission plus half spread), 5.6 bp on a notional of 88,300 USD per unit.
Before it paid 0.0941 USD, 10.6 bp.

**What do these rows say?**

- In 1 m the commissions (2,547) multiply the gross (418) by six. No
  infrastructure arrangement changes the sign: that framework does not pay the toll.
- In 15 m the net is positive and the out of sample too, but it is 65
  out-of-sample operations with an in-sample PF of 0.786. It is a
  run, not a candidate: the PBO of your cycle and the duplicate cost are missing.
- In 1 hour the sample (41 operations) does not allow us to conclude anything. The PF 0.612
  describes this run.
- **No row is comparable to the ones above.** Those did not register
  overrides and the engine changed since then (cost cap per operation,
  risk budget reapplied to actual fill). The fact that the 1 h PF goes from
  1.183 to 0.612 does not measure the effect of the commission: it measures two different
  configurations.

## Round 52: saved statistics response

`GET /api/stats` used to rebuild the whole aggregate on every read. The engine
already kept the same aggregate for the snapshot and cleared it when a paper
trade closed or the history was reset. The endpoint now reads that cache and
adds the intraday marks.

Method: 2,000 synthetic `TradeRecord` rows, five minutes apart, session clock
`America/New_York`, five runs of `aggregate` and 2,000 copies of the cached
response on the same machine. The numbers are wall time, not a profiler
estimate.

| path | median | note |
|---|---:|---|
| rebuild the aggregate | 4,000.3 ms | first read, or first read after a close |
| cached response | 0.0006 ms | every later read until a close |
| first build with a bootstrap per grid cell | 29,248.5 ms | 7.3x slower; fixed before shipping |

The grid added 167 occupied weekday-hour cells in this record. A breakdown row
is read for its count, win rate and net result, so it no longer runs the
10,000-resample bootstrap. The whole record still runs it once, because the
CI80 floor and the gates use that number.

The cache is not a freshness promise: a close calls `invalidate_stats()`, and
the next read rebuilds. A test writes a trade straight to the store, bypasses a
close, and must call `invalidate_stats()` itself; the API test proves the
handler does not rebuild when the cache is warm.
