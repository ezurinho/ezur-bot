# SMA 15m family file

**Date:** 2026-11-27
**Verdict:** The SMA 15m family is filed as “no advantage”. The full
canonical cycle over 6.8 years of BTC spot repeats the 2025 window rejection,
and none of the five variants pass the gates. The holdout continues
sealed and not opened.

## What was executed

| Field | Value |
|---|---|
| Cycle | `CYCLE-BOT-15M-CANONICAL-FULL` (`method_version` 1.2.0) |
| Strategy | `reference@0.1.0`: SMA 7/21, stop 10 ATR, target 1 R, no time stop |
| Candidate | `15m_7_21_a10_ref7` |
| Dataset | `data/btc_5m_spot_canonical.pkl`: 718,386 5m candles, 2020-01-01/2026-10-31, sha256 `90d33bd1cfb25d2a38e0d499501963eca93b7e06a835df078664d58a9a9d889b` |
| Limits and costs | `profiles/okx/config.json` (paper, risk 0.25%, drawdown brake 2.5%) |
| Universe | five pre-registered SMA variants |
| Stress | re-execution with costs ×2 |
| Coverage | 6.81 years; 958 days with operations |
| Execution | 2026-11-27T05:28:02Z; 26 min 41 sec |
| Artifact | `data/research/cycles/CYCLE-BOT-15M-CANONICAL-FULL.json`, sha256 `1ed9f3fa8a1204fb22bd879f61921bc2bf2844d6754e054cd2d01d42a752f48a` |
| Trial ledger | `data/research/cycles/CYCLE-BOT-15M-CANONICAL-FULL.trials.jsonl`, sha256 `8a8f10bbeca66de88c06e00060fc85a39b97eecf4546c95da12e8b8e569af5c8` |

```
python -m server.selection --cycle CYCLE-BOT-15M-CANONICAL-FULL \
  --spec-dir data/specs_canonical --all-specs \
  --dataset data/btc_5m_spot_canonical.pkl \
  --config profiles/okx/config.json \
  --blocks 10 --folds 5 --stress-multiplier 2.0 --random-iterations 50
```

Trial ledger reconstruction recalculates PBO 0.4087 and DSR 0.0912
from the daily series and coincides with the artifact (`matches: true`).

## Result by variant

| Variant | Operations | PF | Expectancy | PF ×2 | Does it survive? | Days with operations |
|---|---:|---:|---:|---:|---|---:|
| 15m_5_21_a10_ref5 | 638 | 0,9071 | +0,0039 R | 0,8287 | no | 595 |
| 15m_9_21_a10_ref9 | 645 | 0,9754 | +0,0373 R | 0,9039 | no | 595 |
| **15m_7_21_a10_ref7** (canonical) | **604** | **0.9763** | **+0.0252 R** | **0.5425** | **no** | 556 |
| 15m_7_34_a10_ref34 | 274 | 0,7112 | −0,1151 R | 0,7057 | no | 253 |
| 15m_7_55_a10_ref55 | 442 | 0,8343 | −0,0556 R | 0,7545 | no | 426 |

No variant reaches PF 1.00 after costs and none can withstand stress
of costs ×2. The best PF is the canonical one, and even then it is below 1.

## Hard gates

| Gate | Threshold | Result | Verdict |
|---|---:|---:|---|
| Trades | ≥ 80 | 604 | pass |
| PF | ≥ 1,25 | 0,9763 | fail |
| Expectancy | ≥ +0,10 R | +0,0252 R | fail |
| PBO | ≤ 0.20 | 0.4087 (252 partitions, 95-day blocks) | fails |
| DSR | ≥ 0,95 | 0,0912 (annual Sharpe −0.1557) | fail |
| Stress ×2 | PF > 1.00 | 0.5425 | fails |
| CPCV | > 50% positive paths | 40.0% (60% negative, 45 paths) | fail |
| WFA OOS | PF > 1.10 | 1.0460 (495 OOS trades, minimum 51 per fold) | fails |
| Random Entries | p < 0.05 | not measurable | limitation |
| MinBTL | — | not calculable with negative Sharpe | — |

In the WFA the procedure chooses `15m_9_21_a10_ref9` in the five folds, with PF
OOS per fold of 1.205, 0.8373, 0.9452, 0.9641 and 1.2549. The aggregate 1.0460
It is below the 1.10 gate threshold. The random entry benchmark could not
be run (`one iteration could not place 604 operations`), so that
gate remains unmeasured; the verdict does not change because the others fail.

## 2025 vs. the full history

| Metric | Window 2025 | 6.8 years |
|---|---:|---:|
| Trades | 134 | 604 |
| PF | 1,0016 | 0,9763 |
| Expectancy | +0,0410 R | +0,0252 R |
| Stress ×2 (PF) | 0.9298 | 0.5425 |
| PBO | 0,631 | 0,4087 |
| DSR | 0,1681 | 0,0912 |
| WFA OOS (PF) | 0,8863 | 1,0460 |
| Negative CPCV | 66.67% | 60.0% |

The only year that seemed to tie (PF 1.0016) was noise from a window: with
2020-2024 and 2026 within, the PF falls below 1 and the cost stress drops to
0.54. PBO improves from 0.631 to 0.409, but still twice the 0.20 ceiling;
the DSR drops from 0.168 to 0.091. More data does not rescue the signal: it confirms it as
non-existent after friction.

## Drawdown brake in two variants

`15m_7_34_a10_ref34` and `15m_7_55_a10_ref55` stop operating on 2023-10-01 and
2025-02-21. It is not a data gap: both reach a closed drawdown of
3.78% and 3.79% on capital, just the profile stopping threshold
(2.5% × 1.5 = 3.75%), and the brake does not reset because, without position, the
drawdown does not return below threshold. Their series end there and the artifact
treats them with zero return since then; that is why their metrics do not cover the
6.8 years.

The canonical variant 7/21 and variants 5/21 and 9/21 do operate until 2026-10.
The verdict is based on the canonical, which has the complete sample, and on which
no variant survives stress. Changing the brake reset would alter the
risk rules and is not done in this cycle: it is recorded as
observed behavior, not as missing data.

## Run Note

The cycle was relaunched with the `server/db.py` fix (commit `f03f4e4`): pruning
of `equity_marks` went from materializing 5,000 ids per candle to cutting for the last
id inserted, keeping exactly the same 5,000 marks. The parity is
verified over the 2025 window: 134 trades, PF 1.0015857, expectancy
0.0409625 and PF stress 0.9297576, identical to the artifact
`CYCLE-BOT-15M-CANONICAL-2025`. The fix does not touch signals, costs or gates;
it just prevents each backtest from being O(candles × 5,000).

## Decision

1. The SMA 15m family is filed as “no edge.” No variant is promoted
   and no new parameters are added.

2. The holdout `income-lab-2027` (2026-12-01/2027-05-31) follows `sealed`, with
   `opened_by: null`. It is not downloaded or looked at.
3. The evidence is frozen in the two `data/research/cycles/` files
   with the hashes above.
4. The next hypothesis of the plan is H1 (4h BTC spot trend); this cycle does not
   run it.
