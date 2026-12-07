# Research: where we are compared to the rest

Date: 2026-11-23. Review: 2026-11-28. Method: GitHub metrics obtained in
live public API (stars, forks, latest push, license, open issues)
and technical evaluation of each project based on its documentation and its
architecture. What I couldn't verify is marked as such. No number of
This document is estimated by eye: those from GitHub are the ones returned by the API that
day and the totals are the weighted sum of the matrix.

The 2026-11-28 revision recalculates all totals with the stated weighting
(they did not fit before), compare your own notes with the code and correct
validation (9→8) and data (3→5). The marks by competitors' criteria are
those of the original review and were not re-audited; only its total was corrected.
Same day close returns validation to 9 when wiring holdout lock
in the runner and unify the measurement of G8/G2/G1/G3/G14 between CLI and API; the total
itself is recalculated with that note. No weight was changed.

## 1. What's out there (real data)

| Project | ★ | Forks | Last push | Language | License | Issues |
|---|---:|---:|---|---|---|---:|
| freqtrade/freqtrade | 57.171 | 11.802 | 2026-11-23 | Python | GPL-3.0 | 29 |
| nautechsystems/nautilus_trader | 31.751 | 4.338 | 2026-11-22 | Rust | LGPL-3.0 | 130 |
| mementum/backtrader | 23.783 | 5.330 | 2024-08-19 | Python | GPL-3.0 | 64 |
| QuantConnect/Lean | 22.659 | 5.444 | 2026-11-20 | C# | Apache-2.0 | 334 |
| hummingbot/hummingbot | 21.356 | 5.168 | 2026-11-20 | Python | Apache-2.0 | 217 |
| quantopian/zipline | 20.264 | 5.066 | 2024-02-13 | Python | Apache-2.0 | 368 |
| polakowo/vectorbt | 9.917 | 1.324 | 2026-11-11 | Python | NOASSERTION | 133 |
| kernc/backtesting.py | 9.281 | 1.594 | 2026-08-05 | Python | AGPL-3.0 | 114 |
| jesse-ai/jesse | 8.828 | 1.295 | 2026-11-17 | Python | MIT | 9 |
| Drakkar-Software/OctoBot | 6.973 | 1.330 | 2026-11-21 | Python | GPL-3.0 | 195 |
| Superalgos/Superalgos | 5.816 | 5.991 | 2026-11-14 | JavaScript | Apache-2.0 | 107 |
| robswc/tradingview-webhooks-bot | 782 | 210 | 2024-02-29 | Python | GPL-3.0 | 18 |
| **este repositorio** | — | — | — | Python + TS | — | — |

Stars are not quality: `backtrader` has 23,783 and has not committed for two years;
`hummingbot` has 21,356 and its backtester is practically nonexistent.

## 2. Rubric

Eight weighted criteria. The weighting is an explicit opinion, not a fact:
What breaks accounts (execution) and what produces false positives weighs more
(validation discipline).

| # | Criterion | Weight | What does it measure |
|---|---|---:|---|
| 1 | Live performance | 25% | Real connectors, orders, reconciliation, reconnection |
| 2 | Validation discipline | 20% | Anti-overfitting: gates, holdout, costs, determinism |
| 3 | Backtesting realista | 15 % | Modelo de fill, costes, barras ambiguas, sesiones |
| 4 | Risk management | 10% | Size by risk, daily limits, emergency |
| 5 | Interface and observability | 10% | UI, Chart, Live Status, Diagnostic |
| 6 | Extensibility and agnosticism | 10% | Add strategy/asset without touching the core |
| 7 | Documentation | 5% | Clarity, examples, honesty |
| 8 | Market data | 5% | Feeds, history, rolls, quality |

## 3. Notas por proyecto

**Freqtrade (7.0/10)** — The de facto standard in crypto. `ccxt` gives you 100+ exchanges,
real dry-run, FreqUI is a competent web UI, Telegram, Docker. Its weakness is
the statistical discipline: `hyperopt` optimizes in-sample with a known bias, and
*lookahead* analysis warns but does not prevent. Basic transaction risk
(fixed stake or size per balance), no native daily loss limit.

**NautilusTrader (7.0/10)** — The best technically built: Rust core,
event-driven, paridad backtest/live, nanosegundos, tipos de dominio serios. Cuesta
enter and does not comment on validation: it gives you the engine, not the method. No own UI.

**QuantConnect LEAN (7,7/10)** — Institucional: datos, `alpha streams`, risk
management integrado (`MaximumDrawdownPercentPerSecurity`, etc.), cloud. C#
heavy to iterate, and the user's code lives within your platform.

**Hummingbot (6.0/10)** — Top-notch execution and market making; almost backtesting
null. It is an execution tool, not a research tool.

**Jesse (6.4/10)** — Very clean backtest API, nice syntax, good
`optimize` with warnings. Crypto only, live limited to few exchanges, no
validation gates.

**Backtrader (4.6/10)** — Excellent and flexible backtest engine; dead since
2024, no credible live, no UI, no validation.

**Zipline (3.1/10)** — Intraday/daily stock history, ecosystem
Quantopian desaparecido, proyecto congelado.

**OctoBot (5.7/10)** — Very good web UI, many exchanges, but it is a product of
automation (DCA, grid) more than a research platform.

**VectorBT (4.2/10)** — Unbeatable for massive parameter sweeps; nothing of
live; invita al sobreajuste si no se pone disciplina encima.

**Backtesting.py (3,4/10)** — Simple y honesto, con advertencias contra optimizar;
no live, no risk, no UI.

**Superalgos (4.9/10)** — Striking visual designer, dubious statistical rigor,
crypto solamente.

**SaaS type 3Commas / Cryptohopper / Bitsgap (5.3/10)** — UI of 9, execution
decent with exchange keys, zero own research ability and zero
method audit.

**TradingView + Pine (4.3/10)** — The best chart on the market (10/10) and the worst
backtest of this list: repainting, idealized fills, no portfolio risk.

## 4. Matriz de puntuaciones

| Project | Live | Valid. | Backtest | Risk | UI | Extend. | Docs | Data | **Total** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| QuantConnect LEAN | 9 | 5 | 9 | 8 | 7 | 7 | 8 | 9 | **7,7** |
| NautilusTrader | 9 | 4 | 9 | 7 | 3 | 8 | 7 | 8 | **7,0** |
| Freqtrade | 9 | 4 | 7 | 5 | 8 | 8 | 9 | 6 | **7,0** |
| Jesse | 6 | 5 | 8 | 6 | 7 | 7 | 8 | 6 | **6,4** |
| **este repositorio** | **2** | **9** | **6** | **9** | **8** | **9** | **8** | **5** | **6,5** |
| Hummingbot | 10 | 2 | 2 | 7 | 4 | 9 | 8 | 8 | **6,0** |
| OctoBot | 8 | 2 | 4 | 5 | 9 | 6 | 7 | 6 | **5,7** |
| SaaS (3Commas & co.) | 9 | 1 | 3 | 6 | 9 | 2 | 7 | 6 | **5.3** |
| Superalgos | 6 | 2 | 4 | 4 | 8 | 6 | 6 | 5 | **4,9** |
| Backtrader | 3 | 3 | 8 | 4 | 2 | 8 | 8 | 5 | **4,6** |
| TradingView + Pine | 4 | 2 | 3 | 2 | 10 | 4 | 9 | 8 | **4,3** |
| VectorBT | 1 | 4 | 7 | 2 | 3 | 9 | 6 | 7 | **4,2** |
| Backtesting.py | 1 | 4 | 6 | 2 | 2 | 5 | 7 | 4 | **3,4** |
| Zipline | 1 | 2 | 6 | 2 | 2 | 5 | 6 | 6 | **3,1** |

Totals = weighted sum of the eight notes with the weights of §2, rounded to
a decimal. LEAN comes first because of breadth (data, risk, UI), not because its
engine is better than that of Nautilus.

### Desglose de la nota propia

| Criterion | Note | Why |
|---|---:|---|
| Live performance | 2 | There is no broker adapter: `LiveConfig.can_start()` requires `adapter_implemented`, `live_enabled`, confirmation and a broker other than `none`, and the defaults block this. The paper engine and the OKX feed are real, but there are no real orders. 2, not 1, by paper/backtest parity |
| Validation discipline | 9 | Doors G4–G13 with versioned thresholds; G8 (×2 costs)/G2 (determinism) and G1/G3/G14 integrity are measured in the API route and now also in the `--gates` CLI; holdout lock blocks runner, API and CLI without pre-registration and reproducible seal; IC bootstrap, top-5 concentration, walk-forward, ledger append-only and PBO/DSR promotion. It does not reach 10 because G3 still cannot verify rolls in a continuous series: that is penalized in Data (5), it is not disguised here |
| Realistic backtesting | 6 | `next_open`, commission, capped slippage, stop wins on ambiguous bar, session cost. Intrabar model, funding/rolls and futures data are missing; the historic real spot is already used |
| Risk management | 9 | Risk per operation, daily loss, maximum of operations, cooldown, stop limit, session closure and emergency that vetoes entries without blocking exits (does not automatically flatten). Limits on realized P&L; the stop limits the open risk |
| Interface | 8 | Snapshot agnostic contract, seven views, dark HUD with a single accent, sparklines and own limit meters. Snapshot history and multi-window missing |
| Extensibility | 9 | Three incompatible plugins without touching the core; a test prohibits asset names in `server/` and `frontend/` |
| Documentation | 8 | Architecture, protocol, API, runbook, how to write a strategy, ADR with default values ​​|
| Data | 5 | Real OKX feed on paper and historical Binance Vision spot/UM with `.CHECKSUM` (3,591,915 candles 1 m measurements, 2,496 days without gaps); Synthetic and CSV are still available. Futures/rolls/funding need to be integrated into the pipeline, manifest and reconciliation |

**6.5/10** (6.3 before wiring holdout and CLI gates, with notes
corrected). Below LEAN (7.7), Nautilus (7.0) and Freqtrade (7.0), and by
encima de Jesse (6,4), Hummingbot (6,0) y del resto; a 0,5 de Nautilus, no «lejos».
We are the best on the list in preventing self-deception and we are in the
caboose in actual execution and below average in data. That's it
exactly the profile of a serious research skeleton with the engine
pending market.

A 6.5 with real spot history is worth less than one with futures, rolls and execution
real: the grade measures capabilities, not results. None of these projects have
ventaja demostrada en su repositorio, y el nuestro tampoco.

## 5. What to copy, in order

1. **Integrate the real history into the pipeline (Nautilus/LEAN).** ADR 0.2 is already
   is closed and `binance_vision` downloads spot/UM with checksums; it needs to be wired
   to the study and promotion flow, add funding/rolls and reconciliation. Without
   rolls, G3 can pass with "no rolls to check": the door needs data,
   not just a hash.
2. **Paper execution adapter against a real broker (Freqtrade).** `ccxt` or
   the broker sandbox: reconciliation of positions at startup, which is where
   all homemade bots fail.
3. **Intrabar fill model (LEAN).** Our `next_open` is conservative but
   loses information; a three-price model (open/high/low) with volume
   would give backtests closer to reality.
4. **Reconnection and feed *heartbeat* (Hummingbot).** We detect
   freshness; they reconnect alone. Detecting without acting is half a solution.
5. **Backtest/live parity (Nautilus).** We already use the same engine, but there is a missing
   test that compares the same day in both modes and requires zero deviation in fills.
6. **Quality data and reference symbols (LEAN).** Contracts, expirations and
   rolls as data, not as assumptions.
7. **Simultaneous multi-strategy (LEAN alpha streams).** Today it is a strategy to
   the time; The portfolio requires capital allocated by strategy.
8. **External alerts (freqtrade/Telegram).** An emergency stop that only
   You see it on the screen that you're not looking at, it's useless.
9. **Exporting results with schema (LEAN).** Our CSV is flat; a
   JSON with versioned schema would allow reproducible external analysis.
10. **Reproducibility per container.** A `docker-compose` with the version of
    Python and Node fixed prevents "it works on my machine".

## 6. Lo que no hay que copiar

- `hyperopt` without holdout or correction for multiple comparisons.
- Backtests with fills at the close of the signal bar.
- Bots that decide in the client (the browser) and execute without authorization from the
  servidor.
- Metrics without confidence interval presented as evidence.
- Optimizers that choose the maximum of a grid and call it a strategy.

## 7. Interface research

Real references and what was taken from each one:

| Reference | ★ | What it contributes | What we adopt |
|---|---:|---|---|
| Grafana | 78,048 | Chrome panel, stat panels with sparkline, density | KPI cards with sparkline and label in small caps |
| Dear ImGui | 77.266 | Controles compactos, docking, cero adornos | Densidad, bordes de 1 px, sin sombras difusas |
| emilk/egui | 32.439 | Paleta oscura moderna, foco claro | Fondo grafito, un solo acento |
| lucide | 25.944 | Iconos de trazo consistentes | Set de iconos propio en SVG inline (sin dependencia) |
| tradingview/lightweight-charts | 17,946 | Sails, shafts and crosshair | Already in use; theme aligned with tokens |
| Bloomberg Terminal | — | Monospaced, amber/cyan on black, tabular figures | `font-variant-numeric: tabular-nums` in all figures |
| Linear / Vercel | — | Hairlines, subtle gradients, micro-tags | 1 px and top gradient per panel rules |
| Cinematic HUD | — | Corners, scanlines, glow | Framing corners, very faint scan line, glow only in live state |

Design rules that apply in `frontend/src/styles.css`:

1. Single accent (cyan `#37e0d0`); amber only for warning and red only for
   loss or failure. If everything shines, nothing stands out.
2. Always tabular and monospaced figures; the eye compares columns, not sentences.
3. Micro-labels in 11 px small caps with `letter-spacing`: they inform without
   compete with the data.
4. Glow and animation only on live elements (state, last candle). Content
   static, still.
5. Movimiento respetando `prefers-reduced-motion`.
6. Minimum contrast AA on the background: `#e6edf3` on `#0a0e14`.
7. No icon without `aria-hidden`, no button without `aria-pressed` when toggle.

## 8. Veredicto

Our strong point is not the engine: it is the method. The list above is full
of better engines with worse methods, and that is why almost all their repositories
publics cannot prove that they work. A 6.5 with the best discipline of
Table validation is an honest basis; the real historical spot is already used and the
feed OKX feeds the paper, but there is no real execution or futures/rolls yet.

Interface score raised from 6 to 8 by rewriting the visual layer: Dark HUD with
a single accent, tabular figures throughout, sparkline by KPI and usage meters
hand drawn limit. What separates a beautiful panel from a beautiful one is still missing.
professional tool: reproducible snapshot history and comparison
multiple runs on the same screen.
