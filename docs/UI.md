# Interfaz

Terminal visual system. A single source of truth: `frontend/src/styles.css`
(tokens in `:root`) plus four components with their own drawing (`Sparkline`,
`Gauge`, `EquityChart`, `Chart`).

## Principios

1. **An accent.** The one of the theme (cyan `#37e0d0` by default, changeable by the
   operator) for active, amber `#ffb547` for warning, red
   `#ff5c6c` for loss or fault, green `#3ddc84` for gain. Nothing else shines.
2. **Tabular figures.** Every number uses `font-variant-numeric: tabular-nums` and
   monoespaciado: las columnas se comparan de un vistazo.
3. **Micro-etiquetas.** 11 px, versalitas, `letter-spacing: 0.16em`, color
   off. They inform without competing with the data.
4. **Hairlines, not shadows.** 1 px borders and one line gradients. The only one
   glow is the live state and the meter needles.
5. **Sense movement.** Page entry animation, LED pulse
   status and nothing more. `prefers-reduced-motion` turns everything off.
6. **Two densities, one design.** Basic and advanced mode share tokens,
   typography and geometry; it only changes how much is displayed.
7. **Color is never the only signal.** Each state has text as well as color
   (`running`, `bloqueado`, `ok`), for color blindness and for gray captures.

## Marca

`Logo` (`frontend/src/components/Logo.tsx`): 48 rounded plate with the E
tallada en tres barras de 6,5 y huecos de 3,25. A 16 px las barras siguen
measuring more than 2 px and the gap does not close, which is the point where a mark
stop reading. The board takes `--accent`, so the logo changes with the theme and
with the accent chosen by the operator; the bars are trimmed with `--logo-cut` (the
background color) so that the letter is read as a gap and not as a stroke.
`public/favicon.svg` and `public/logo.svg` repeat the geometry with fixed cyan,
because outside the app there are no CSS variables.

## Ronda 62: rachas y export de resumen

La tarjeta **Streaks and behaviour** vive en Statistics · Performance: racha actual, rachas
mas largas con sus fechas y la tasa de acierto del cierre siguiente a una perdida, a dos
perdidas y a un acierto. Una muestra menor de cinco cierres se marca como `small sample` y
un dato que falta imprime un guion, nunca un cero. Debajo de las pestanas, **export
summary csv** descarga el resumen completo en un solo CSV.

## Temas y acento

Seven themes are sets of tokens, not distinct stylesheets: the same
components, seven spirits. `wraith` (default dark: carbon black with an emerald
signal), `hud` (cyan), `aurora`, `ember` (amber), `matrix` (lime), `rgb` (an
animated hue, frozen under reduce-motion) and `daylight` (clear). The choice lives on `localStorage`
(`ezur.theme`) and **Automatic** resolves it against `prefers-color-scheme` in
live: If the system changes with the terminal open, the theme changes with it.

The accent belongs to the operator, not the subject. Eight presets (`ACCENT_PRESETS`) and one
free selector write `--accent` and `--glow-accent` as inline variables of the
`documentElement`, que ganan sobre cualquier bloque de tema; «restablecer» borra
the variable instead of guessing the color of the theme. Only `#rrggbb` and the
saved value is revalidated when read (`ezur.accent`).

The candlestick chart chooses series type (candles, line or area), grid and legend
of O/H/L/C under the cursor; all three preferences are saved in `ezur.chart.prefs`
junto al marco temporal.

The version chip, next to the theme selector, tells what is running. Only
lights up with accent and becomes link when `/api/update` sees a
newest version released: warns, does not install. If the check fails or there is no
channel configured, the chip stays still and the motif lives in the `title`; a
trading terminal should not shout for not having a network. The response is reused
diez minutos en `sessionStorage`.

## Ronda 56: superficie plana y riesgo abierto

Las tarjetas de Start son planas: 8 px de radio, borde de 1 px, relleno
solido, sin gradiente, sin sombra y sin elevacion al pasar el raton. El
numero de **Today** manda; el indice de la tarjeta es una marca callada.

La tarjeta **Open position** termina con **Open risk**: el dinero hasta el
stop, su parte del capital y su parte del presupuesto diario, con una barra
de 4 px. Las palabras dicen `Below`, `Aligned` o `Above the profile risk`; el
color solo acompana. Sin posicion, dice cuanto puede arriesgar la siguiente
operacion. Sin dato, dice que no lo sabe y no inventa un cero.

## Dos modos, un motor

The same snapshot can be read at two densities. The switch is on the HUD
and the choice lives in `localStorage` (`ezur.ui.mode`) - it's UI preference, not
engine status, so it doesn't travel to the server.

| | **Basic** (default the first time) | **Advanced** |
|---|---|---|
| Views | Home, Chart, History, Settings | seven |
| Home | a status phrase, today's money, account, open position, last 3 trades | KPIs, phases, metrics, session, risk, positions, symbols |
| Graphic | candles and price; without zones or markers | candles, zones, markers, series |
| History | when, what it did, result, why it closed | prices, units, R, reason, mode, CSV |
| Settings | three figures: risk per operation, daily loss, operations per day | entire configuration tree |
| Controls | only **Stop** (emergency) and **Resume** if stopped | the four |

Rules that support the basic mode:

1. **Starts itself.** `auto_start` (default `true`) causes the engine to be
   `running` when opening the terminal. In basic there is no "Start" button because there is no
   there is nothing to start; The button that remains is the one that stops.
2. **Phrases, not codes.** `position_open` is displayed as "You already have a
   open operation. "First it has to be closed." The raw code follows
   available in Settings and in the Console.
3. **Money, not ratios.** In basic terms, a result is `-121.31`, never `-1.0 R`.
   The R is a strategy evaluation tool, not an operation one.
4. **Nothing is hidden without being somewhere else.** Each basic view links to
   «advanced mode»; the mode is not a cage, it is a lens.
5. **The three basic settings save for the same validated endpoint.** The
   form does not relax any server checks.

## Graphics

| Graphic | What answers | Where |
|---|---|---|
| Candles + stockings + volume | structure and rhythm of the market | Graphic (switchable layers) |
| Equity curve with starting line | Am I above where I started? | Statistics |
| `MarketPulse` | Is it going up or down now? | Home (basic) |
| Histogram of R | Is the result homogeneous or does it depend on two trades? | Statistics |

The two canvases of `lightweight-charts` are recreated when changing the theme because they do not
heredan variables CSS; los SVG (`Sparkline`, `Gauge`, `MarketPulse`) se
they recolor themselves. Everything respects `prefers-reduced-motion`: without animation, but with
el trazo completo.

## Razonamiento

`Reasoning` card, in Advanced mode start. Answer three things in this
order: what you decided, why, and what you decided **not** to do.

| Step | Where does it come from |
|---|---|
| Datos | `data.provider`, `bars_available`, `staleness_ms`, `quality` |
| Session | `session.label`, `phase`, `is_open` |
| Estrategia | `strategy.name`, `state`, `state_label` |
| Signal | `strategy.signal` or `strategy.rejection` |
| Riesgo | `risk.blocked`, `block_reason`, `daily_trades`, `limits` |
| Execution | `position`, `orders` |

Each step takes ✓ (complies), ✗ (does not comply), ! (halfway) or · (no data). He
veredicto no se genera: sale de `buildReasoning()` (`frontend/src/reasoning.ts`),
a pure function with tests, and the codes already translated in `reasons.ts`; by
That's why the card bears the **deterministic** seal. The conviction only appears if the
`signal.strength` public strategy, in high/medium/low bands: a loose 0.73
cannot be activated. The veto—“rejected N signals today due to risk”—only appears
when **no** lock is active: with lock on, count and date
The notice above already gives them. A panel that always compliments is decoration, and two
Identical sentences in a row are read as a failure.

The distribution with `BlockedBanner` is deliberate: the notice keeps what only
he knows—when the last rejection was and what it unlocks—and the card with the
reason in words, only once, in the verdict. Steps show measurements,
no prosa.

## Laboratorio

Advanced mode view. Run backtests against saved CSVs—never against the
viva session—, shows doors with ✓/✗ and motive, and compares various strategies
on the same sails. The ranking orders by hope in R and sends to the end
who did not operate.

## Capturas

| Vista | Imagen |
|---|---|
| Home (basic) | `docs/img/basic-home.png` |
| Chart with averages and volume | `docs/img/chart-layers.png` |
| Laboratorio | `docs/img/lab.png` |

## Risk budget (0.1.69)

Start answers one question before the charts: can the paper engine take more
risk today? The **Risk budget** card reads `risk.daily_pnl`,
`risk.daily_trades` and `risk.limits` from the snapshot. It adds no request.

- Two meters: loss in money and trades. Each one shows used, limit and left.
- The bar is one flat colour. A blocked budget is red and says `Blocked`.
- A missing limit says `No daily loss limit set.`. It does not draw a fake bar.
- The bars are `progressbar` elements with a text value. The state is also a
  word, so colour is not the only signal.
- `riskBudget()` in `frontend/src/riskBudget.ts` is the only calculation. The
  Check my setup line reads the same function.

The Start page uses the same hierarchy at every width: session line, headline,
risk budget and session clock, result tape, then the three cards. Today takes
more width at wide sizes; all cards stack at 700 px. No gradient and no shadow.

## Session clock (0.1.70)

`SessionClock` (`frontend/src/components/SessionClock.tsx`) sits beside the
risk budget at wide widths and below it at 360 px. Its pure calculation lives
in `frontend/src/sessionClock.ts`.

- The engine day ends at **00:00 UTC**. The card shows the countdown, the UTC
  reset and the same instant in local time. It does not use local midnight.
- A solid day bar shows how much of the engine day has passed. It is
  decorative; the countdown carries the value.
- An open position shows its side, symbol, age and the same six holding bands
  as Statistics. A flat account says `No open position`; it does not invent an
  age.
- The age of the last state is shown in words. After 15 seconds the badge says
  `State old` and the line names the limit.
- The card has `role="timer"` and `aria-live="off"`. A screen reader does not
  hear every tick.
- The **Check my setup** line reads `sessionClockView()` from the same module,
  so the card and the doctor cannot disagree.

## Statistics: where does the result come from?

Four pieces that answer the same question from different angles:

| Piece | What it teaches |
|---|---|
| Distribution of R | the actual `stats.r_distribution` buckets; the form of advantage |
| Time in trade | six fixed holding-time bands with count, win rate and net result; a table for screen readers |
| Underwater | how much the account deviated from its maximum, and when |
| Drawdown recovery | net result divided by the deepest drawdown, plus the time underwater |
| Concentration | what part of the gross profit do the top 5 contribute, and the P&L without them |

The concentration phrase changes with the data: with less than 10 operations it says
which is noise; If all the benefit comes from one, he says it like this. A panel that
congratulations are always decoration.

## Paleta de comandos

`Ctrl/Cmd+K`. Contains the views of the active mode, the engine control, the themes,
mode change, **send test alert** (with reason if fails) and
**reset statistics** after a confirmation that says how many operations were
they erase The `1..n` shortcuts change views and `?` opens the keymap.

## Data freshness

The chart chip does not say “live” by default: it measures the age of the last candle.

| Edad | Chip |
|---|---|
| ≤ 150 s | `en vivo` (verde) |
| ≤ 15 min | `retrasado N min` (amber) |
| more | `parado hace N min/h` (red) |
| without candle | `sin datos` |

## Tokens

| Token | Valor | Uso |
|---|---|---|
| `--bg` | `#070b11` | Fondo base |
| `--panel` | `#0c121b` | Cards |
| `--panel-2` | `#101825` | Elevation |
| `--line` | `#1b2533` | Bordes |
| `--text` | `#e6edf3` | Texto principal |
| `--text-dim` | `#a9b6c6` | Texto secundario |
| `--muted` | `#6f8096` | Etiquetas |
| `--accent` | `#37e0d0` | Active, selection, series |
| `--violet` | `#9b8cff` | Strategy Categories and Statuses |
| `--good` / `--bad` / `--warn` | `#3ddc84` / `#ff5c6c` / `#ffb547` | Semantics |
| `--rail` | `232px` | Ancho de la barra lateral |
| `--topbar` | `58px` | Top HUD Height |

Contrast of `--text` over `--bg`: 15.4:1. From `--muted` to `--panel`: 5.1:1.
Ambos por encima de AA.

## Estructura

```
┌ top-bar ─────────────────────────────────────────────────────────┐
│ brand · LED+status · mode · equity · P&L │ session · quality · WS · clock │
└──────────────────────────────────────────────────────────────────┘
┌ sidebar ─┬ main ─────────────────────────────────────────────────┐
│ 7 vistas │ page: h2 + cards                                     │
│ icono+txt│ kpi-grid · grid-two · chart-card                      │
│ pie ADR  │                                                       │
└──────────┴───────────────────────────────────────────────────────┘
```

## Componentes con dibujo propio

| Component | What does he draw | No dependencies |
|---|---|---|
| `Sparkline` | Trend line with gradient fill; green if it goes up, red if it goes down | Yes, SVG by hand |
| `Gauge` | 240° arc, warning mark, percentage and absolute figures | Yes, SVG by hand |
| `EquityChart` | Curva de equidad | `lightweight-charts` |
| `Chart` | Candles, crosshair, price line | `lightweight-charts` |

`Sparkline` no interpola ni suaviza: dibuja exactamente los puntos que recibe y
with less than two it returns an empty slot instead of inventing a line.

`Gauge` receives absolute values, not percentages (`62.02 / 741 USD`), and trims the
arc at 100% even if the use exceeds it: a meter that reads 140% is a meter
roto.

## What was tested and with what

| Check | Test |
|---|---|
| 0, 3 and 12 phases without assuming a fixed number | `src/__tests__/render-contract.test.tsx` |
| Zonas y marcadores con `kind` desconocido | idem |
| Sparkline with a point does not draw line | `src/__tests__/hud.test.tsx` |
| Gauge trims above 100% and tolerates limit 0 | ditto |
| No asset name on frontend | `tests/test_no_hardcoded_instruments.py` |

## Accesibilidad

- Navigation with `aria-current="page"` in the active view.
- Decorative SVGs have `aria-hidden`; the informative ones, `role="img"` with
  etiqueta descriptiva.
- `:focus-visible` with cyan outline on buttons, views and fields.
- The status LED is decorative: the status always appears as text.
- No text depends on color to be understood.

## Responsive

| Ancho | Comportamiento |
|---|---|
| > 1100 px | HUD completo con reloj |
| 900–1100 px | HUD en dos filas, se oculta el reloj |
| < 900px | Sidebar at 64px, icons only; cards to a column |

## Referencias

Ver `docs/INVESTIGACION_COMPETENCIA.md` §7: Grafana (stat panels con sparkline),
Dear ImGui y egui (densidad y paleta), lucide (trazo de iconos), Bloomberg
(tabular figures) and HUD language (corners, glow only in the live).

## Record panels (0.1.74)

Record keeps the flat cards and lowercase labels. Under the filters three new
blocks share one row as space allows and stack on narrow screens:

- **week in review**: two flat columns (`this week`, `last week`) with net
  result, trades, win rate and profit factor, plus `copy week review` and
  `download .md` actions. A week without closes says so in plain words.
- **month calendar**: Monday-first grid; days with closes show the day result
  as text (`+8`, `-4`, `0`), days without closes stay quiet. Clicking a day
  filters the table and shows `day YYYY-MM-DD · showing N of M trades`; the
  header arrows change month and `this month` returns. The grid title is the
  month name and the selected cell carries `aria-pressed`.
- **journal insights**: per-tag table with tag, trades, win rate, net, avg R
  and expectancy; the tag cell is a toggle button (`aria-pressed`) that
  filters the list. It only appears when at least one trade has a journal
  entry.
- **journal export**: `export journal` downloads `ezur-journal.md` with the tag
  summary and every saved note.

New motion uses 160 ms opacity/transform transitions and stops under
`prefers-reduced-motion`; colour is never the only signal (signs and words carry
the result too).

## Alert history and acknowledgement (0.1.80)

The **system alerts** card keeps its open rows and adds a flat `ack` button per
alert. Clicking `ack` posts to `/api/dashboard/alerts/ack`, reloads the card and
swaps the button for an `acked` badge; the alert stays in the list because an
acknowledgement is a note, not a dismissal. Under the open rows the card shows
**recent alerts** (newest first, up to eight in the card) with the detail,
state word (`active`, `acked`, `resolved`), resolved time and repeat count, plus
`export csv` for the full returned history. Closed spells are dimmed, active
spells use the bad dot, and a failed ack request shows a short error line
instead of hiding the alerts. Badges and buttons stay lowercase, flat and
readable at 360 px where the row stacks into two columns; transitions are 150 ms
and stop under `prefers-reduced-motion`.

## System alerts and strategy comparison (0.1.79)

Start (basic) and Start (advanced) show two new read-only cards. **system
alerts** sits above the auto preset strip: one quiet line (`all systems
normal`) when the engine, feed, drawdown and alert delivery are fine, or short
warning/critical rows with `check now`; it refreshes every 20 seconds. **strategy
comparison** sits under the result tape: a table of every installed strategy on
the seed dataset with the active badge, metrics, equity sparkline, gate verdict
and failed gates, plus `refresh` and `export csv`. Both use the existing dark
themes and RGB accent, lowercase labels, flat surfaces and no gradients; the
compare card enters with a 160 ms opacity/translate animation that is removed
under `prefers-reduced-motion`. At 720 px and below the card headers stack and
the sparkline column hides; the table scrolls inside its card so the page never
overflows sideways.

## Monte Carlo and position size (0.1.81)

Statistics · Performance carries a **Monte Carlo** card under the streaks card:
five flat cells (median final, 5th to 95th final, median max drawdown with the
95th and the worst, chance of loss, chance of ruin at the capital cut), a
lowercase `resample` button and a note that says it is a stress map, not a
forecast. Start (basic and advanced) carries a **position size** card: entry,
stop and optional target in, units, money at risk, notional, stop distance and
reward/R:R out, with the reason printed when the input is impossible. Both
cards use the flat surfaces, a 160 ms opacity/translate entry that is removed
under `prefers-reduced-motion`, and never print a missing figure as zero.

The top bar now hides the stale-candle `fresh-chip` from 1500 px down, so the
update chip showing `v0.1.80 → v0.1.81` fits at 1440 px with no sideways
overflow.


## Risk and drawdown (0.1.82)

Start (basic) and Start (advanced) add a **risk & drawdown** card between the
alerts and the KPI grid. It reads `GET /api/dashboard/risk` and shows six flat
cells: current drawdown from the peak, max drawdown in percent and USD with the
5% alert threshold, open risk in money and percent of equity, daily loss used
against the configured wall, trades today against the cap, and equity/peak with
the initial capital. Under them a flat underwater chart draws the closed paper
equity curve (up to 64 sampled points, no gradient or shadow), followed by the
auto preset recommendation, the configured drawdown cap and the point count.
The badge and card border use the same ok/attention/critical thresholds as the
alerts (5% warning, 10% critical, daily loss 80%/100%). `refresh` reloads it;
the card enters with a 160 ms opacity/translate animation removed under
`prefers-reduced-motion`; at 560 px the cells stack to one column and the page
never overflows sideways. The strategy comparison card adds `export json`
(`ezur-bot.strategy-comparison.v1`) next to `export csv`.


## Risk window and thresholds (0.1.83)

- The risk & drawdown card has a flat `24h / 7d / all` range group (`[data-risk-window]`, `aria-pressed`). Switching the range refetches the endpoint and recomputes the curve, peak and drawdown for that window. `export csv` (`[data-risk-csv]`) downloads the visible curve with `data=ts,equity,peak,drawdown_pct`.
- The system alerts card shows a small `alert %` / `critical %` form (`[data-alert-thresholds]`) with `save thresholds` and `reset` (5% / 10%). Saving posts to `/api/dashboard/alerts/thresholds`, reports `saved X% / Y%` or the server error inline, and refreshes the card so the drawdown alert uses the new values. Inputs and buttons are lowercase, flat and wrap at narrow widths.

## Monte Carlo model controls (0.1.84)

The **Monte Carlo** card on Statistics · Performance adds a compact model row
under the header: a `block` select (`shuffle` = the i.i.d. draw, or 3 / 5 / 10
trades of mean block length) and a `lot size` input whose placeholder is the
primary instrument's lot. The row wraps and the note beside the fields says
`shuffle: every draw is independent` or `block N: consecutive closes are
replayed together`. Nothing is saved: each change asks
`GET /api/stats/monte-carlo` again with its own query and a late answer is
dropped by the same cancelled flag as the resample.

When the lot floors or skips at least one trade, a sixth flat cell
(`lot rounding`) shows the unrounded mean final result next to the rounded one
(`+11.33 → +9.23`) with how many sizes were floored and skipped and, when a
trade was skipped, the share of draws that pay nothing. Without it the card
keeps its five cells and the footer note adds `· block N trades` when a block
draw is active. Dark default (`wraith`) is untouched; the RGB theme, the update
chip and its short changelog stay whole. The provider badge in the top bar now
hides from 1100 px down, so the 1024 px bar with the wide `current → next`
update chip measures 0 px internal and page overflow.

## Risk recovery, worst periods and threshold preview (0.1.85)

- The risk & drawdown card adds a recovery line (`[data-risk-recovery]`) under the chart: `needs +X.XX% to recover peak N` while equity is below its peak, or `at the peak · no recovery needed`. Below it the `worst periods` block (`[data-risk-worst]`) lists up to three episodes (`[data-risk-period]`) with depth, peak to trough equity, dates and an `open 5m` or `recovered in 2.1h` badge. Episodes come from the selected window, and a flat/rising curve hides the block.
- While the `alert %` / `critical %` fields are edited, the system alerts form shows `[data-alert-threshold-preview]`: `at 6.20% drawdown: below alert (not saved)` (or `alert` / `critical`), based on the current closed max drawdown. An invalid pair names the reason (`critical must be above alert`) before any save.

## Daily ranges, strategy sort and risk JSON export (0.1.86)

- The **Daily net result** card on Start gains flat `7d` / `14d` / `30d` buttons (`[data-daily-range]`, `aria-pressed`, saved under `ezur-bot-daily-range`), a summary line (`[data-daily-summary]` with `[data-daily-best]` / `[data-daily-worst]`) and an `export csv` button (`[data-daily-csv]`) that writes one row per local day (`date,pnl_net,trades`, empty pnl for a day with no measured close).
- The **strategy comparison** card gains a lowercase `sort` select (`[data-compare-sort]`) with server order, expectancy, win rate, max drawdown, pnl, trades and name; the footer names the active sort. Exports keep the server order and unchanged columns.
- The **risk & drawdown** card gains `export json` (`[data-risk-json]`), downloading `ezur-bot-risk-<window>-<date>.json` from the canonical risk export route for the active window; a failed request shows `export failed · <reason>` under the header (`[data-risk-export-error]`).

## Walk-forward lab (0.1.87)

- The **walk-forward lab** card on Statistics · Performance (`[data-walk-forward]`) shows a compact row of controls: `windows` select (`2`/`3`/`4`, `[data-wf-windows]`), `days` select (`3`/`5`/`10`, `[data-wf-days]`), a `grid` input (`[data-wf-grid]`, default `fast=5,9`), a `run` button (`[data-wf-run]`) and `export json` (`[data-wf-export]`).
- Five flat cells (`[data-wf-cell]`) name the window span, best consistency, mean expectancy, worst window and closed trades. The ranked table (`[data-wf-table]`) lists sets in server order with mean R, worst window, a short consistency meter and trades; the leading row is marked `data-active="true"`. Below it, `[data-wf-breakdown]` lists the leading set windows (`[data-wf-window]`) with dates, trades, expectancy, net, drawdown and an English verdict (`approved` / `rejected` / `inconclusive`); the note keeps the sealed-holdout warning.
- At 390 px the table hides the worst column (the summary still shows it), the grid field takes a full row and the controls wrap; the card uses the existing accent/surface tokens so the RGB theme and dark default apply without a new palette. Under `prefers-reduced-motion` the entry animation, meter transition and control lift are off.

## Review tab (0.2.66)

Statistics has a new **Review** tab with three cards for the closed paper book.
All three read the server and never recompute a number from a sample they do not have.

- **Trade excursions**: MFE and MAE for every covered trade, the share of the best
  move kept by winners, the average giveback, how many winners were red at some point,
  the average best move of stopped trades, and a table of the latest trades. A trade is
  covered only when its open and close fall on candle timestamps; trades outside the
  candles or on a finer timeframe are counted and not guessed.
- **Cost stress**: net result and profit factor with fees at 1x, 1.5x, 2x and 3x,
  break-even fee multiple, fee share of the result before fees, and extra slippage of
  1, 5 and 10 bp on the entry and exit notional.
- **Versus buy and hold**: the bot against buying the primary symbol at the open of the
  first trade candle and selling at the close of the last candle that closed inside the
  window, with no fees and no funding. Shows returns, profit on the same capital and
  both max drawdowns.

Fewer than ten covered or measured trades shows `small sample`. A missing figure prints
a dash. The cards use the existing `.ratio-grid` and `.review-table` styles and stay
readable on narrow screens by hiding the last two columns of the trade table.
