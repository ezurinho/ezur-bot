'use strict';

/* The Runs table draws one sparkline per saved equity curve.
 *
 * It must use a shared scale for every row, keep zero visible, and show no
 * line when the curve is missing. This test calls the shipped module.
 *
 *     node tests/ui/sparkline.test.js
 */

const Sparkline = require('../../app/ui/sparkline.js');

let failed = 0;
let passed = 0;

function check(name, ok, detail) {
  if (ok) {
    passed += 1;
    return;
  }
  failed += 1;
  console.log(`not ok ${name}${detail ? `: ${detail}` : ''}`);
}

function close(actual, expected, unit = 0.06) {
  return Math.abs(actual - expected) <= unit;
}

// Percent change from the first point.
const changes = Sparkline.series([1, 1.1, 0.9]);
check('series maps to percent change', changes.length === 3
  && close(changes[0], 0) && close(changes[1], 10) && close(changes[2], -10), JSON.stringify(changes));
check('series skips non-finite points', Sparkline.series([1, null, 1.2, 'x', 0.8]).length === 3);
check('a single point has no line', Sparkline.series([1]) === null);
check('a curve that starts at zero has no line', Sparkline.series([0, 1, 2]) === null);
check('a missing curve has no line', Sparkline.series(null) === null);

// One domain per table.
const mixed = [
  { id: 'a', equity: [1, 1.5, 1.2] },
  { id: 'b', equity: [1, 0.6, 0.8] },
  { id: 'c' },
];
const dom = Sparkline.domain(mixed);
check('the shared domain holds the best and worst change', dom.min < -40 && dom.max > 50,
  JSON.stringify(dom));
check('the shared domain holds zero', dom.min < 0 && dom.max > 0, JSON.stringify(dom));
const onlyUp = Sparkline.domain([{ equity: [1, 1.2, 1.4] }]);
check('a domain with only gains still includes zero', onlyUp.min < 0, JSON.stringify(onlyUp));
check('an empty table gets a safe domain', Sparkline.domain([]).min === -1 && Sparkline.domain([]).max === 1);

// Geometry.
const geo = Sparkline.geometry([1, 2, 1.5], Sparkline.domain([{ equity: [1, 2, 1.5] }]));
check('geometry has one point per value', geo.points.length === 3);
check('geometry starts on the left edge', close(geo.points[0][0], 2));
check('geometry ends on the right edge', close(geo.points[2][0], 74));
check('the path starts with M and has one L per extra point',
  /^M[\d.]+ [\d.]+ L[\d.]+ [\d.]+ L[\d.]+ [\d.]+$/.test(geo.path), geo.path);
check('all points stay inside the box', geo.points.every(([x, y]) => x >= 0 && x <= 76 && y >= 0 && y <= 20));
check('the peak is above the first point', geo.points[1][1] < geo.points[0][1]);
check('zero is drawn because the domain spans it', geo.zero > 0 && geo.zero < 20, String(geo.zero));

const flat = Sparkline.geometry([1, 1, 1], { min: -1, max: 1 });
check('a flat curve sits on the zero line', flat.points.every(([, y]) => close(y, 10)));
check('a flat curve has no downward slope', flat.last === 0);

// Cell markup.
const cell = Sparkline.cell({ id: 'r1', equity: [1, 1.3, 1.1] }, dom);
check('the cell carries the run id', cell.includes('data-spark="r1"'));
check('the svg has role img', cell.includes('role="img"'));
check('the visible title is first inside the svg', /<svg[^>]*><title>/.test(cell), cell.slice(0, 180));
check('the aria label names the change', cell.includes('aria-label="Equity change +10.0%'));
check('the percentage is text beside the shape', cell.includes('class="spark-pct up"') && cell.includes('+10.0%'));
const escaped = Sparkline.cell({ id: '"><script>', equity: [1, 2] }, dom);
check('the run id is escaped', !escaped.includes('<script>') && escaped.includes('&quot;&gt;&lt;script&gt;'));
check('a missing curve shows a dash, not a line',
  Sparkline.cell({ id: 'x' }, dom).includes('spark none') && !Sparkline.cell({ id: 'x' }, dom).includes('<svg'));
check('a losing curve gets the down class',
  Sparkline.cell({ id: 'd', equity: [1, 0.7] }, dom).includes('spark-line down'));

// A real-size budget: 400 curves of 240 points.
const many = Array.from({ length: 240 }, (_, i) => 1 + Math.sin(i / 9) * 0.2);
const table = Array.from({ length: 400 }, (_, i) => ({ id: String(i), equity: many }));
const t0 = process.hrtime.bigint();
const bigDomain = Sparkline.domain(table);
const html = table.map((run) => Sparkline.cell(run, bigDomain)).join('');
const ms = Number(process.hrtime.bigint() - t0) / 1e6;
check('400 sparklines of 240 points are built in one pass', html.length > 400 * 100);
check('400 sparklines stay under 400 ms', ms < 400, `${ms.toFixed(1)} ms`);

if (failed) {
  console.log(`fail ${failed}, pass ${passed}`);
  process.exit(1);
}
console.log(`pass ${passed} checks (400 x 240 sparklines in ${ms.toFixed(1)} ms)`);
