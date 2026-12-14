/* Paper readiness: a missing gate is not a pass.
 *
 * The card counts saved runs, not gates. A run with any missing gate is blind,
 * even when another gate failed. A run with all twelve gates and no failure is
 * clear. The test calls the shipped app/ui/paper.js.
 */

'use strict';

const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const Paper = require(path.join(ROOT, 'app', 'ui', 'paper.js'));

const KEYS = ['a', 'b', 'c'];
const RUNS = [
  {
    id: 'r1', strategy_id: 'trend', label: 'complete', created_at: '2026-12-01T00:00:00Z',
    gates: { a: { pass: true }, b: { pass: true }, c: { pass: true } },
  },
  {
    id: 'r2', strategy_id: 'trend', label: 'blind with a fail', created_at: '2026-12-03T00:00:00Z',
    gates: { a: { pass: false } },
  },
  {
    id: 'r3', strategy_id: 'reversion', label: 'no gates', created_at: '2026-12-02T00:00:00Z',
    gates: {},
  },
  {
    id: 'r4', strategy_id: 'reversion', label: 'all fail', created_at: '2026-11-30T00:00:00Z',
    gates: { a: { pass: false }, b: { pass: false }, c: { pass: false } },
  },
];

let failed = 0;

function check(name, ok, detail) {
  if (ok) {
    console.log(`ok ${name}`);
    return;
  }
  failed += 1;
  console.log(`not ok ${name}${detail ? `: ${detail}` : ''}`);
}

function main() {
  const s = Paper.summary(RUNS, KEYS);
  check('four saved runs are counted', s.runs === 4, String(s.runs));
  check('only the complete run is clear', s.clear === 1, String(s.clear));
  check('a missing gate makes the run blind', s.blind === 2, String(s.blind));
  check('a blind run is not counted as a clean failure', s.failed === 1, String(s.failed));
  check('the latest run is first', s.latest[0].id === 'r2', s.latest.map((r) => r.id).join(' > '));
  check('the list keeps five at most', Paper.summary(Array.from({ length: 9 }, (_, i) => ({
    id: `x${i}`, created_at: '2026-01-01T00:00:00Z', gates: {},
  })), KEYS).latest.length === 5);

  const html = Paper.chart(RUNS, KEYS);
  check('the card names paper only', html.toLowerCase().includes('paper only'));
  check('the count is the clear runs', html.includes('>1</b><span>of 4 saved runs clear every gate'));
  check('the card says no run clears all gates when zero', Paper.chart(RUNS.slice(1), KEYS).includes('No saved run clears every gate'));
  check('the latest list is visible', html.includes('class="paper-runs"'));
  check('the text table has a caption', html.includes('Latest saved runs and their gate checks'));
  check('the run states use text, not only color', html.includes('>blind</span>') && html.includes('>fail</span>'));
  check('the card is flat', !/gradient|box-shadow|text-shadow/.test(html));
  check('an empty registry says what to do', Paper.chart([], KEYS).includes('Register a run'));
  check('no gate list has an honest state', Paper.chart(RUNS, []).includes('No gate list is configured'));

  const empty = Paper.chart([], KEYS);
  check('the empty state has no fake row', !empty.includes('paper-run'));

  const strategies = Paper.strategies(RUNS, KEYS);
  check('strategies are grouped and sorted by clear runs',
    strategies.length === 2 && strategies[0].id === 'trend' && strategies[0].runs === 2 &&
    strategies[0].clear === 1 && strategies[0].blind === 1,
    JSON.stringify(strategies));
  check('a strategy without a clear run is not ready',
    strategies[1].id === 'reversion' && strategies[1].clear === 0 &&
    strategies[1].blind === 1 && strategies[1].fail === 1);
  const strategyHtml = Paper.strategyChart(RUNS, KEYS);
  check('the strategy card names the clear count',
    strategyHtml.includes('>1</b><span>of 2 strategies have a clear run'));
  check('the strategy card keeps a text table',
    strategyHtml.includes('Saved runs and clear runs by strategy'));
  check('the strategy card is flat', !/gradient|box-shadow|text-shadow/.test(strategyHtml));
  check('an empty registry says what to do for strategies',
    Paper.strategyChart([], KEYS).includes('Register a run'));

  const near = Paper.nearest(RUNS, KEYS);
  check('the closest run is the clear run', near.best.id === 'r1', near.best.id + ' ' + JSON.stringify(near.best.blocks));
  check('no run in the fixture is one gate away', near.oneAway === 0, String(near.oneAway));
  const withoutClear = RUNS.slice(1).concat([{
    id: 'r5', strategy_id: 'trend', label: 'almost', created_at: '2026-12-04T00:00:00Z',
    gates: { a: { pass: true }, b: { pass: true }, c: { pass: false } },
  }]);
  const near2 = Paper.nearest(withoutClear, KEYS);
  check('a run with one blocker is one gate away', near2.oneAway === 1 && near2.best.id === 'r5', JSON.stringify(near2.best.blocks));
  check('the blocker names the gate and the state', near2.best.blocks[0].key === 'c' && near2.best.blocks[0].state === 'fail');
  const nearHtml = Paper.nearestChart(withoutClear, KEYS);
  check('the card names the one-gate-away count', nearHtml.includes('>1</b><span>saved runs are one gate away'));
  check('the card names the blocker in words', nearHtml.includes('c fail'));
  check('the card keeps a text table', nearHtml.includes('Runs closest to a clear'));
  check('the card is flat', !/gradient|box-shadow|text-shadow/.test(nearHtml));
  check('the empty nearest card says what to do', Paper.nearestChart([], KEYS).includes('Register a run'));

  const bulk = Array.from({ length: 20000 }, (_, i) => ({
    id: `r${i}`,
    strategy_id: `s${i % 40}`,
    created_at: '2026-12-14T00:00:00Z',
    gates: Object.fromEntries(KEYS.map((key) => [key, { pass: i % 2 === 0 }])),
  }));
  const started = process.hrtime.bigint();
  const many = Paper.summary(bulk, KEYS);
  const ms = Number(process.hrtime.bigint() - started) / 1e6;
  check('20k runs are one pass', many.runs === 20000 && many.clear === 10000 && many.blind === 0);
  check('20k runs stay under 100 ms', ms < 100, `${ms.toFixed(1)} ms`);

  if (failed) {
    console.log(`paper readiness: ${failed} check(s) failed`);
    process.exit(1);
  }
  console.log(`paper readiness: saved runs and the empty state pass (20k in ${ms.toFixed(1)} ms)`);
}

main();
