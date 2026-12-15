'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const next = require('../../app/ui/nextstep.js');

test('a failed saved cycle gate leads the next step', () => {
  const plan = next.forRegistry({
    runs: [{ id: 'a' }],
    cycles: [{ gates: { pf_net: { pass: false }, trades: { pass: true } } }],
  });
  assert.equal(plan.state, 'bad');
  assert.equal(plan.label, 'Review net profit factor.');
  assert.match(plan.detail, /1 saved cycle gate fails/);
});

test('an empty registry asks for the first saved run', () => {
  const plan = next.forRegistry({ runs: [], cycles: [{ gates: {} }] });
  assert.equal(plan.state, 'info');
  assert.match(plan.label, /first saved run/);
  assert.match(plan.detail, /No order path is open/);
});

test('a clean registry keeps paper mode', () => {
  const plan = next.forRegistry({
    runs: [{ id: 'a' }, { id: 'b' }],
    cycles: [{ gates: { pf_net: { pass: true } } }],
  });
  assert.equal(plan.state, 'ok');
  assert.match(plan.label, /All saved cycle gates pass/);
  assert.match(plan.detail, /2 saved runs · keep paper mode/);
});

test('the gate label falls back to words, never a raw key', () => {
  assert.equal(next.labelOf('cost_stress_2x'), '2x cost stress');
  assert.equal(next.labelOf('unknown_gate'), 'unknown gate');
});
