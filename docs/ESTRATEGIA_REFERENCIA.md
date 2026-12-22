# Reference strategy (unvalidated)

`server/strategy/reference.py` exists to test the infrastructure, not to
earn money. It is a crossing of moving averages with stops based on ATR, the
simplest construction that produces deterministic signals with phases, metrics,
zones and markers.

**Not a market advantage.** It has not passed any validation gate. It must not
be promoted to LIVE.

## Rules

| Parameter | Default | What does it do |
|---|---:|---|
| `fast` | 9 | Fast average period |
| `slow` | 21 | Slow average period (must be greater than `fast`) |
| `atr_period` | 14 | ATR period |
| `stop_atr` | 1.5 | Stop on ATR multiples |
| `rr` | 1.5 | Target in risk multiples |

- **Entry:** bullish cross of `SMA(fast)` over `SMA(slow)` → long; down → short.
- **Stop:** `close ∓ stop_atr × ATR`.
- **Target:** `close ± rr × stop distance`.
- **One input per signal**, identified by `session + address + instant`.
- **Filters:** none. No trend filter, no volatility filter, no
  time filter beyond the risk window.

## Phases exposed to the panel

| Phase | Meaning |
|---|---|
| `warmup` | Candles missing to calculate slow average and ATR |
| `bias` | Current relationship between fast and slow average |
| `trigger` | Cross detected in the last closed candle |

## Measured result

Simulation of **180 synthetic sessions** × 390 candles (70,200 ticks), one unit
per trade according to the risk dimension:

| Metric | Value |
|---|---:|
| Trades | 540 |
| Winners / losers | 212 / 328 |
| Win rate | 39.3 % |
| Profit Factor | 0.34 |
| Expectancy | −0.58 R |
| Net P&L | −4,868.11 USD |
| Fees | 3,348.00 USD |
| Maximum Drawdown | $4,877.45 |
| Worst losing streak | 18 |
| 80% bootstrap CI (lower) | −0.635 R |
| P&L without top 5 | −5,060.86 USD |
| Average duration | 9.8 min |

Origin: `reports/backtest/simulation-180d.json` (deterministic: repeat the
command produces the same file).

Breakdown: longs 285 ops / −2,453.17 USD; shorts 255 ops / −2,414.95 USD. All
five weekdays lose, between −716 and −1,349 USD. No slice holds the result:
there is no result to hold.

Honest read: on a synthetic random walk, a moving-average cross pays fees and
leaves you with no edge. 69% of the loss is costs. Also, the limit of three
daily trades is reached every day, so the sample is cut by risk, not by signal.

## Automatic verdict

`GET /api/validation` and `server.simulation` closure evaluate the gates
measurable with the available data:

| Gate | State | Detail |
|---|---|---|
| G4 sample | Pass | 540 ops, 285 longs / 255 shorts |
| G5 edge | Fail | PF 0.34 < 1.25; expectancy −0.58 R < +0.10 R |
| G6 risk | Failure | DD 4,877.45 = 19.5% > 2%; streak 18 > 8 |
| G9/G10 concentration | Failure | P&L without top 5 −5,060.86 < 0 |
| G11 significance | Fail | 80% CI lower −0.635 R |
| G13 ambiguous bars | Pass | 0 % |
| G1/G3/G14, G8, G2, H1–H5 | Not measurable | Requires real data, doubled costs, a golden test and a holdout |

**Verdict: REJECTED.** The system rejects its own example strategy.
That's the protocol working.

## Why this result is useful

1. The engine truly runs, sizes, fills, brackets and persists.
2. Statistics are real and auditable, not mockups.
3. The system **rejects** the strategy with the protocol criteria
   (PF < 1.25, expectancy < +0.10 R, high drawdown). That's the system
   working, not failing.

## What would it take for it to count?

- Real data, not synthetic.
- Reconciliation of costs against actual fills.
- Gates G1–G14 green and the holdout run once.
- An explicit economic hypothesis, not a crossing of averages.

None of those four things are done.
