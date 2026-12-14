/* SVG chart builders for the registry dashboard. */
/* ------------------------------------------------------------------- chart */
function niceStep(span, target = 4) {
  if (!(span > 0)) return 1;
  const raw = span / target;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const norm = raw / mag;
  const mult = norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10;
  return mult * mag;
}

function equityChart(vals, color, label) {
  if (!vals || vals.length < 2) return `<div class="empty">No capital series</div>`;
  const narrow = window.innerWidth < 760;
  const W = narrow ? 380 : 720, H = narrow ? 168 : 220;
  const m = narrow ? { l: 42, r: 12, t: 12, b: 26 } : { l: 48, r: 16, t: 14, b: 24 };
  const fs = narrow ? 11.5 : 9.5;
  const min = Math.min(...vals), max = Math.max(...vals);
  const logScale = min > 0 && max / min > 6;
  const tf = (v) => (logScale ? Math.log10(v) : v);
  const inv = (v) => (logScale ? 10 ** v : v);
  const lo0 = logScale ? min : min - (max - min) * 0.15;
  const hi0 = logScale ? max : max + (max - min) * 0.1;
  const lo = logScale ? tf(lo0) : lo0, hi = logScale ? tf(hi0) : hi0;
  const pad = (hi - lo) * 0.06 || 0.01;
  const y = (v) => H - m.b - ((tf(v) - lo + pad) / (hi - lo + 2 * pad)) * (H - m.t - m.b);
  const x = (i) => m.l + (i / (vals.length - 1)) * (W - m.l - m.r);
  const span = inv(hi + pad) - inv(lo - pad);
  const step = niceStep(span, 5);
  const ticks = [];
  for (let t = Math.ceil(inv(lo - pad) / step) * step; t <= inv(hi + pad) + 1e-9 && ticks.length < 7; t += step) ticks.push(t);

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label || "capital curve")}" preserveAspectRatio="none">`;
  ticks.forEach((t) => {
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(t).toFixed(1)}" y2="${y(t).toFixed(1)}" stroke="var(--line-2)" stroke-width="1" stroke-dasharray="2 4" vector-effect="non-scaling-stroke"/>`;
    svg += `<text x="${m.l - 6}" y="${(y(t) + 3).toFixed(1)}" text-anchor="end" font-size="${fs}" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">${fnum(t, step < 0.01 ? 3 : 2)}×</text>`;
  });
  if (lo - pad <= 1 && hi + pad >= 1) {
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(1).toFixed(1)}" y2="${y(1).toFixed(1)}" stroke="var(--faint)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" opacity=".7"/>`;
  }
  for (let i = 0; i < vals.length; i += 12) {
    svg += `<text x="${x(i).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="${fs}" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">${2020 + Math.floor(i / 12)}</text>`;
  }
  const d = vals.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  svg += `<path d="${d}L${x(vals.length - 1).toFixed(1)},${H - m.b}L${x(0).toFixed(1)},${H - m.b}Z" fill="${color}" fill-opacity=".07" stroke="none"/>`;
  svg += `<path d="${d}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>`;
  svg += `<circle cx="${x(vals.length - 1).toFixed(1)}" cy="${y(vals[vals.length - 1]).toFixed(1)}" r="2.6" fill="${color}"/>`;
  svg += `</svg>`;
  return `<div class="chart">${svg}</div>`;
}

// Several capital curves on one axis. Each one is normalised to its own first
// point, so a v1.0.0 and a v1.4.0 with different starting equity are comparable;
// the buy & hold line is dashed because it pays no costs and is not a strategy.
function multiChart(series, label) {
  const usable = (series || []).filter((s) => s && s.vals && s.vals.length >= 2);
  if (!usable.length) return `<div class="empty">No capital series</div>`;
  const normalised = usable.map((s) => {
    const base = Number(s.vals[0]) || 1;
    return { ...s, vals: s.vals.map((v) => Number(v) / base) };
  });
  const all = normalised.flatMap((s) => s.vals);
  const min = Math.min(...all), max = Math.max(...all);
  const narrow = window.innerWidth < 760;
  const W = narrow ? 380 : 720, H = narrow ? 190 : 240;
  const m = narrow ? { l: 42, r: 12, t: 12, b: 26 } : { l: 48, r: 16, t: 14, b: 24 };
  const fs = narrow ? 11.5 : 9.5;
  const span = max - min || 0.01;
  const lo = min - span * 0.08, hi = max + span * 0.08;
  const y = (v) => H - m.b - ((v - lo) / (hi - lo)) * (H - m.t - m.b);
  const maxLen = Math.max(...normalised.map((s) => s.vals.length));
  const x = (i, len) => m.l + (i / (Math.max(len, 2) - 1)) * (W - m.l - m.r);
  const step = niceStep(hi - lo, 5);
  const ticks = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9 && ticks.length < 7; t += step) ticks.push(t);

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label || "capital comparison")}" preserveAspectRatio="none">`;
  ticks.forEach((t) => {
    // A tick at -1e-16 is zero; printing -0,00x reads like a real negative level.
    const shown = Math.abs(t) < step / 1000 ? 0 : t;
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(t).toFixed(1)}" y2="${y(t).toFixed(1)}" stroke="var(--line-2)" stroke-width="1" stroke-dasharray="2 4" vector-effect="non-scaling-stroke"/>`;
    svg += `<text x="${m.l - 6}" y="${(y(t) + 3).toFixed(1)}" text-anchor="end" font-size="${fs}" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">${fnum(shown, step < 0.01 ? 3 : 2)}×</text>`;
  });
  if (lo <= 1 && hi >= 1) {
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(1).toFixed(1)}" y2="${y(1).toFixed(1)}" stroke="var(--faint)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" opacity=".7"/>`;
  }
  for (let i = 0; i < maxLen; i += 12) {
    svg += `<text x="${x(i, maxLen).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="${fs}" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">${2020 + Math.floor(i / 12)}</text>`;
  }
  normalised.forEach((line) => {
    // Same index, same month: a shorter series ends where its data ends instead of
    // being stretched across the full axis and pretending to cover the extra months.
    const d = line.vals.map((v, i) => `${i ? "L" : "M"}${x(i, maxLen).toFixed(1)},${y(v).toFixed(1)}`).join("");
    svg += `<path d="${d}" fill="none" stroke="${line.color}" stroke-width="${line.dashed ? 1.6 : 2}" stroke-linejoin="round" stroke-linecap="round"${line.dashed ? ' stroke-dasharray="5 4"' : ""} vector-effect="non-scaling-stroke"/>`;
  });
  svg += `</svg>`;
  const legend = `<div class="chart-legend">${normalised.map((line) => `<span><i style="background:${line.color}"></i>${esc(line.label)}</span>`).join("")}</div>`;
  return `<div class="chart">${svg}</div>${legend}`;
}

// Best net PF per family. Bars share one axis and a 1.00 break-even line, so
// a family that loses money after costs is visible at a glance.
function familyChart(fams) {
  const rows = fams.map((fam) => {
    const ids = new Set(S.data.strategies.filter((s) => s.family === fam).map((s) => s.id));
    const runs = S.data.runs.filter((r) => ids.has(r.strategy_id));
    const best = Picks.bestRunOf(runs);
    return { fam, pf: Picks.pfValue(best), runs: runs.length };
  }).filter((row) => Number.isFinite(row.pf));
  if (!rows.length) return `<div class="empty">No family results</div>`;

  const W = 720, H = rows.length * 34 + 38;
  const m = { l: 126, r: 58, t: 12, b: 26 };
  const max = Math.max(1.2, ...rows.map((row) => row.pf)) * 1.08;
  const x = (v) => m.l + (v / max) * (W - m.l - m.r);
  const step = niceStep(max, 4);
  const ticks = [];
  for (let t = 0; t <= max + 1e-9 && ticks.length < 7; t += step) ticks.push(t);

  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Best net profit factor by family" preserveAspectRatio="none">`;
  ticks.forEach((t) => {
    svg += `<line x1="${x(t).toFixed(1)}" x2="${x(t).toFixed(1)}" y1="${m.t}" y2="${H - m.b}" stroke="var(--line-2)" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
    svg += `<text x="${x(t).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="9.5" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">${fnum(t, 2)}</text>`;
  });
  svg += `<line x1="${x(1).toFixed(1)}" x2="${x(1).toFixed(1)}" y1="${m.t}" y2="${H - m.b}" stroke="var(--faint)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" opacity=".8"/>`;
  rows.forEach((row, i) => {
    const y = m.t + i * 34 + 8;
    const good = row.pf >= 1;
    svg += `<text x="${m.l - 8}" y="${y + 10}" text-anchor="end" font-size="11" fill="var(--fg)" font-weight="550">${esc(row.fam)}</text>`;
    svg += `<rect x="${m.l}" y="${y}" width="${Math.max(1, x(row.pf) - m.l).toFixed(1)}" height="14" fill="${good ? "var(--accent)" : "var(--bad)"}" opacity=".9"/>`;
    svg += `<text x="${(x(row.pf) + 6).toFixed(1)}" y="${y + 10}" font-size="10" fill="var(--mut)" font-family="Cascadia Mono, Consolas, monospace">${fnum(row.pf, 3)}</text>`;
  });
  svg += `</svg>`;
  return `<div class="chart">${svg}</div>`;
}

// Failed gates counted across every saved run. A gate that could not run is
// not a failure; only pass === false is counted.
function gateFailureChart(rows) {
  if (!rows.length) return `<div class="empty">No saved run has a failed gate.</div>`;
  const W = 720, H = rows.length * 32 + 34;
  const m = { l: 172, r: 58, t: 12, b: 24 };
  const max = Math.max(1, ...rows.map((row) => row.count));
  const x = (v) => m.l + (v / max) * (W - m.l - m.r);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Failed gates across saved runs" preserveAspectRatio="none">`;
  svg += `<line x1="${m.l}" x2="${m.l}" y1="${m.t}" y2="${H - m.b}" stroke="var(--line-2)" stroke-width="1" vector-effect="non-scaling-stroke"/>`;
  rows.forEach((row, i) => {
    const y = m.t + i * 32 + 7;
    svg += `<text x="${m.l - 8}" y="${y + 10}" text-anchor="end" font-size="11" fill="var(--fg)" font-weight="550">${esc(GATE_LABEL[row.key] || row.key)}</text>`;
    svg += `<rect data-gate-failure="${esc(row.key)}" x="${m.l}" y="${y}" width="${Math.max(1, x(row.count) - m.l).toFixed(1)}" height="14" fill="var(--bad)" opacity=".86"/>`;
    svg += `<text x="${(x(row.count) + 6).toFixed(1)}" y="${y + 10}" font-size="10" fill="var(--mut)" font-family="Cascadia Mono, Consolas, monospace">${fint(row.count)}</text>`;
  });
  svg += `</svg>`;
  return `<div class="chart">${svg}</div>`;
}

