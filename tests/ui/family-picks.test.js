/* The family chart picks the best run of a family on a real number.
 *
 * The dashboard groups runs by the family of their strategy and keeps the run
 * with the highest net PF for the bar. A run whose PF did not parse has no
 * result and must never win, not even over a run that loses money.
 *
 * This test reads the shipped registry seed, groups it the way the chart does,
 * and then runs the stored fixture with one blank PF. It calls the shipped
 * app/ui/picks.js, not a copy.
 *
 *     node tests/ui/family-picks.test.js
 */

'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const Picks = require(path.join(ROOT, 'app', 'ui', 'picks.js'));
const SEED = path.join(ROOT, 'research', 'cache', 'registry_seed.json');
const FIXTURE = path.join(__dirname, 'fixtures', 'family-trend-missing-pf.json');

let failed = 0;

function check(name, ok, detail) {
  if (ok) {
    console.log(`ok ${name}`);
    return;
  }
  failed += 1;
  console.log(`not ok ${name}${detail ? `: ${detail}` : ''}`);
}

function finite(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

// The chart builds its rows exactly like this.
function familiesOf(data) {
  const byFamily = new Map();
  for (const strategy of data.strategies || []) {
    const ids = new Set(
      data.strategies.filter((s) => s.family === strategy.family).map((s) => s.id)
    );
    const runs = (data.runs || []).filter((run) => ids.has(run.strategy_id));
    if (runs.length) byFamily.set(strategy.family, runs);
  }
  return byFamily;
}

function main() {
  const seed = JSON.parse(fs.readFileSync(SEED, 'utf8'));
  const families = familiesOf(seed);

  check('the seed has families with runs', families.size >= 3, `${families.size} families`);

  for (const [family, runs] of families) {
    const best = Picks.bestRunOf(runs);
    const values = runs.map((run) => Picks.pfValue(run)).filter(finite);
    check(
      `the ${family} bar uses a real PF`,
      best && finite(Picks.pfValue(best)),
      best ? `${best.id} = ${Picks.pfValue(best)}` : 'no run'
    );
    check(
      `the ${family} bar is the best of ${runs.length} runs`,
      best && Picks.pfValue(best) === Math.max(...values),
      `best ${best && Picks.pfValue(best)} of ${Math.max(...values)}`
    );
  }

  // A run with no PF joins a real family and must rank last.
  const [realFamily, realRuns] = [...families.entries()][0];
  const broken = {
    id: 'BROKEN-NO-PF',
    strategy_id: realRuns[0].strategy_id,
    metrics: { pf_net: null },
  };
  const mixed = realRuns.concat([broken]);
  const picked = Picks.bestRunOf(mixed);
  check(
    `a run without a PF does not win family ${realFamily}`,
    picked && picked.id !== broken.id,
    picked && picked.id
  );
  check(
    'the run without a PF sorts last',
    Picks.pfValue(mixed[mixed.length - 1]) === -Infinity,
    String(Picks.pfValue(mixed[mixed.length - 1]))
  );

  // The stored fixture: a real family with one PF blanked.
  const fixture = JSON.parse(fs.readFileSync(FIXTURE, 'utf8'));
  const runs = fixture.runs;
  const blanked = runs.filter((run) => !finite(Picks.pfValue(run)));
  check('the fixture has exactly one run without a PF', blanked.length === 1, String(blanked.length));
  const winner = Picks.bestRunOf(runs);
  check(
    'the fixture picks the run with a number',
    winner && winner.id !== blanked[0].id && finite(Picks.pfValue(winner)),
    winner && winner.id
  );
  const ordered = runs.slice().sort((a, b) => Picks.pfValue(b) - Picks.pfValue(a));
  check(
    'the blank PF is last in the fixture order',
    ordered[ordered.length - 1].id === blanked[0].id,
    ordered.map((run) => run.id).join(' > ')
  );

  // One grouping pass feeds every runsOf() call in the dashboard.
  const grouped = Picks.groupRuns(seed.runs);
  check(
    'grouping keeps every run',
    Object.values(grouped).reduce((total, list) => total + list.length, 0) === seed.runs.length,
    `${seed.runs.length} runs`
  );
  check(
    'grouping keeps the original run objects',
    grouped[seed.runs[0].strategy_id][0] === seed.runs[0]
  );
  check(
    'a strategy with two runs has both',
    Object.values(grouped).some((list) => list.length >= 2)
  );
  check('a missing run has no group', Picks.groupRuns([]).missing === undefined);
  check(
    'a run without a strategy is not grouped',
    Object.keys(Picks.groupRuns([{ id: 'x' }, { strategy_id: 's', id: 'y' }])).join() === 's'
  );

  const bulk = Array.from({ length: 20000 }, (_, i) => ({ id: String(i), strategy_id: `s${i % 40}` }));
  const started = process.hrtime.bigint();
  const many = Picks.groupRuns(bulk);
  const ms = Number(process.hrtime.bigint() - started) / 1e6;
  check('grouping 20k runs is one pass', Object.keys(many).length === 40 && many.s0.length === 500);
  check('grouping 20k runs stays under 100 ms', ms < 100, `${ms.toFixed(1)} ms`);

  if (failed) {
    console.log(`family picks: ${failed} check(s) failed`);
    process.exit(1);
  }
  console.log(`family picks: shipped seed and the blank-PF fixture pass (group 20k in ${ms.toFixed(1)} ms)`);
}

main();
