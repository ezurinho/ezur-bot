/* Sortable columns on the runs page.
 *
 * The list used to keep registry order only. The owner wants to see the best
 * run on top without exporting the CSV. This test reads the shipped files, so
 * a lost null guard, a missing aria-sort or a missing reduced-motion guard is
 * red here even when the page still renders.
 */

'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');

const state = read('app/ui/state.js');
const labels = read('app/ui/labels.js');
const views = read('app/ui/views-registry.js');
const wiring = read('app/ui/wiring.js');
const css = read('app/ui/style.css');

// 1. State keeps the sort key and the direction. A fresh page keeps the
//    registry order.
assert.ok(/sort: "", dir: -1/.test(state), 'the runs sort state is missing');

// 2. The three sortable columns map to real metrics.
const map = labels.match(/const RUN_SORT = \{([^}]*)\}/);
assert.ok(map, 'the RUN_SORT map is missing');
for (const [key, metric] of [['pf', 'pf_net'], ['t', 't_stat'], ['mdd', 'mdd']]) {
  assert.ok(new RegExp(`${key}: "${metric}"`).test(map[1]), `RUN_SORT lost ${key}`);
}
// A missing metric is null and always sinks; it never sorts as zero.
assert.ok(/typeof v === "number" && Number\.isFinite\(v\) \? v : null/.test(labels),
  'the metric guard does not return null for a missing value');
assert.ok(/if \(va == null\) return 1;\s*\n\s*if \(vb == null\) return -1;/.test(views),
  'a missing metric does not sink to the bottom');
assert.ok(/return \(va - vb\) \* dir;/.test(views), 'the direction is not applied');
assert.ok(/if \(RUN_SORT\[f\.sort\]\)/.test(views), 'visibleRuns ignores the sort key');

// 3. The header buttons carry the key and the table carries aria-sort.
assert.ok(/data-sort="\$\{key\}"/.test(labels), 'the header button has no data-sort key');
assert.ok(/aria-sort="\$\{dir\}"/.test(labels), 'the header cell has no aria-sort');
assert.ok(/runSortTh\(f, "pf", "Net PF · 95% CI"\)/.test(views), 'the PF header is not sortable');
assert.ok(/runSortTh\(f, "t", "t-stat"\)/.test(views), 'the t-stat header is not sortable');
assert.ok(/runSortTh\(f, "mdd", "MDD"\)/.test(views), 'the MDD header is not sortable');
assert.ok(/const on = f\.sort === key, dir = on \? \(f\.dir === 1 \? "ascending" : "descending"\) : "none";/.test(labels),
  'aria-sort does not follow the direction');

// 4. Clicking walks best first, then worst first, then back to registry order.
assert.ok(/if \(S\.filters\.sort !== key\) \{ S\.filters\.sort = key; S\.filters\.dir = -1; \}/.test(wiring),
  'the first click does not sort descending');
assert.ok(/else if \(S\.filters\.dir === -1\) S\.filters\.dir = 1;/.test(wiring),
  'the second click does not flip the direction');
assert.ok(/else \{ S\.filters\.sort = ""; S\.filters\.dir = -1; \}/.test(wiring),
  'the third click does not clear the sort');

// 5. Polish: one 160 ms transform/opacity press, a focus ring and a
//    reduced-motion guard.
const sortCss = css.match(/\.th-sort \{([\s\S]*?)\}/);
assert.ok(sortCss, 'the .th-sort rule is missing');
assert.ok(/transition: transform \.16s ease, opacity \.16s ease;/.test(sortCss[1]),
  'the sort button motion is not 160 ms on transform and opacity');
assert.ok(/\.th-sort:focus-visible \{ outline: 2px solid var\(--accent\)/.test(css),
  'the sort button has no focus ring');
assert.ok(/@media \(prefers-reduced-motion: reduce\) \{\s*\n\s*\.th-sort \{ transition: none; \}/.test(css),
  'the sort button ignores prefers-reduced-motion');

console.log('pass run sort');
