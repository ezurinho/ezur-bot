# Design: Hallmark as flooring, not redesign

La skill [hallmark](https://github.com/nutlope/hallmark) (MIT, de Together AI)
lives in `.agents/skills/hallmark`. It is not a theme or a library: it is a set
of rules that prevent a generated screen from looking generated — colors by
token, nada de `transition: all`, `overflow-x: clip`, foco visible, movimiento
reduced, nor an invented metric.

It was installed so that **whatever is built from now on** will pass that floor. The
UI that already existed is not redesigned for this reason: the skill itself prohibits touching a
existing design unless ordered with `/hallmark redesign <ruta>`.

## How to pass

```bash
# el CSS construido (lo que se mide de verdad en una SPA)
node .agents/skills/hallmark/scripts/sloplint.mjs frontend/dist/assets/index-*.css

# and the pages, when they exist with their CSS inside
node .agents/skills/hallmark/scripts/sloplint.mjs frontend/dist
```

Without `--render` it does static analysis; with `--render` adds checks in
Chrome real y necesita `puppeteer-core`.

On `dist/index.html` the static pass gives a false positive: the page constructed
It does not have CSS (it is in a separate asset), so it warns that there are rules missing
They are on the sheet. That is why the figures below are those of the CSS.

## Measurement on November 24, 2026

Hoja construida: **99 FAIL, 145 REFLEX, 13 WARN**. Por regla:

| Rule | How many | What is it |
|---|---|---|
| 48 | 68 | color o `font-family` fuera de `:root` |
| 67 | 22 | spaced uppercase label |
| 10a | 4 | transition over `width` / `left` |
| 34 | 2 | `100vw` en dos superposiciones fijas |
| 56 | 1 | dos elementos `sticky top: 0` |
| 62 | 1 | contenido que necesita JS para verse |
| 20 | 1 | falta el sello de Hallmark |

And two finishing REFLEX: 134 measurements outside the 4 px grid (`24b`) and 11
etiquetas en mono (`64`).

## What was fixed

- **34 (page)** — `overflow-x: clip` in `html` and `body`. `clip` does not believe
  scroll container: page keeps scrolling vertically and stops power
  open a horizontal bar.
- **7a** — `::selection` used pure `#fff`; now use `var(--text)`, which is already
  tintado hacia el acento.

## What is left as is, with reason

- **48 (68)** — tokenizing 68 color literals is rewriting the color system
  of 3,724 lines of CSS. It's a redesign, not a fix. It is the real debt.
- **67 (22) and 64 (11)** — labels in mono, uppercase and spaced. In a
  trading terminal is the voice of the house: figures and labels share mono for
  let the eye align columns. The rule exists for marketing pages.
- **10a (4)** — `.simple-bar span`, `.concentration-track > span`,
  `.conviction-fill` and `.trade-range-price` animate `width` or `left` with the value
  put from the React state. Passing them to `transform: scaleX()` is correct and
  it's component and CSS work; It is done by touching those components.
- **34 (2)** — `.toast-stack` y `.palette` son `position: fixed` y se dimensionan
  with `min(340px, calc(100vw - 36px))`. There `width: 100%` does not mean the gap,
  means the screen; the correction is to reposition them with `inset`, not a
  change of a line.
- **56** — the sticky `thead` lives inside its own scrollable container, not
  under the top bar; moving it would break it.
- **62** — the app is a React SPA: without JS there is nothing, by construction. The
  rule points to pages that should be read with the script turned off.
- **20** — the Hallmark stamp goes on the first line of a page's CSS
  built with Hallmark. This was built before and with its own system
  (`:root` with names in Spanish and intention comments).
- **24b (134)** — the grid is 2 px, not 4. Changing it moves each margin of the
  product to satisfy a preference.

The ground that is fulfilled from now on: without `transition: all`, without animating `top` or
`height`, visible focus, `prefers-reduced-motion`, no invented metrics —
The UI figures come from the backtest or the broker, never from a placeholder.
