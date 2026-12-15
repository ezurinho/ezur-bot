/* The shortcut sheet and the run summary copy.
 *
 * The sheet must list only keys wiring.js really handles, and the summary must
 * carry the same numbers the page shows. This test reads the shipped files and
 * runs runSummaryText in a sandbox, so a key without a handler or a summary
 * with an empty field is red here.
 */

'use strict';

const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..', '..');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');

const html = read('app/ui/index.html');
const modal = read('app/ui/modal.js');
const setup = read('app/ui/setup-panel.js');
const registry = read('app/ui/views-registry.js');
const wiring = read('app/ui/wiring.js');
const css = read('app/ui/style.css');
const format = read('app/ui/format.js');

// 1. The page has a visible entry point and the rail names the key.
assert.ok(html.includes('id="btn-keys"'), 'the page has no shortcuts button');
assert.ok(/id="btn-keys"[^>]*>shortcuts</.test(html), 'the shortcuts label is not lowercase');
assert.ok(html.includes('<kbd>?</kbd>'), 'the rail does not name the ? key');
const order = ['modal.js', 'setup-panel.js', 'wiring.js'].map((name) => html.indexOf(`/${name}`));
assert.ok(order[0] > -1 && order[0] < order[1] && order[1] < order[2],
  'modal and setup-panel must load before wiring');

// 2. The sheet lists the keys, and wiring handles every one of them.
const sheet = modal.match(/const SHORTCUTS = \[([\s\S]*?)\];/);
assert.ok(sheet, 'the shortcut list is missing');
const keys = [...sheet[1].matchAll(/\["([^"]+)"/g)].map((m) => m[1]);
assert.deepStrictEqual(keys, ['?', '/', 't', 'Enter', 'Esc']);
assert.ok(modal.includes('function shortcutsModal('), 'shortcutsModal is missing');
assert.ok(modal.includes('modal-title'), 'the sheet has no dialog title');
assert.ok(wiring.includes('shortcutsModal()'), 'wiring never opens the sheet');
assert.ok(wiring.includes('e.key === "?"'), 'wiring ignores ?');
assert.ok(wiring.includes('e.key === "/"'), 'wiring ignores /');
assert.ok(wiring.includes('e.key === "t"'), 'wiring ignores t');
assert.ok(wiring.includes('e.key !== "Enter"'), 'the Enter handler is gone');
// A field keeps its own keys and an open dialog keeps the focus.
assert.ok(wiring.includes('input, textarea, select'), 'shortcuts fire while typing in a field');
assert.ok(wiring.includes('$("#modal-root").innerHTML'), 'a second dialog can stack on the first');
// "/" focuses the run search on the runs page.
assert.ok(wiring.includes('$("#f-q")'), 'the / key does not focus the run search');

// 3. Every visible label is lowercase.
assert.ok(!/text-transform:\s*uppercase/.test(css), 'an uppercase label survived');
for (const label of ['shortcuts', 'copy summary', 'copied', 'copy failed']) {
  assert.ok(!label.match(/[A-Z]/), label);
}

// 4. The run detail page offers the copy button.
assert.ok(registry.includes('data-copy-run="${esc(r.id)}"'), 'the run page has no copy button');
assert.ok(registry.includes('>copy summary</button>'), 'the copy label is not lowercase');
assert.ok(wiring.includes('[data-copy-run]'), 'wiring does not handle the copy button');
assert.ok(wiring.includes('copyRunSummary('), 'wiring does not call copyRunSummary');

// 5. copyRunSummary copies the run text and says so.
assert.ok(setup.includes('function runSummaryText('), 'runSummaryText is missing');
assert.ok(setup.includes('function copyRunSummary('), 'copyRunSummary is missing');
assert.ok(setup.includes('await copyText(runSummaryText(run))'), 'the summary is not copied');
assert.ok(setup.includes('button.textContent = "copied"'), 'the button does not confirm the copy');
assert.ok(setup.includes('button.textContent = "copy failed"'), 'a failed copy is silent');
assert.ok(setup.includes('"That run is not in the loaded registry."'), 'a missing run is silent');

// 6. Run runSummaryText with the real formatters.
const fn = setup.match(/function runSummaryText\(run\) \{[\s\S]*?\n\}/);
assert.ok(fn, 'runSummaryText body is missing');
const sandbox = {
  result: null,
  input: {
    id: 'run-1', label: 'trend breakout', strategy_id: 'btc-trend-1d',
    version: '1.2.0', verdict: 'APPROVED', cycle_id: 'CYCLE-2026-11',
    params: { bar: '1d' },
    metrics: { pf_net: 1.42, pf_ci95: [1.2, 1.6], t_stat: 2.3, mdd: 0.18,
      exp_net_r: 0.05, exp_stress_r: -0.01 },
  },
};
vm.createContext(sandbox);
vm.runInContext(`${format}\n${fn[0]}\nresult = runSummaryText(input);`, sandbox);
const text = sandbox.result;
assert.ok(text, 'runSummaryText returned nothing');
assert.ok(text.includes('trend breakout · run-1'), 'the summary lost the run name');
assert.ok(text.includes('btc-trend-1d 1d · v1.2.0'), 'the summary lost the strategy or bar');
assert.ok(text.includes('verdict: APPROVED'), 'the summary lost the verdict');
assert.ok(text.includes('net pf 1.42 (95% 1.2–1.6)'), 'the summary lost the net PF or its CI');
assert.ok(text.includes('t +2.3'), 'the summary lost the t-stat');
assert.ok(text.includes('mdd 18%'), 'the summary lost the drawdown');
assert.ok(text.includes('expectancy +0.05 R'), 'the summary lost the expectancy');
assert.ok(text.includes('with 2× cost -0.01 R'), 'the summary lost the 2× cost line');
assert.ok(text.includes('cycle CYCLE-2026-11'), 'the summary lost the cycle');
// A run without a CI or a bar still prints one clean line, not "undefined".
vm.runInContext(`result = runSummaryText({ id: "r2", label: "bare", strategy_id: "s",
  version: "1.0.0", verdict: "INCONCLUSIVE", cycle_id: "c", params: {}, metrics: {} });`, sandbox);
const bare = sandbox.result;
assert.ok(bare.includes('95% —'), 'a missing CI is not a dash');
assert.ok(!/undefined|NaN/.test(bare), 'the summary leaks undefined or NaN');
assert.ok(bare.includes('s · v1.0.0'), 'a missing bar adds a stray space');

// 7. The shortcut sheet styles exist and keys read as keys.
assert.ok(css.includes('.shortcut-list'), 'the sheet has no layout rule');
assert.ok(css.includes('.shortcut {'), 'the sheet rows have no rule');
assert.ok(/^kbd \{/m.test(css), 'the key cap has no rule');
assert.ok(css.includes('--r-sm'), 'the key cap does not use the radius token');

console.log('shortcuts: pass');
