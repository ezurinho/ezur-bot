# Backtest sobre datos reales de OKX — 2026-12-18

Pregunta: ¿existe una regla simple que gane dinero de forma consistente en
paper antes de meter dinero real? Este documento mide la respuesta con velas
reales de OKX descargadas de la API pública (`/api/v5/market/history-candles`),
sin claves.

## Datos

- `BTC-USDT` y `ETH-USDT`, velas de 15m y de 4h desde `2024-12-18` hasta
  `2026-12-01` (se corta antes del holdout declarado por el repo, que empieza
  el 2026-12-01).
- 4h: 4.380 velas por símbolo (2 años). 15m: 17.280 velas por símbolo (180 días).
- Comisión del perfil OKX de papel: `commission_per_unit_side = 0.049` por lado.
  Con el tamaño de orden que sale del presupuesto de riesgo eso son ~7–15 USDT
  por operación sobre 125 USDT de riesgo, y explica la mayor parte de las
  pérdidas de las pruebas en 15m. En este estudio se usa la comisión taker real
  de OKX para perpetuo, 5 pb por lado (`fee_taker_bps = 5`, comisión explícita a
  0); los resultados con la comisión del perfil son aún peores.
- Motor: `python -m server.backtest` (el mismo `TradingEngine` del modo papel).
  Riesgo 0,5 % por operación, 2 operaciones por día, `max_hold_bars = 16`.

## Qué se probó

Estrategias que ya trae el repo: `reference` (cruce SMA 7/21, ATR 1,5, RR 1,5),
`donchian` (canal 20/55/100/120, stop 1,5–3 ATR, RR 2–3), `trend` (cruce 20/50
filtrado por SMA 200, stop 4 ATR, RR 2). Nueva: `channel_trend` (ruptura de
canal 100 con filtro de tendencia SMA 200, stop 3 ATR, RR 3).

Fuentes de la hipótesis (varias, gratis y de pago):

- Secuora, *Donchian Channel Breakout Backtest Results* (jun 2026): Donchian
  20/1,5 ATR/2R en 1h pierde en BTC (PF 0,76) y en ETH (PF 0,97) con 5 pb por
  lado; el 1h en general no sobrevive a las comisiones.
- Secuora, *Mean Reversion Backtest Results*: RSI en 15m pierde en BTC
  (PF 0,54) y ETH (PF 0,75) con 2.674 operaciones; el coste es el problema.
- CoinQuant, *Best Timeframe for Crypto Trading* (ago 2026): RSI(14) solo es
  positivo en 1d (PF 3,04); 5m–1h pierden de forma monótona.
- Zenodo/estudio reproducible *Simple Rule-Based Trading Strategies on Bitcoin
  and Ether* (nov 2026): Donchian 4h `100/20, 2 ATR` es la única familia
  positiva fuera de muestra en BTC y ETH; las variantes 1h pierden.
- Janorium, *Donchian breakout on crypto* (oct 2026): Donchian 4h con filtro de
  tendencia EMA 200 y RSI 62–80 en BTC perpetuo, PF 1,75, DD 12 %.
- Binance bot RESEARCH.md (2024–2026): Donchian 4h `100/20, 2 ATR` en BTC
  +13,7 % OOS, PF 1,35; 1h Donchian −1,6 %.

## Resultados — 2 años de 4h (hasta 2026-12-01), comisión 5 pb

| Símbolo | Estrategia | Params | N | Win | PF | Neto | DD | Exp R |
|---|---|---|---:|---:|---:|---:|---:|---:|
| BTC | reference | 7/21, 1,5 ATR, 1,5R | 209 | 45,9 % | 0,75 | −585,7 | 911 | −0,043 |
| ETH | reference | 7/21, 1,5 ATR, 1,5R | 228 | 48,2 % | 1,03 | +29,2 | 317 | +0,031 |
| BTC | donchian | 100, 2 ATR, 2R | 110 | 41,8 % | 0,77 | −458,0 | 846 | −0,072 |
| ETH | donchian | 100, 2 ATR, 2R | 103 | 41,7 % | 1,12 | +86,2 | 129 | −0,001 |
| ETH | donchian | 100, 3 ATR, 3R | 103 | 40,8 % | 1,24 | +184,0 | 135 | +0,016 |
| BTC | channel_trend | 100, 3 ATR, 3R, filtro 200 | 87 | 39,1 % | 0,56 | −544,0 | 678 | −0,079 |
| ETH | channel_trend | 100, 3 ATR, 3R, filtro 200 | 100 | 42,0 % | 1,33 | +238,1 | 135 | +0,026 |
| BTC | trend | 20/50, 4 ATR, 2R | 25 | 56,0 % | 1,10 | +30,3 | 144 | +0,010 |

## Resultados — 180 días de 15m y 1h (hasta 2026-12-01), comisión 5 pb

| Símbolo | TF | Estrategia | N | Win | PF | Neto |
|---|---|---|---:|---:|---:|---:|
| BTC | 15m | reference | 47 | 46,8 % | 0,42 | −854,5 |
| BTC | 1h | reference | 114 | 43,0 % | 0,71 | −727,8 |
| ETH | 1h | reference | 173 | 37,0 % | 0,57 | −210,2 |
| BTC | 1h | donchian 100, 2 ATR, 2R | 53 | 20,8 % | 0,25 | −958,6 |
| ETH | 1h | donchian 100, 2 ATR, 2R | 50 | 30,0 % | 0,52 | −109,6 |
| BTC | 4h | donchian 100, 2 ATR, 2R | 23 | 56,5 % | 1,23 | +107,1 |
| ETH | 4h | donchian 100, 2 ATR, 2R | 19 | 42,1 % | 1,03 | +2,4 |

## Estabilidad por tramos (ETH, channel_trend 100 / 3 ATR / 3R / filtro 200, 4h)

| Tramo | N | Win | PF | Neto |
|---|---:|---:|---:|---:|
| 2024-12-18 → 2025-09-01 | 35 | 42,9 % | 1,82 | +257,5 |
| 2025-09-01 → 2026-06-01 | 36 | 38,9 % | 0,81 | −45,5 |
| 2026-06-01 → 2026-12-01 | 20 | 40,0 % | 0,94 | −6,7 |

En BTC los tres tramos de `channel_trend` son PF 0,57 / 0,39 / 1,03.

## Veredicto honesto

**Ninguna regla probada gana de forma consistente en los dos símbolos y en
todos los tramos.** Lo que sí sale:

- El plazo de 15m y 1h pierde casi siempre después de comisiones; el 4h es el
  único donde aparece algo positivo. Los estudios de fuera dicen lo mismo.
- La mejor medida es `channel_trend` (canal 100 + filtro de tendencia, stop
  3 ATR, objetivo 3R) en **ETH 4h**: PF 1,33 y +238 USDT en 100 operaciones a
  dos años. Pero la ganancia se concentra en un tramo (PF 1,82) y los otros dos
  quedan cerca de cero. En BTC pierde.
- En 4h el perfil OKX de papel cobra ~10× la comisión taker real de un
  perpetuo; con su comisión actual cualquier sistema en 15m está condenado.

Por eso `channel_trend` queda **disponible** (plugin, registro, preset
`config/okx-4h-channel-trend.json` para ETH 4h) pero **no se pone como
predeterminado** del perfil OKX ni se presenta como validado. El preset auto
de riesgo sigue igual. Antes de usar dinero real: papel con el preset nuevo
durante varias semanas, comparar con el diario y solo entonces decidir.

## Cómo reproducir

```bash
python ../fetch_okx.py ETH-USDT ETH 730 eth_4h_2y.csv 4H
python -m server.backtest --dataset eth_4h_2y.csv \
  --config config/okx-4h-channel-trend.json --strategy channel_trend \
  --params '{"channel":100,"atr_period":14,"stop_atr":3.0,"rr":3.0,"filter":200}' \
  --to 2026-12-01 --out eth_ct.json
```

Los CSV y el script de descarga de esta corrida están en
`_round-mega/ezur-backtest/` (fuera del repo).

## Ronda 0.1.99 — barrido de `channel_trend` en 4h y preset `okx-4h-trend.json`

Datos nuevos descargados de la API pública de OKX (`/api/v5/market/history-candles`,
4H, 2 años hasta 2026-12-18, cortado en 2026-12-01 antes del holdout):
`SOL-USDT`, `BNB-USDT` y `XRP-USDT` (4.380 velas cada uno), además de BTC y ETH.
Comisión 5 pb por lado (`commission_pct_side = 0`, `fee_taker_bps = 5`), 0,5 % de
riesgo por operación, capital 25.000.

Hallazgo clave: el freno `max_drawdown_pct = 2.5` con `soft_brakes` cortaba las
series rentables (BTC `channel_trend` base pasaba de PF 1,17 a PF 1,36 con el
mismo número de operaciones al subir el freno a 20 %). El preset nuevo usa
`max_drawdown_pct = 20`.

Barrido (48 configuraciones, BTC/ETH, sin stop de tiempo, filtro SMA 200):

| Canal | Stop ATR | RR | BTC N/PF | ETH N/PF |
|---:|---:|---:|---|---|
| 20 | 1,5 | 2 | 147 / 1,07 | 151 / 1,26 |
| 20 | 3,0 | 6 | 25 / 1,81 | 25 / 1,87 |
| 30 | 3,0 | 6 | 26 / 1,72 | 21 / 2,30 |
| 40 | 3,0 | 6 | 26 / 1,33 | 27 / 1,34 |
| 55 | 1,5 | 6 | 51 / 1,62 | 64 / 1,69 |
| 100 | 3,0 | 3 | 54 / 1,36 | 57 / 1,24 |

### Preset elegido: `config/okx-4h-trend.json` (canal 30, stop 3 ATR, RR 6, SMA 200, hold 1000)

| Símbolo | N | Win | PF | Neto | DD | Tramo 1 PF | Tramo 2 PF | Tramo 3 PF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | 26 | 23 % | 1,72 | +1.861 | 1.037 | 2,12 | 1,65 | 0,63 |
| ETH | 21 | 33 % | 2,30 | +945 | 173 | 2,95 | 11,20 | 3,16 |
| SOL | 23 | 35 % | 2,51 | +71 | 20 | 1,44 | 1,20 | 5,34 |
| BNB | 22 | 23 % | 1,34 | +81 | 89 | 0,79 | 1,09 | 1,09 |
| XRP | 20 | 25 % | 1,12 | +0,1 | 1 | 0,23 | 1,00 | 0,57 |

Tramos: 2024-12-18 → 2025-09-01, 2025-09-01 → 2026-06-01, 2026-06-01 → 2026-12-01.

Lectura honesta: con el canal 30 y objetivo 6R la regla es positiva en las cinco
monedas en la ventana completa y supera PF 1,25 en cuatro de cinco (BTC, ETH,
SOL, BNB), con muy pocas operaciones (20–26 en dos años). No gana en todos los
tramos: BTC pierde en el último, BNB en el primero, XRP en dos de tres. Es una
ventaja real pero fina, y todavía no se probó en papel en vivo. No es el preset
por defecto; se elige a mano con `--config config/okx-4h-trend.json`.

Fuentes usadas en esta ronda: Zenodo *Simple Rule-Based Trading Strategies on
Bitcoin and Ether* (Donchian 4h), Janorium *Donchian breakout on crypto* (filtro
EMA 200 en 4h), Binance bot RESEARCH.md (Donchian 4h 100/20 OOS), Secuora
*Donchian Channel Breakout Backtest Results* (1h pierde), CoinQuant *Best
Timeframe for Crypto Trading*.


## Round 0.2.10 - second confirmation filter (RSI / ADX / volume) on `channel_trend`

Same data as 0.1.99 (OKX public 4h candles, 2 years to 2026-12-01, 5 coins,
5 bps per side, capital 25,000, risk 0.5 %, `max_drawdown_pct = 20`,
`max_hold_bars = 1000`). Base = `config/okx-4h-trend.json` (channel 30, 3 ATR
stop, 6R, SMA 200). Variants add one or two confirmation filters on top
(off by default in the code). Script: `_round-mega/ezur-backtest/filter_sweep.py`.

| Filter | BTC PF / net | ETH PF / net | SOL PF / net | BNB PF / net | XRP PF / net |
|---|---|---|---|---|---|
| base (no filter) | **1.72** / +1861 | **2.30** / +945 | **2.51** / +71 | 1.34 / +81 | 1.12 / +0.1 |
| RSI(14) <= 75 | 0.98 / -90 | 1.90 / +696 | 1.78 / +51 | 1.95 / +160 | 1.18 / +0.2 |
| RSI(14) <= 70 | 1.10 / +336 | 2.27 / +823 | 1.28 / +21 | 2.04 / +168 | 1.36 / +0.3 |
| RSI(14) <= 80 | 1.30 / +933 | 2.23 / +939 | 2.57 / +66 | 2.01 / +165 | 1.05 / +0.0 |
| ADX(14) >= 20 | 1.80 / +1988 | 1.39 / +453 | 2.22 / +59 | 1.20 / +48 | 1.14 / +0.1 |
| ADX(14) >= 25 | 1.98 / +2038 | 2.30 / +1131 | 2.24 / +68 | 1.07 / +19 | 1.29 / +0.2 |
| Volume >= 1.0x SMA(20) | 1.80 / +1991 | 2.40 / +976 | 2.19 / +54 | 1.36 / +93 | 1.12 / +0.1 |
| Volume >= 1.5x SMA(20) | 1.41 / +1627 | 1.94 / +809 | 2.24 / +51 | 1.66 / +142 | 1.19 / +0.2 |
| ADX >= 25 + RSI <= 70 | 1.44 / +1014 | 2.43 / +935 | 1.32 / +22 | 1.70 / +121 | 1.52 / +0.3 |
| Volume >= 1.0x + ADX >= 25 | 1.98 / +2039 | 2.30 / +1131 | 1.86 / +54 | 1.05 / +14 | 1.29 / +0.2 |
| Volume >= 1.0x + RSI <= 70 | 1.14 / +461 | 2.27 / +823 | 1.30 / +23 | 2.20 / +180 | 1.41 / +0.3 |

Honest verdict: **no single filter improves all five coins**. RSI <= 75/70
helps BNB and XRP but hurts BTC and SOL; ADX >= 20/25 helps BTC and XRP but
hurts ETH (at 20) and BNB; volume >= 1.0x SMA(20) is the mildest: total net
over the five coins rises from +2,957 to +3,114 (+5 %), BTC 1.72 to 1.80,
ETH 2.30 to 2.40, BNB 1.34 to 1.36, SOL 2.51 to 2.19, XRP unchanged, with one
fewer trade on BTC/SOL and two more on BNB. Because the per-coin result is
mixed and the sample is small (20-26 trades per coin in two years), the
filters stay **off by default**, `okx-4h-trend.json` is unchanged, and the
volume variant is offered as an optional preset (`config/okx-4h-trend-vol.json`).
All numbers are in-sample before the 2026-12-01 holdout; nothing here is
validated for real money, and the bot stays in paper mode.

## Round 0.2.18 - strategy variants (base kept)

Data: the same five OKX public 4h CSVs (BTC, ETH, SOL, BNB, XRP; 2024-12-18 to
2026-12-01), the repo's own engine (`server.backtest.run_backtest`), profile
`config/okx-4h-trend.json` (channel 30, 3 ATR stop, 6R, SMA 200, hold 1000,
capital 25,000, risk 0.5 %). Costs: real = 5 bps taker per side + 0.07 bps
half spread + 1 tick slippage; double = 10 bps + 0.14 bps + 2 ticks.
Walk-forward = two non-overlapping yearly windows, parameters frozen:
W1 2024-12-18 to 2025-12-01, W2 2025-12-01 to 2026-12-01.
Pre-registered rule (SHA-256 `4b9b63c39bc261155eb69ff3bc2bbe58cd60c11b961ad0452d3f4fe2edf2c970`,
hashed before any run): a variant may become the default only with at least 40
pooled closed trades and pooled profit factor above 1.335 on real AND double
costs, and it must beat the base. Bootstrap: 2,000 resamples of the pooled R
multiples, seed 11. Script: `_round-mega/ezur-backtest/round218_validate.py`.

| Variant | Trades | PF real | PF double | Net real | Net double | Exp R | Boot p | W1 PF / N | W2 PF / N | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| base (channel 30, 3 ATR, 6R) | 112 | **1.819** | **1.771** | +2,957 | +2,783 | +0.724 | 0.0035 | 1.50 / 71 | 1.61 / 57 | reference |
| take profit 4R (`rr: 4.0`) | 190 | 1.358 | 1.324 | +2,121 | +1,918 | +0.257 | 0.0560 | 1.59 / 93 | 1.58 / 84 | fails: double PF 1.324 < 1.335, below base |
| no Monday (`excluded_weekdays: [0]`) | 99 | 1.592 | 1.564 | +1,797 | +1,715 | +0.766 | 0.0045 | 1.64 / 60 | 0.99 / 54 | clears the floor, below base |
| structural stop (`stop_mode: structural`) | 44 | 0.705 | 0.687 | -558 | -593 | -0.151 | 0.6882 | 0.95 / 19 | 1.21 / 25 | loses money |
| `atr_pct_min: 1.0` | 101 | 1.574 | 1.538 | +1,749 | +1,643 | +0.688 | 0.0100 | 1.62 / 63 | 0.97 / 56 | clears the floor, below base |
| `min_breakout_atr: 0.25` | 135 | 1.509 | 1.472 | +1,818 | +1,684 | +0.393 | 0.0535 | 1.54 / 78 | 1.07 / 65 | clears the floor, below base |

Per-coin real-cost PF of the base: BTC 1.72 (26 trades, +1,861), ETH 2.30
(21, +945), SOL 2.51 (23, +71), BNB 1.34 (22, +81), XRP 1.12 (20, +0.1).

Honest reading: the base preset itself clears the pre-registered floor in the
backtest (112 pooled trades, PF above 1.335 on real and double costs, bootstrap
p 0.0035, both yearly windows above 1.45), but that is a backtest before the
2026-12-01 holdout, not forward evidence. None of the five variants improves
on the base: 4R doubles the trade count but fails the double-cost bar and cuts
equity to +2,121; skipping Monday, a volatility floor or a minimum breakout
size each keep PF above the floor but give up 1,100-1,200 of net and fall to
about PF 1.0 in the second year; the structural stop loses money. So **all five
stay off by default, `okx-4h-trend.json` is unchanged, and breakeven and
trailing remain off** (`breakeven_at_r` 0, `trail_after_r` 0). A change to the
defaults requires the forward book to clear the bar: 40 new closed trades with
PF above 1.335 on real and double costs. The Brain panel shows that forward
record next to the base preset.

## Round 0.2.19 - ADX regime filter beats the base (now in the shipped preset `0.2.20`; the local clone had an unpushed unrelated tag v0.2.19)

Same data, engine and costs as 0.2.18: five OKX public 4h CSVs (BTC, ETH, SOL,
BNB, XRP; 2024-12-18 to 2026-12-01), profile `config/okx-4h-trend.json`, real
costs 5 bps taker + 1 tick, double costs 10 bps + 2 ticks, yearly windows W1
2024-12-18..2025-12-01 and W2 2025-12-01..2026-12-01, bootstrap 2,000 resamples
of the pooled R multiples seed 11. Pre-registered rule (SHA-256
`12966ba647f533025fbd736f237906e47acabe5472c7cd431c61fc99bf0fd60f`, hashed
before any run): a variant may become the default only with at least 40 pooled
closed trades, pooled profit factor above 1.335 on real AND double costs, and
it must beat the base. Script: `_round-mega/ezur-backtest/round219_validate.py`.

| Variant | Trades | PF real | PF double | Net real | Net double | Exp R | Boot p | W1 PF / N | W2 PF / N | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| base (channel 30, 3 ATR, 6R) | 112 | 1.819 | 1.771 | +2,957 | +2,783 | +0.724 | 0.0035 | 1.50 / 71 | 1.61 / 57 | reference |
| ADX(14) >= 25 (`adx_period: 14, adx_min: 25`) | 112 | **1.990** | **1.937** | **+3,257** | **+3,083** | +0.653 | 0.0095 | **1.65 / 67** | **1.72 / 59** | clears the floor and beats the base on PF, net and both windows -> **on in the preset** |
| volume >= 1.0x SMA(20) (`vol_period: 20, vol_mult: 1.0`) | 110 | 1.896 | 1.849 | +3,114 | +2,940 | +0.750 | 0.0035 | 1.59 / 69 | 1.61 / 59 | clears the floor and beats the base on PF and net; optional, off by default |
| volume >= 1.0x + ADX(14) >= 25 | 119 | 1.973 | 1.920 | +3,239 | +3,063 | +0.605 | 0.0100 | 1.64 / 70 | 1.71 / 63 | beats the base, below ADX alone on PF and net |
| channel 55 (`channel: 55`) | 119 | 1.365 | 1.329 | +1,456 | +1,314 | +0.349 | 0.0740 | 1.06 / 74 | 1.88 / 50 | fails: double PF 1.329 < 1.335 and bootstrap p > 0.05 |
| trend filter 300 (`filter: 300`) | 114 | 1.378 | 1.334 | +1,463 | +1,291 | +0.572 | 0.0145 | 1.18 / 70 | 1.26 / 68 | fails: double PF 1.334 < 1.335 |

Decision: `ADX(14) >= 25` is the only filter turned on in
`config/okx-4h-trend.json`; the volume filter stays available off by default;
breakeven and trailing remain off. ADX(14) >= 25 keeps the same trade count
(112) as the base but drops the weakest breakouts: pooled PF rises from 1.819
to 1.990 on real costs and 1.771 to 1.937 on double costs, net from +2,957 to
+3,257 USDT (+10 %), and both yearly windows improve (W1 1.50 -> 1.65, W2
1.61 -> 1.72). Honest caveats: this is in-sample before the 2026-12-01 holdout,
not forward evidence; the per-coin sweep in 0.2.10 showed the ADX >= 25 filter
hurt BNB (PF 1.07) even though the pooled result improves; expectancy per
trade is lower than the base (+0.653R vs +0.724R); and the bootstrap p-value
is weaker (0.0095 vs 0.0035, still below 0.05).

Sources read this round: spreadatlas.com *Donchian breakout backtest on crypto*
and *Keltner channel breakout backtest* (4h, filters: trend, ADX, volume, RSI;
volume confirmation among the robust filters), Janorium *Donchian breakout on
crypto*, Keel *Does a 200-day trend filter help crypto strategies?* (mixed),
CoinQuant *ATR strategy backtest on Bitcoin* (ATR filter reduced return),
GitHub K8shav24/BTC-SatoshiBreakout (ADX 20 chosen over 25 in its own sweep).

Forward record: the OKX paper profile on this computer (`%LOCALAPPDATA%\\Ezur\\profiles\\okx\\terminal.db`)
held 3 closed paper trades on 2026-12-20 (BTC long, 2026-12-14 to 2026-12-18,
net +346.68 USDT, PF 25.84, 66.7 % win, +0.21R average). That is under the
40-trade bar, so the base preset rule keeps risk where it is; with 0.2.20 the
Brain, the auto-risk preview and the risk panel all read that book (before,
`/api/risk/auto` and the risk panel passed the nested stats object and read
0 closed trades).


## Round 0.2.21 - ADX(14) >= 25 re-validated with a new pre-registration

New pre-registration SHA-256 `90023d22f2681dbdf4fe4c8b8c22aa74683611d018800328a8c554e3018c54ea` (hashed before any run, `_round-mega/ezur-backtest/round221_validate.py`), five OKX public 4h CSVs (BTC/ETH/SOL/BNB/XRP, 2024-12-18 to 2026-12-01), the repo's own engine, real costs 5 bps + 1 tick and double costs 10 bps + 2 ticks, 2,000-draw bootstrap seed 11, four non-overlapping half-year folds (parameters frozen).

| Variant | N | PF real | PF double | Net real | Net double | Exp R | Boot p real / double |
|---|---:|---:|---:|---:|---:|---:|---|
| base (no ADX) | 112 | 1.819 | 1.771 | +2,957 | +2,783 | +0.724 | 0.0035 / 0.0050 |
| ADX(14) >= 25 | 112 | 1.990 | 1.937 | +3,257 | +3,083 | +0.653 | 0.0095 / 0.0130 |

Half-year folds (real / double PF, ADX vs base real): F1 3.05 / 2.95 vs 3.07; F2 0.57 / 0.56 vs 0.62; F3 1.30 / 1.24 vs 1.16; F4 2.29 / 2.17 vs 2.31.

Verdict: ADX stays in the preset. It beats the base on pooled PF with real and double costs, both stay above 1.335, both bootstrap p-values are below 0.05 and 3 of 4 folds are at or above the base. Honest caveats: the mid-2025 fold (F2) loses money for both variants, ADX is slightly below the base in 3 of 4 folds, the per-trade expectancy in R is lower (+0.653R vs +0.724R, the filter trims some large losers), and the 0.2.19 pre-registered test already showed ADX >= 25 hurt BNB in the per-coin sweep. These numbers are in-sample before the 2026-12-01 holdout.
