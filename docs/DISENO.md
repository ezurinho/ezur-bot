# Design: Hallmark as flooring, not redesign

The [hallmark](https://github.com/nutlope/hallmark) skill (MIT, from Together AI)
is a set of rules that prevent a generated screen from looking generated — colors by
token, no `transition: all`, `overflow-x: clip`, visible focus, reduced motion, nor an invented metric.
reduced, nor an invented metric.

It was installed so that **whatever is built from now on** will pass that floor. The
UI that already existed is not redesigned for this reason: the skill itself prohibits touching a
existing design unless ordered with `/hallmark redesign <route>`.

## How to pass

```bash
# the built CSS (what is really measured in a SPA)

# and the pages, when they exist with their CSS inside
```

Without `--render` it does static analysis; with `--render` adds checks in
real Chrome and needs `puppeteer-core`.

On `dist/index.html` the static pass gives a false positive: the built page
has no CSS (it is in a separate asset), so it warns that there are rules missing
that are on the sheet. That is why the figures below are those of the CSS.

## Measurement on November 24, 2026

Built sheet: **99 FAIL, 145 REFLEX, 13 WARN**. By rule:

| Rule | How many | What is it |
|---|---|---|
| 48 | 68 | color or `font-family` outside `:root` |
| 67 | 22 | spaced uppercase label |
| 10a | 4 | transition over `width` / `left` |
| 34 | 2 | `100vw` in two fixed overlays |
| 56 | 1 | two `sticky top: 0` elements |
| 62 | 1 | content that needs JS to be seen |
| 20 | 1 | missing the Hallmark stamp |

And two finishing REFLEX: 134 measurements outside the 4 px grid (`24b`) and 11
mono labels (`64`).

## What was fixed

- **34 (page)** — `overflow-x: clip` in `html` and `body`. `clip` does not create a
  scroll container: the page keeps scrolling vertically and stops being able to
  open a horizontal bar.
- **7a** — `::selection` used pure `#fff`; now use `var(--text)`, which is already
  tinted toward the accent.

## What is left as is, with reason

- **48 (68)** — tokenizing 68 color literals is rewriting the color system
  of 3,724 lines of CSS. It's a redesign, not a fix. It is the real debt.
- **67 (22) and 64 (11)** — labels in mono, uppercase and spaced. In a
  trading terminal, mono is the voice of the house: figures and labels share it so
  the eye aligns columns. The rule exists for marketing pages.
- **10a (4)** — `.simple-bar span`, `.concentration-track > span`,
  `.conviction-fill` and `.trade-range-price` animate `width` or `left` with the value
  set from React state. Passing them to `transform: scaleX()` is correct and
  it is component and CSS work; it is done by touching those components.
- **34 (2)** — `.toast-stack` and `.palette` are `position: fixed` and sized
  with `min(340px, calc(100vw - 36px))`. There `width: 100%` does not mean the gap,
  means the screen; the correction is to reposition them with `inset`, not a
  one-line change.
- **56** — the sticky `thead` lives inside its own scrollable container, not
  under the top bar; moving it would break it.
- **62** — the app is a React SPA: without JS there is nothing, by construction. The
  rule points to pages that should be read with the script turned off.
- **20** — the Hallmark stamp goes on the first line of a page's CSS
  built with Hallmark. This was built before and with its own system
  (`:root` with Spanish names and intention comments).
- **24b (134)** — the grid is 2 px, not 4. Changing it moves each margin of the
  product to satisfy a preference.

The ground that is fulfilled from now on: without `transition: all`, without animating `top` or
`height`, visible focus, `prefers-reduced-motion`, no invented metrics —
The UI figures come from the backtest or the broker, never from a placeholder.
