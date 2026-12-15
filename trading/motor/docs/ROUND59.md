# Round 59 research: one file, one job

Date: 2026-12-14

## Sources

1. MDN Web Docs, **JavaScript modules**. A module has its own scope and a
   named export, so a file can own one part of a page. I used it for the
   boundary of every new dashboard module.
   <https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules>
2. web.dev, **Reduce JavaScript payloads with code splitting**. A page that
   loads every script up front pays for all of them, even when one screen is
   used. It sets the next step: load the Runner modules only when the Runner
   page opens.
   <https://web.dev/articles/reduce-javascript-payloads-with-code-splitting>
3. MDN Web Docs, **HTTP caching**. A validator such as `ETag` lets the browser
   reuse a file with one small request. It sets the second open step: a
   reload of 28 local scripts should not refetch all of them.
   <https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching>

## Three ideas

1. **One file, one job.** Move each view, the modal, the setup panel, the
   theme and the wiring out of `app.js` into a module with a declared owner.
   **Shipped in 1.0.53.**
2. **Module cache validators.** Serve each script with `ETag` and
   `Last-Modified`, so a reload reuses the 27 modules the page did not change.
   It needs a hash of each file at server start; not built this round.
3. **Load the Runner on demand.** The Runner page has six modules of its own.
   Load them when that page opens, not on the first screen. The page is served
   from localhost, so the gain is small; not built this round.

The **Run timeline** from `docs/ROUND58.md` stays open. It needs a shared time
axis for saved runs and a second chart scale.

## What shipped

- `app/ui/app.js` went from 1396 lines to 112: the shell, the router and the
  boot. The rest is 13 modules.
- The server builds its routes from `index.html`, so a module cannot 404 and
  leave the page on the loading skeleton. The same change fixes four modules
  that had no route in 1.0.51.
- **Check my setup** has a **UI split** row with the count from the page.
- A hash target without a page fails a test. The note action used `#/log` and
  opened Summary; it now opens Events.
- The English gate reads every dashboard module, not only `app.js`.
- The card headers wrap at 360 px, so Runner and Compare no longer scroll
  sideways.
- The 360 capture of the strategy page is a real window, not a crop.

## Module map

| Module | Lines | Job |
|---|---:|---|
| `state.js` | 54 | Saved state, selectors and the page map |
| `labels.js` | 85 | Verdict words, tags and the gate table |
| `views-registry.js` | 158 | Strategy and run lists, strategy and run detail |
| `views-compare.js` | 94 | Compare view |
| `views-audit.js` | 86 | Events and project views |
| `views-runner.js` | 63 | Runner view and the universe card |
| `runner-card.js` | 149 | Runner gate card and regime block |
| `runner-cycle.js` | 97 | Cross-check and cycle card |
| `runner-verify.js` | 125 | Verification and sensitivity cards |
| `modal.js` | 103 | Modal frame, register-run form and note form |
| `setup-panel.js` | 142 | Setup check and update strip |
| `theme.js` | 41 | System theme and forced dark |
| `wiring.js` | 120 | Refresh, filters, row clicks and resize |
| `app.js` | 112 | Banner, footer, context, router and boot |

The line counts are from the tree that shipped 1.0.53.
