/* The failed-gate chart counts only saved runs with pass === false.
 *
 * A gate that could not run has pass === null. It is missing data, not a
 * failure, so it must not get a bar. This test calls the shipped picks helper
 * and reads the shipped seed, not a copy of the rule.
 *
 *     node tests/ui/gate-failures.test.js
 */

'use strict';

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const Picks = require(path.join(ROOT, 'app', 'ui', 'picks.js'));
const SEED = path.join(ROOT, 'research', 'cache', 'registry_seed.json');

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
  const seed = JSON.parse(fs.readFileSync(SEED, 'utf8'));
  const runs = seed.runs || [];
  const rows = Picks.gateFailures(runs);

  const falseGates = runs.reduce((sum, run) => {
    const gates = run.gates && typeof run.gates === 'object' ? Object.values(run.gates) : [];
    return sum + gates.filter((gate) => gate && gate.pass === false).length;
  }, 0);
  const counted = rows.reduce((sum, row) => sum + row.count, 0);

  check('the seed has failed gates', falseGates > 0, String(falseGates));
  check('every failed gate is counted once', counted === falseGates, `${counted} vs ${falseGates}`);
  check('rows are sorted by count', rows.every((row, i) => !i || rows[i - 1].count >= row.count));
  check('the biggest blocker has a key and a positive count', Boolean(rows[0] && rows[0].key && rows[0].count > 0));
  check('no row was invented', rows.every((row) => typeof row.key === 'string' && row.count > 0));

  const mixed = Picks.gateFailures([
    { gates: { pf_net: { pass: false }, t_stat: { pass: null } } },
    { gates: { pf_net: { pass: false }, t_stat: { pass: true } } },
    { gates: { pf_net: { pass: true }, t_stat: { pass: null } } },
  ]);
  check('a null gate is missing data, not a failure', mixed.length === 1 && mixed[0].key === 'pf_net' && mixed[0].count === 2);
  check('no runs means no rows', Picks.gateFailures([]).length === 0);
  check('no gates means no rows', Picks.gateFailures([{ gates: null }, {}]).length === 0);

  if (failed) {
    console.log(`gate failures: ${failed} check(s) failed`);
    process.exit(1);
  }
  console.log('gate failures: seed and null-gate fixture pass');
}

main();
