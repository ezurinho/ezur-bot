/* BTC Quant — research registry dashboard (vanilla, no build step) */

const S = {
  data: null,
  results: null,
  error: null,
  filters: { corridor: "", verdict: "", q: "" },
  compare: { strategy: "", for: "", picked: new Set() },
  logFilter: "all",
  byStrategy: null,
};
let currentWfFolds = [];
let wfLimit = "all";
function visibleWfFolds() {
  const keep = wfLimit === "5" || wfLimit === "10" ? Number(wfLimit) : currentWfFolds.length;
  return currentWfFolds.slice(Math.max(0, currentWfFolds.length - keep));
}

const $ = (sel) => document.querySelector(sel);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fnum = (v, d = 2) => (v === null || v === undefined || Number.isNaN(Number(v)) ? "—" : Number(v).toLocaleString("en-US", { maximumFractionDigits: d, useGrouping: true }));
const fint = (v) => (v === null || v === undefined ? "—" : Math.round(Number(v)).toLocaleString("en-US", { useGrouping: true }));
const fpct = (v, d = 1) => (v === null || v === undefined ? "—" : `${Number((Number(v) * 100).toFixed(d))}%`);
const fsigned = (v, d = 2) => (v === null || v === undefined ? "—" : `${Number(v) >= 0 ? "+" : ""}${Number(Number(v).toFixed(d))}`);

const VERDICT_ES = { APPROVED: "Approved", INCONCLUSIVE: "Inconclusive", REJECTED: "Rejected" };
const PORT = { donchian_breakout: "Donchian", ema_state: "EMA", zscore_fade: "Reversion", orb_session: "ORB" };
const VERDICT_TAG = { APPROVED: "Approved", INCONCLUSIVE: "Inconclusive", REJECTED: "Rejected" };

const GATE_LABEL = {
  pf_net: "Net PF", pf_ci_low: "95% CI PF (lower)", t_stat: "t-stat", trades: "Trades",
  cost_stress_2x: "2× cost", mdd_budget: "MDD vs budget", funding: "Funding",
  pbo: "PBO", dsr: "DSR", minbtl: "MinBTL", wfa: "Trades per fold",
  benchmark_alpha: "Alpha vs B&H", plateau: "Plateau ±20%",
};
// The saved runs carry these twelve gates. Plateau belongs to the runner
// artifact and is not part of the registry coverage.
const SAVED_GATE_KEYS = [
  "pf_net", "pf_ci_low", "t_stat", "trades", "cost_stress_2x", "mdd_budget",
  "funding", "pbo", "dsr", "minbtl", "wfa", "benchmark_alpha",
];
const OP_DEFAULT = { pbo: "≤", dsr: "≥", minbtl: "≤", wfa: "≥", mdd_budget: "≥", trades: "≥", t_stat: "≥", pf_net: ">", pf_ci_low: ">", cost_stress_2x: ">" };

const PAGE = {
  summary: ["Summary", "Cycle status, verdicts and pipeline gaps"],
  strategies: ["Strategies", "Hypotheses, rules and registered versions"],
  runs: ["Runs", "Append-only registry of backtests with their gates"],
  compare: ["Compare", "Variants of a strategy against buy & hold"],
  runner: ["Runner", "Deterministic artifacts: spec → result.json, no invented numbers"],
  events: ["Events", "Auditable log: appended, never edited"],
  project: ["Project", "Dataset, artifacts and API contract"],
};

/* ------------------------------------------------------------------ helpers */
function strategyOf(id) { return (S.data?.strategies || []).find((s) => s.id === id); }
function cycleOf(id) { return (S.data?.cycles || []).find((c) => c.id === id); }
function runsOf(sid) { return (S.byStrategy && S.byStrategy[sid]) || []; }
function bestRun(sid) { return Picks.bestRunOf(runsOf(sid)); }

function counts() {
  const c = { APPROVED: 0, INCONCLUSIVE: 0, REJECTED: 0 };
  (S.data?.runs || []).forEach((r) => { c[r.verdict] = (c[r.verdict] || 0) + 1; });
  return c;
}

function verdictOfStrategy(sid) {
  const rs = runsOf(sid);
  if (!rs.length) return "INCONCLUSIVE";
  if (rs.some((r) => r.verdict === "APPROVED")) return "APPROVED";
  if (rs.every((r) => r.verdict === "REJECTED")) return "REJECTED";
  return "INCONCLUSIVE";
}

function vtag(v) {
  return `<span class="vtag ${esc(v)}"><span class="dot"></span>${esc(VERDICT_TAG[v] || v)}</span>`;
}
function fileTag(ok) {
  return `<span class="vtag ${ok ? "APPROVED" : "REJECTED"}"><span class="dot"></span>${ok ? "Verified" : "Missing"}</span>`;
}
function pill(v) {
  return `<span class="pill ${esc(v)}"><span class="dot"></span>${esc(VERDICT_ES[v] || v)}</span>`;
}

function gateFormat(key, g) {
  const isPct = key === "mdd_budget" || key === "benchmark_alpha";
  const isInt = key === "trades" || key === "wfa";
  const isYears = key === "minbtl";
  const fmt = (v) => (isPct ? `${v < 0 ? "−" : ""}${fpct(Math.abs(v))}` : isInt ? fint(v) : isYears ? `${fnum(v, 1)} years` : fnum(v, 2));
  if (typeof g.value !== "number") {
    const THRESH = { required: "oblig.", "±20%": "±20%" };
    const VAL = {
      included: "Included", excluded: "Absent", pending: "Pending",
      "n/a (intraday)": "not applicable",
      "plano": "flat", "pico aislado": "isolated peak",
    };
    const known = VAL[String(g.value)];
    const val = known || esc(g.value);
    const lim = THRESH[String(g.threshold)] || (known ? "oblig." : esc(g.threshold));
    return { val, lim };
  }
  const op = g.op === ">=" ? "≥" : g.op === ">" ? ">" : g.op === "≤" ? "≤" : (OP_DEFAULT[key] || "=");
  const limVal = key === "mdd_budget" ? `−${fpct(Math.abs(g.threshold))}` : fmt(g.threshold);
  return { val: fmt(g.value), lim: `${op} ${limVal}` };
}

function gateRow(key, g) {
  if (!g) return "";
  const { val, lim } = gateFormat(key, g);
  const state = g.pass ? "pass" : "fail";
  return `<div class="gate ${state}">
    <span class="name">${esc(GATE_LABEL[key] || key)}</span>
    <span class="val">${val}</span>
    <span class="lim">${lim}</span>
    <span class="mark" aria-label="${g.pass ? "pass" : "fail"}"></span>
  </div>`;
}

function gatesBlock(gates, keys) {
  if (!gates) return `<div class="empty">No gates recorded</div>`;
  const k = keys || Object.keys(gates);
  return `<div class="gates">
    <div class="gate head"><span class="name">Gate</span><span class="val">Value</span><span class="lim">Threshold</span><span></span></div>
    ${k.map((key) => gateRow(key, gates[key])).join("")}
  </div>`;
}

function failPhrase(key, g) {
  const v = fnum(g.value, 2);
  const t = fnum(g.threshold, 2);
  if (key === "pbo") return `PBO ${v} > ${t}`;
  if (key === "dsr") return `DSR ${v} < ${t}`;
  if (key === "minbtl") return `MinBTL ${fnum(g.value, 2)} years > ${fnum(g.threshold, 2)} available`;
  if (key === "wfa") return `${fnum(g.value, 1)} trades by fold < ${fint(g.threshold)}`;
  return `${GATE_LABEL[key] || key} ${v}`;
}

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

/* -------------------------------------------------------------------- views */
function registryAgeDays(createdAt, now = Date.now()) {
  const at = Date.parse(createdAt || "");
  if (!Number.isFinite(at)) return null;
  return Math.max(0, Math.floor((now - at) / 86400000));
}

function viewResumen() {
  const d = S.data;
  const c = counts();
  const cycle = d.cycles[0] || {};
  const gates = Object.entries(cycle.gates || {});
  const failing = gates.filter(([, g]) => g.pass === false);
  const rows = d.runs.slice(0, 6);
  const age = registryAgeDays(d.runs[0]?.created_at);
  const ageText = age === null ? "—" : `${age} d`;
  const fams = [...new Set(d.strategies.map((s) => s.family))];
  const cycleName = cycle.name && !/^(ciclo|cycle)/i.test(cycle.name) ? ` · ${cycle.name}` : "";
  const cycleLabel = String(cycle.id || "").replace(/^CYCLE-/i, "");

  const why = !gates.length
    ? "No gates registered for this cycle."
    : !failing.length
      ? `All ${gates.length} cycle gates pass.`
      : failing.length === gates.length
        ? `None of the ${gates.length} cycle gates pass.`
        : `${failing.length} of ${gates.length} gates fail: ${failing.map(([k]) => GATE_LABEL[k] || k).join(", ")}.`;
  const whyNote = failing.length && cycle.wfa_total_trades
    ? `Walk-forward: ${cycle.wfa_total_trades} trades OOS into ${cycle.wfa_folds} folds. No statistical power.`
    : "";

  const famRow = (fam) => {
    const sts = d.strategies.filter((s) => s.family === fam);
    const rs = d.runs.filter((r) => sts.some((s) => s.id === r.strategy_id));
    const best = rs.slice().sort((a, b) => b.metrics.pf_net - a.metrics.pf_net)[0];
    const tfs = [...new Set(sts.map((s) => s.timeframe))].join("/");
    return `<tr class="click" data-strategy="${esc(sts[0]?.id || "")}" role="link" tabindex="0" aria-label="Open strategy ${esc(sts[0]?.id || "")}">
      <td><span class="strong">${esc(fam)}</span></td>
      <td class="tf mono faint">${esc(tfs)}</td>
      <td class="num">${rs.length}</td>
      <td class="num">${fnum(best?.metrics.pf_net, 3)}</td>
      <td>${vtag(best ? best.verdict : "INCONCLUSIVE")}</td>
    </tr>`;
  };

  return `
  <section class="band ${esc(cycle.verdict || "INCONCLUSIVE")}">
    <div class="band-main">
      <div class="kicker">Cycle <b>${esc(cycleLabel || "—")}</b>${esc(cycleName)}</div>
      <div class="state"><span class="dot"></span>${esc(VERDICT_ES[cycle.verdict] || "NO CYCLE")}</div>
      <p class="why">${why}${whyNote ? `<span class="why-note">${esc(whyNote)}</span>` : ""}</p>
    </div>
    <dl class="band-stats">
      <div><dt class="k">Approved</dt><dd class="v ${c.APPROVED ? "ok" : ""}">${fint(c.APPROVED)}</dd><dd class="n">of ${d.runs.length}</dd></div>
      <div><dt class="k">Inconclusive</dt><dd class="v mid">${fint(c.INCONCLUSIVE)}</dd><dd class="n">no power</dd></div>
      <div><dt class="k">Rejected</dt><dd class="v bad">${fint(c.REJECTED)}</dd><dd class="n">PF, cost or MDD</dd></div>
      <div><dt class="k">Registry age</dt><dd class="v">${esc(ageText)}</dd><dd class="n">since latest run</dd></div>
    </dl>
  </section>

  <div class="duo even fit" style="margin-top:14px">
    <section class="card">
      <header><h3>Cycle gates</h3></header>
      <div class="chips-gates">${gates.map(([k, g]) => gateChip(k, g)).join("")}</div>
      <p class="foot-note">The runner computes them from history; the model can only cite them.</p>
    </section>
    <section class="card">
      <header><h3>Validation</h3><span class="meta">${pipelineCount().done} of ${pipelineSteps().length} steps</span></header>
      ${pipelineBar()}
    </section>
  </div>

  <div class="section"><h2>Diagnostics</h2><span class="meta">saved runs · counts only</span></div>
  <div class="card" style="margin-bottom:12px" data-gate-coverage-card>
    <header><h3>Gate coverage</h3><span class="meta">saved runs · ${SAVED_GATE_KEYS.length} gates</span></header>
    <p class="hint">Each bar counts saved runs. Gray means the gate has no data. A gate with no data is not a pass.</p>
    ${Coverage.chart(Coverage.points(d.runs, SAVED_GATE_KEYS), GATE_LABEL)}
  </div>

  <div class="card" style="margin-bottom:12px" data-gate-failure-card>
    <header><h3>Why runs fail</h3><span class="meta">failed gates · ${d.runs.length} saved runs</span></header>
    <p class="hint">Each bar counts saved runs where that gate failed. A gate that could not run is not counted.</p>
    ${gateFailureChart(Picks.gateFailures(d.runs))}
  </div>

  <div class="card" style="margin-bottom:12px" data-risk-map>
    <header><h3>Risk map</h3><span class="meta">net PF · max drawdown</span></header>
    <p class="hint">Each dot is a saved run. Right is a deeper max drawdown. Above the dashed line is a net PF over 1.00. A missing number is not drawn.</p>
    ${Risk.chart(Risk.points(d.runs))}
  </div>

  <div class="card" style="margin-bottom:12px" data-underwater-card>
    <header><h3>Underwater time</h3><span class="meta">months below the prior high</span></header>
    <p class="hint">Depth is not duration. Each bar starts at a saved monthly equity peak and ends when the curve gets back to that high. A long shallow dip stays visible.</p>
    ${Underwater.chart(Underwater.points(d.runs))}
  </div>

  <div class="card" style="margin-bottom:12px" data-month-spread-card>
    <header><h3>Month spread</h3><span class="meta">monthly returns across saved runs</span></header>
    <p class="hint">Each month is one step in a saved equity curve. The chart pools every run, so a single good month cannot hide a losing one. A curve with fewer than two points is not drawn.</p>
    ${Months.chart(Months.points(d.runs))}
  </div>

  <div class="section"><h2>Tested families</h2><span class="meta">${fint(d.project?.dataset?.rows)} 5m bars</span></div>
  <div class="card" style="margin-bottom:12px">
    <header><h3>Best net PF by family</h3><span class="meta">1.00 = break-even</span></header>
    ${familyChart(fams)}
  </div>
  <div class="card table-wrap">
    <table class="table">
      <thead><tr><th>Family</th><th class="tf">TF</th><th class="num">Runs</th><th class="num">Best PF</th><th>Verdict</th></tr></thead>
      <tbody>${fams.map(famRow).join("")}</tbody>
    </table>
  </div>

  <div class="section"><h2>Latest runs</h2><a href="#/runs" class="meta">See all</a></div>
  <div class="card table-wrap">
    <table class="table">
      <thead><tr><th>Run</th><th class="num">Trades</th><th class="num">Net PF</th><th class="num">t-stat</th><th>Verdict</th></tr></thead>
      <tbody>${rows.map(runRow).join("")}</tbody>
    </table>
  </div>`;
}

/* Gates as compact chips: one line instead of a table header plus four rows. */
function gateChip(key, g) {
  const { val, lim } = gateFormat(key, g);
  return `<span class="gchip ${g.pass ? "pass" : "fail"}" title="${esc(GATE_LABEL[key] || key)}: ${g.pass ? "pass" : "fail"}">
    <i></i><b>${esc(GATE_LABEL[key] || key)}</b><span class="num">${val}</span><em>${lim}</em>
  </span>`;
}

/* Validation pipeline as twelve segments instead of twelve rows. */
function pipelineSteps() {
  const d = S.data;
  const cyc = d.cycles[0] || {};
  const gaps = d.project?.dataset?.gaps;
  const wfaOk = (cyc.wfa_min_trades || 0) >= 30;
  const results = S.results?.results || [];
  const r0 = results.slice().sort((a, b) => (b.metrics?.all?.pf_net || 0) - (a.metrics?.all?.pf_net || 0))[0] || {};
  const val = S.results?.validation || {};
  const ver = S.results?.verification || {};
  const plateau = r0.robustness?.perturbation;
  const reg = r0.robustness?.regimes;
  const bench = r0.benchmark || {};
  const hasBootstrap = !!r0.metrics?.all?.pf_ci95;
  const benchOk = bench.alpha_annual != null && bench.ci95 && bench.ci95[0] > 0;
  return [
    ["SPEC", `${results.length} specs against schema`, results.length ? "done" : "missing"],
    ["DATA", gaps === 0 ? "verified integrity" : `${fint(gaps)} gaps`, gaps === 0 ? "done" : "fail"],
    ["COST", "fees + spread + funding in R", "done"],
    ["BACKTEST", ver && !ver.failures ? `${d.runs.length} runs ${ver.checked}/${ver.checked} play`
      : `${d.runs.length} runs`, "done"],
    ["PBO", `${fnum(cyc.pbo, 3)} vs 0,20`, cyc.pbo <= 0.2 ? "done" : "fail"],
    ["DSR", `${fnum(cyc.dsr, 3)} vs 0,95`, cyc.dsr >= 0.95 ? "done" : "fail"],
    ["ROBUSTNESS", plateau ? "plateau ±10% / ±20%" : "no disturbance artifact",
     plateau ? (plateau.pass ? "done" : "fail") : "missing"],
    ["MONTE CARLO", hasBootstrap ? "PF block bootstrap" : "stationary bootstrap pending",
     hasBootstrap ? "done" : "missing"],
    ["REGIMES", reg ? (reg.concentrated ? "edge only in some sections" : "edge in all sections")
      : "no segmentation recorded",
     reg ? (reg.concentrated ? "fail" : "done") : "missing"],
    ["WFA", `${cyc.wfa_folds || 0} folds ${cyc.wfa_total_trades || 0} trades OOS`,
     wfaOk ? "done" : (cyc.wfa_folds ? "fail" : "missing")],
    ["BENCHMARK", bench.alpha_annual == null ? "alpha vs BTC pending"
      : `alpha ${fsigned(bench.alpha_annual * 100, 1)}% vs BTC`,
     bench.alpha_annual == null ? "missing" : (benchOk ? "done" : "fail")],
    ["DRY-RUN", results.length ? "validated spec and admitted cost" : "not started",
     results.length ? "done" : "missing"],
  ];
}

function pipelineCount() {
  const n = { done: 0, fail: 0, partial: 0, missing: 0 };
  pipelineSteps().forEach(([, , st]) => n[st]++);
  return n;
}

function pipelineBar() {
  const steps = pipelineSteps();
  const n = pipelineCount();
  const pending = steps.filter(([, , st]) => st === "missing").map(([name]) => name);
  return `
  <div class="segments" role="img" aria-label="${n.done} of ${steps.length} steps done, ${n.fail} fail, ${n.missing} pending">
    ${steps.map(([name, note, st]) => `<span class="seg ${st}" title="${esc(name)} · ${esc(note)}"></span>`).join("")}
  </div>
  <div class="seg-legend">
    <span class="ok"><i></i>${n.done} done</span>
    ${n.fail ? `<span class="bad"><i></i>${n.fail} fail</span>` : ""}
    ${n.partial ? `<span class="mid"><i></i>${n.partial} partial</span>` : ""}
    ${n.missing ? `<span class="none"><i></i>${n.missing} pending</span>` : ""}
  </div>
  <p class="foot-note">${pending.length ? `Missing: ${pending.join(", ")}.` : "Pipeline completo."}</p>`;
}

function runRow(r) {
  const m = r.metrics || {};
  return `<tr class="click" data-run="${esc(r.id)}" role="link" tabindex="0" aria-label="Open run ${esc(r.label)}">
    <td class="id"><span class="row-link">${esc(r.label)}</span><div class="sub">${esc(r.strategy_id)} · v${esc(r.version)}<span class="sub-tf"> · ${esc(r.params?.bar || "")}</span></div></td>
    <td class="num">${fint(m.n)}</td>
    <td class="num">${fnum(m.pf_net, 3)}</td>
    <td class="num">${fsigned(m.t_stat, 2)}</td>
    <td>${vtag(r.verdict)}</td>
  </tr>`;
}

function viewEstrategias() {
  const rows = S.data.strategies.map((s) => {
    const rs = runsOf(s.id);
    const b = bestRun(s.id);
    return `<tr class="click" data-strategy="${esc(s.id)}" role="link" tabindex="0" aria-label="Open strategy ${esc(s.name)}">
      <td><span class="row-link strong">${esc(s.name)}</span><div class="sub">${esc(s.id)} · ${rs.length} runs</div></td>
      <td><span class="chip">${esc(s.family)}</span> <span class="chip strong">${esc(s.timeframe)}</span></td>
      <td class="num">${fnum(b?.metrics.pf_net, 3)}</td>
      <td>${vtag(verdictOfStrategy(s.id))}</td>
    </tr>`;
  }).join("");
  return `<div class="card table-wrap"><table class="table">
    <thead><tr><th>Strategy</th><th>Class</th><th class="num">Best PF</th><th>Verdict</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

function viewEstrategia(id) {
  const s = strategyOf(id);
  if (!s) return `<div class="empty">Unregistered strategy</div>`;
  const rs = runsOf(id);
  const sparkDomain = Sparkline.domain(rs);
  return `
  <div class="detail-head">
    <div><h2>${esc(s.name)}</h2><div class="meta">${esc(s.id)} · created ${esc((s.created_at || "").slice(0, 10))}</div></div>
    <div>${pill(verdictOfStrategy(id))}</div>
  </div>
  <div class="duo even" style="margin-top:16px">
    <section class="card prose">
      <div class="k">Economic hypothesis</div><p>${esc(s.hypothesis)}</p>
      <div class="k">Rules</div><p>${esc(s.rules)}</p>
    </section>
    <section class="card prose">
      <div class="k">Residual risks</div><p>${esc(s.risks)}</p>
      <div class="k">Registered versions</div><p class="muted">${esc(verdictSummary(rs))}</p>
    </section>
  </div>
  <div class="section"><h2>Runs for this strategy</h2><span class="meta">${rs.length}</span></div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Run</th><th class="spark-col">Shape</th><th class="tf">TF</th><th class="num">Trades</th><th class="num">Net PF · 95% CI</th><th class="num tstat">t-stat</th><th>Verdict</th></tr></thead>
    <tbody>${rs.map((r) => `<tr class="click" data-run="${esc(r.id)}" role="link" tabindex="0" aria-label="Open run ${esc(r.label)}">
      <td class="id"><span class="row-link">${esc(r.label)}</span><div class="sub">v${esc(r.version)}</div></td><td class="spark-col">${Sparkline.cell(r, sparkDomain)}</td><td class="mono faint tf">${esc(r.params.bar)}</td>
      <td class="num">${fint(r.metrics.n)}</td>
      <td class="num">${fnum(r.metrics.pf_net, 3)}<div class="sub">${fnum(r.metrics.pf_ci95[0], 2)} – ${fnum(r.metrics.pf_ci95[1], 2)}</div></td>
      <td class="num tstat">${fsigned(r.metrics.t_stat, 2)}</td><td>${vtag(r.verdict)}</td></tr>`).join("")}</tbody>
  </table></div>`;
}

function viewCorridas() {
  const f = S.filters;
  let rs = S.data.runs.slice();
  if (f.corridor) rs = rs.filter((r) => r.strategy_id === f.corridor);
  if (f.verdict) rs = rs.filter((r) => r.verdict === f.verdict);
  if (f.q) {
    const q = f.q.toLowerCase();
    rs = rs.filter((r) => `${r.id} ${r.label} ${r.strategy_id}`.toLowerCase().includes(q));
  }
  const opts = S.data.strategies.map((s) => `<option value="${esc(s.id)}" ${f.corridor === s.id ? "selected" : ""}>${esc(s.id)}</option>`).join("");
  const sparkDomain = Sparkline.domain(rs);
  const rows = rs.map((r) => {
    const m = r.metrics;
    return `<tr class="click" data-run="${esc(r.id)}" role="link" tabindex="0" aria-label="Open run ${esc(r.label)}">
      <td class="id"><span class="row-link">${esc(r.label)}</span><div class="sub">${esc(r.strategy_id)} · ${esc(r.params.bar)} · N=${esc(r.params.N ?? r.params.fast ?? r.params.range_bars ?? "—")}</div></td>
      <td class="spark-col">${Sparkline.cell(r, sparkDomain)}</td>
      <td class="num">${fnum(m.pf_net, 3)}<div class="sub">${fnum(m.pf_ci95[0], 2)} – ${fnum(m.pf_ci95[1], 2)}</div></td>
      <td class="num">${fsigned(m.t_stat, 2)}</td>
      <td class="num">${fpct(m.mdd)}</td>
      <td>${vtag(r.verdict)}</td>
    </tr>`;
  }).join("");
  return `
  <div class="toolbar">
    <select id="f-strategy" aria-label="Strategy"><option value="">All strategies</option>${opts}</select>
    <select id="f-verdict" aria-label="Verdict">
      <option value="">All verdicts</option>
      ${["APPROVED", "INCONCLUSIVE", "REJECTED"].map((v) => `<option value="${v}" ${f.verdict === v ? "selected" : ""}>${VERDICT_TAG[v]}</option>`).join("")}
    </select>
    <input type="text" id="f-q" placeholder="Search" value="${esc(f.q)}" aria-label="Search">
    <span class="count">${rs.length} of ${S.data.runs.length}</span>
  </div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Run</th><th class="spark-col">Shape</th><th class="num">Net PF · 95% CI</th><th class="num">t-stat</th><th class="num">MDD</th><th>Verdict</th></tr></thead>
    <tbody>${rows || `<tr><td colspan="6" class="empty">No runs with that filter</td></tr>`}</tbody>
  </table></div>`;
}

function viewComparar() {
  const choices = [...new Set(S.data.strategies.map((s) => s.id))]
    .filter((id) => runsOf(id).length >= 2);
  if (!choices.length) {
    return `<div class="card empty-card"><p class="k">No variants to compare</p>
      <p class="muted">At least one strategy with two registered versions is required.</p>
      <p><a class="btn small" href="#/runs">See all runs</a></p></div>`;
  }
  const current = choices.includes(S.compare.strategy) ? S.compare.strategy : choices[0];
  const runs = runsOf(current).slice().sort((a, b) =>
    String(a.version || "").localeCompare(String(b.version || ""), undefined, { numeric: true }));
  if (S.compare.for !== current) {
    S.compare.for = current;
    S.compare.strategy = current;
    // One run per version: nine grid variants of v1.0.0 on one axis is noise.
    // When the runner has a canonical spec for a version, use its label (the
    // registry adds a grid prefix such as 1d_donchian_40); never default to an
    // arbitrary grid point like 1d_donchian_10.
    const specs = S.results?.specs || [];
    const canonicalFor = (version) => {
      const spec = specs.find((s) => s.id === current && s.version === version);
      if (!spec || !spec.label) return null;
      const tail = String(spec.label).split("_").pop();
      return runs.find((r) => r.version === version
        && (r.label === spec.label || (tail && String(r.label).endsWith(`_${tail}`)))) || null;
    };
    const byVersion = new Map();
    for (const r of runs) {
      const canonical = canonicalFor(r.version);
      if (canonical) { byVersion.set(r.version, canonical); continue; }
      const previous = byVersion.get(r.version);
      if (!previous || String(r.created_at || "") > String(previous.created_at || "")) {
        byVersion.set(r.version, r);
      }
    }
    S.compare.picked = new Set([...byVersion.values()].map((r) => r.id));
  }
  const picked = runs.filter((r) => S.compare.picked.has(r.id));
  const colors = ["var(--c1)", "var(--c1-2)", "var(--ok)", "var(--mid)", "var(--bad)", "var(--mut)"];
  const series = picked.map((r, i) => ({
    label: `v${r.version} · ${r.label}`, vals: r.equity, color: colors[i % colors.length],
  }));
  const bh = S.results?.benchmark;
  if (bh && Array.isArray(bh.equity) && bh.equity.length >= 2) {
    series.push({ label: "BTC buy & hold", vals: bh.equity, color: "var(--faint)", dashed: true });
  }
  const opts = choices.map((id) => `<option value="${esc(id)}" ${id === current ? "selected" : ""}>${esc(id)}</option>`).join("");
  const rows = runs.map((r) => {
    const m = r.metrics || {};
    const on = S.compare.picked.has(r.id);
    return `<tr class="${on ? "" : "faint"}">
      <td><label class="cmp-pick"><input type="checkbox" data-cmp-run="${esc(r.id)}" ${on ? "checked" : ""}> <span class="mono">v${esc(r.version)}</span> ${esc(r.label)}</label></td>
      <td class="num">${fint(m.n)}</td>
      <td class="num">${fnum(m.pf_net, 3)}</td>
      <td class="num">${fsigned(m.t_stat, 2)}</td>
      <td class="num">${fpct(m.mdd)}</td>
      <td class="num">${fnum(m.sharpe, 2)}</td>
      <td>${vtag(r.verdict)}</td>
    </tr>`;
  }).join("");
  const bhCard = bh && !bh.error
    ? `<section class="card">
        <header><h3>BTC buy & hold</h3><span class="meta">benchmark · ${esc(bh._file || "study_results.json")}</span></header>
        <div class="extras">
          <span><b>CAGR</b> ${fpct(bh.cagr)}</span>
          <span><b>Sharpe</b> ${fnum(bh.sharpe, 2)}</span>
          <span><b>MDD</b> ${fpct(bh.mdd)}</span>
          <span><b>Price</b> ${fnum(bh.first, 2)} → ${fnum(bh.last, 2)} USD</span>
        </div>
        <p class="foot-note">Buy and hold, with no costs or funding. It is a reference, not an approved strategy.</p>
      </section>`
    : `<section class="card"><header><h3>BTC buy & hold</h3></header><p class="foot-note">No benchmark in cache: regenerate <b class="mono">research/study_costs.py</b>.</p></section>`;
  return `
  <div class="toolbar">
    <select id="cmp-strategy" aria-label="Strategy to compare">${opts}</select>
    <span class="count">${picked.length} of ${runs.length} variants</span>
  </div>
  <div class="card">
    <header><h3>Normalized capital</h3><span class="meta">first point = 1</span></header>
    ${multiChart(series, `${current} comparison`)}
    <p class="foot-note">Each variant is normalised in its first month. The dashed line is BTC buy & hold; it pays no costs.</p>
  </div>
  <div class="section"><h2>Variant metrics</h2><span class="meta">${runs.length} versions</span></div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Variant</th><th class="num">Trades</th><th class="num">Net PF</th><th class="num">t-stat</th><th class="num">MDD</th><th class="num">Sharpe</th><th>Verdict</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>
  <div class="section"><h2>Benchmark</h2></div>
  ${bhCard}`;
}

function viewCorrida(id) {
  const r = S.data.runs.find((x) => x.id === id);
  if (!r) return `<div class="card empty-card">
    <p class="k">Run not recorded</p>
    <p class="muted">No run exists with id <b class="mono">${esc(id)}</b> in this registry.</p>
    <p><a class="btn small" href="#/runs">See all runs</a></p>
  </div>`;
  const s = strategyOf(r.strategy_id);
  const cyc = cycleOf(r.cycle_id);
  // The registry row is the source of truth; the runner artefact fills in metrics
  // the row does not carry (time_in_market arrived after the row was written).
  const art = (S.results?.results || []).find(
    (a) => a.spec_id === r.strategy_id && a.version === r.version);
  const m = { ...(art?.metrics?.all || {}), ...r.metrics };
  const extras = [
    ["Sharpe", fnum(m.sharpe, 2)],
    ["Win rate", fpct(m.win)],
    ["Years", fnum(m.years, 2)],
    // Exposure: What fraction of the time the book was inside. A high PF with
    // 5% exposure leaves the capital idle, and without this data it is not seen.
    ["Time in market", m.time_in_market == null ? "—" : fpct(m.time_in_market)],
    ["Trades per year", fnum(m.trades_per_year, 1)],
    ["R per year", `${fsigned(m.r_per_year, 2)} R`],
    ["Median stop", fpct(m.stop_frac_median, 2)],
    ["Expectancy", `${fsigned(m.exp_net_r, 3)} R`],
    ["With 2× cost", `${fsigned(m.exp_stress_r, 3)} R`],
  ].filter(([, v]) => v != null && v !== "—" && !/NaN|undefined/.test(v));
  return `
  <div class="detail-head">
    <div><h2>${esc(r.label)}</h2><div class="meta">${esc(r.id)} · v${esc(r.version)} · ${esc((r.created_at || "").replace("T", " ").replace("Z", " UTC"))}</div></div>
    <div>${pill(r.verdict)}</div>
  </div>
  <div class="detail-tools">
    <a class="btn small ghost" href="#/strategies/${esc(r.strategy_id)}">← ${esc(s?.name || r.strategy_id)}</a>
    <a class="btn small ghost" href="#/runs">All runs</a>
    <span class="spacer"></span>
    <span class="chip">${esc(r.params.bar)}</span>
    <span class="chip">${esc(s?.family || "")}</span>
  </div>

  <section class="card">
    <header><h3>Result</h3><span class="meta">${esc(r.params.bar)} · ${fnum(r.costs?.rt_bps, 2)} bps RT</span></header>
    ${gatesBlock(r.gates, ["pf_net", "pf_ci_low", "t_stat", "trades", "cost_stress_2x", "mdd_budget", "funding"])}
    <div class="extras">
      ${extras.map(([k, v]) => `<span><b>${esc(k)}</b> ${esc(v)}</span>`).join("")}
    </div>
    <p class="foot-note">Cycle <b class="mono">${esc(r.cycle_id)}</b>: PBO ${fnum(cyc?.pbo, 2)} · DSR ${fnum(cyc?.dsr, 2)} · ${cyc?.verdict === "REJECTED" ? "approval blocked" : "valid cycle"}.</p>
  </section>

  <div class="section"><h2>Capital curve</h2><span class="meta">monthly · 0.5% risk per trade</span></div>
  <section class="card">
    ${equityChart(r.equity, "var(--c1)", r.id)}
    <div class="chart-legend">
      <span><i style="background:var(--c1)"></i>capital (×)</span>
      <span>Funding ${m.funding_r ? `${fnum(m.funding_r, 3)} R/trade` : "not included"}</span>
    </div>
  </section>

  <details class="fold">
    <summary>Parameters, costs and artifacts</summary>
    <div class="trio">
      <section><h4>Parameters</h4><pre class="code">${esc(JSON.stringify(r.params, null, 2))}</pre></section>
      <section><h4>Costs</h4><pre class="code">${esc(JSON.stringify(r.costs, null, 2))}</pre></section>
      <section><h4>Artifacts</h4><pre class="code">${esc(JSON.stringify(r.artifacts, null, 2))}</pre></section>
    </div>
    ${r.notes ? `<p class="hint">${esc(r.notes)}</p>` : ""}
  </details>`;
}

function viewLog() {
  const f = S.logFilter;
  const ev = S.data.events.filter((e) => f === "all" || e.type === f);
  const types = ["all", ...new Set(S.data.events.map((e) => e.type))];
  return `
  <div class="toolbar">
    ${types.map((t) => `<button class="btn small ghost ${f === t ? "on" : ""}" data-log="${esc(t)}">${t === "all" ? "All" : esc(t)}</button>`).join("")}
    <span class="count">${ev.length} events</span>
  </div>
  <div class="card">
    ${ev.length ? ev.map((e, i) => {
      const stamp = String(e.ts).replace("T", " ").replace("Z", "");
      const day = stamp.slice(0, 10), clock = stamp.slice(11);
      const prev = i ? String(ev[i - 1].ts).replace("T", " ").replace("Z", "").slice(0, 10) : null;
      const when = day === prev ? esc(clock.slice(0, 5)) : esc(stamp);
      return `<div class="logrow${e.run_id ? " link" : ""}"${e.run_id ? ` data-run="${esc(e.run_id)}" role="link" tabindex="0"` : ""}>
      <div class="ts${day === prev ? " hms" : ""}">${when}</div>
      <div class="actor">${esc(e.actor)}</div>
      <div class="msg${e.message.length > 160 ? " clamp" : ""}"${e.message.length > 160 ? ` title="${esc(e.message)}"` : ""}>${esc(e.message)}</div>
    </div>`;
    }).join("") : `<div class="empty">No events</div>`}
  </div>`;
}

function viewProyecto() {
  const p = S.data.project || {};
  const ds = p.dataset || {};
  const files = S.data.files || [];
  return `
  <div class="duo even fit">
    <section class="card">
      <header><h3>Dataset</h3><span class="mono faint" style="font-size:11px">${esc(ds.instrument)}</span></header>
      <div class="stack">
        <div><div class="k">Source</div><div class="v">${esc(ds.source)}</div></div>
        <div><div class="k">Coverage</div><div class="v">${esc((ds.start || "").slice(0, 10))} → ${esc((ds.end || "").slice(0, 10))} · ${fint(ds.rows)} 5m bars</div></div>
        <div><div class="k">Integrity</div><div class="v">${fint(ds.gaps)} gaps · ${fint(ds.duplicates)} duplicates · ${fint(ds.funding_events)} funding events</div></div>
        <div><div class="k">Normalized hash</div><div class="v hash" title="${esc(ds.sha256 || "")}">${esc(ds.sha256 || "—")}</div></div>
      </div>
    </section>
    <section class="card">
      <header><h3>Governance</h3><span class="mono faint" style="font-size:11px">v${esc(p.engine_version)}</span></header>
      <div class="grid-specs">
        <div><div class="k">Risk per trade</div><div class="v">${fpct(p.risk_per_trade, 2)}</div></div>
        <div><div class="k">Maximum MDD</div><div class="v">${fpct(p.budget?.max_mdd, 0)}</div></div>
        <div><div class="k">Target vol</div><div class="v">${fpct(p.budget?.target_vol_annual, 0)} annual</div></div>
        <div><div class="k">Money management</div><div class="v">${esc(p.pm)}</div></div>
      </div>
      <p class="hint foot">Runs are inserted with a unique id and never updated. Events are append-only. The final verdict is human.</p>
    </section>
  </div>

  <div class="section"><h2>Project artifacts</h2><span class="meta">${files.filter((f) => f.exists).length}/${files.length} verified</span></div>
  <div class="card table-wrap"><table class="table files">
    <thead><tr><th>Path</th><th class="num bytes">Bytes</th><th>Modified</th><th>Status</th></tr></thead>
    <tbody>${files.map((f) => `<tr>
      <td class="id"><span class="fname" title="${esc(f.path)}">${esc(f.path)}</span><div class="sub mono" title="${esc(f.sha256 || "")}">${esc(f.sha256 || "—")}</div></td>
      <td class="num bytes">${f.exists ? fint(f.bytes) : "—"}</td>
      <td class="mono faint">${esc(f.mtime || "—")}</td>
      <td>${fileTag(f.exists)}</td>
    </tr>`).join("")}</tbody>
  </table></div>

  <details class="fold">
    <summary>Contract for the runner · POST /api/runs</summary>
    <pre class="code">curl -X POST http:// 127.0.0.1:8787/api/runs -H "Content-Type: application/json" -d @run.json

{
  "strategy_id": "BTC-ORB-5M",
  "label": "orb_45min",
  "version": "1.0.1",
  "cycle_id": "CYCLE-2026-11",
  "params": { "bar": "5m", "range_bars": 9 },
  "costs": { "rt_bps": 10.14, "funding": false, "cost_r": 0.2 },
  "metrics": {
    "n": 4200, "pf_net": 0.71, "pf_stress": 0.49,
    "pf_ci95": [0.66, 0.76], "t_stat": -2.1, "mdd": -0.62,
    "sharpe": -1.2, "win": 0.36, "exp_net_r": -0.22
  },
  "artifacts": { "data_hash": "…", "seed": 7 }
}</pre>
    <p class="hint">The server recomputes the gates and the verdict: if the cycle fails PBO/DSR, no run can be APPROVED. Duplicating an id returns 409: the registry is append-only.</p>
  </details>`;
}

function verdictSummary(rs) {
  const c = rs.reduce((a, r) => ({ ...a, [r.verdict]: (a[r.verdict] || 0) + 1 }), {});
  return ["APPROVED", "INCONCLUSIVE", "REJECTED"].filter((v) => c[v]).map((v) => `${c[v]} ${VERDICT_TAG[v].toLowerCase()}`).join(" · ") || "no runs";
}

/* -------------------------------------------------------------------- modal */
let modalOpener = null;

function modal(html) {
  modalOpener = document.activeElement;
  $("#modal-root").innerHTML = `<div class="modal-bg"><div class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
    <button class="modal-x" id="modal-x" type="button" aria-label="Close">×</button>${html}</div></div>`;
  $("#modal-root").querySelector(".modal-bg").addEventListener("click", (e) => {
    if (e.target.classList.contains("modal-bg")) closeModal();
  });
  $("#modal-x").onclick = closeModal;
  document.addEventListener("keydown", escClose);
}
function escClose(e) {
  if (e.key === "Escape") { e.preventDefault(); closeModal(); return; }
  if (e.key !== "Tab") return;
  const box = $("#modal-root").querySelector(".modal");
  if (!box) return;
  const f = [...box.querySelectorAll('button, [href], textarea, input, select, [tabindex]:not([tabindex="-1"])')]
    .filter((n) => !n.disabled && n.offsetParent !== null);
  if (!f.length) return;
  const first = f[0], last = f[f.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
}
function closeModal() {
  if (!$("#modal-root").innerHTML) return;
  $("#modal-root").innerHTML = "";
  document.removeEventListener("keydown", escClose);
  if (modalOpener && document.contains(modalOpener)) modalOpener.focus();
  modalOpener = null;
}

function newRunModal() {
  const sid = S.data.strategies[0]?.id || "BTC-ORB-5M";
  const cid = S.data.cycles[0]?.id || "CYCLE-2026-11";
  const tpl = `{
  "strategy_id": "${sid}", "label": "nueva_config", "version": "1.0.1",
  "cycle_id": "${cid}",
  "params": { "bar": "5m", "N": 96 },
  "costs":  { "rt_bps": 10.14, "funding": false, "cost_r": 0.2 },
  "metrics": {
    "n": 1200, "pf_net": 1.02, "pf_stress": 0.91, "pf_ci95": [0.92, 1.13],
    "t_stat": 1.1, "mdd": -0.18, "sharpe": 0.4, "win": 0.42, "exp_net_r": 0.01
  },
  "artifacts": { "data_hash": "…", "seed": 7 }
}`;
  modal(`<h3 id="modal-title">Register run</h3>
    <p class="hint">Paste the JSON the runner produces. The server recomputes gates and verdict; metrics without a CI are rejected.</p>
    <textarea class="code" id="m-json" spellcheck="false" aria-label="Run JSON">${esc(tpl)}</textarea>
    <div class="row"><span class="muted" id="m-msg"></span><span class="spacer"></span><button class="btn ghost" id="m-cancel">Cancel</button><button class="btn primary" id="m-send">Register</button></div>`);
  $("#m-cancel").onclick = closeModal;
  $("#m-send").onclick = async () => {
    const msg = $("#m-msg");
    let body;
    try { body = JSON.parse($("#m-json").value); } catch (e) { msg.textContent = `Invalid JSON: ${e.message}`; msg.className = "bad"; return; }
    msg.textContent = "Enviando…"; msg.className = "muted";
    try {
      const res = await fetch("/api/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const out = await res.json();
      if (!res.ok) { msg.textContent = out.error || `HTTP ${res.status}`; msg.className = "bad"; return; }
      closeModal();
      banner(`Run ${out.id} recorded · ${VERDICT_TAG[out.verdict]}${out.reason ? ` (${out.reason})` : ""}`, out.verdict === "REJECTED" ? "bad" : out.verdict === "INCONCLUSIVE" ? "mid" : "ok");
      await refresh();
      route();
    } catch (e) { msg.textContent = e.message; msg.className = "bad"; }
  };
  $("#m-json").focus();
}

const UPDATE_HIDDEN_KEY = "btcquant.update.hidden";

function updateHidden() {
  try { return sessionStorage.getItem(UPDATE_HIDDEN_KEY) === "1"; }
  catch (_) { return false; }
}

function renderUpdate(status) {
  const card = $("#update-card");
  if (!card || !window.UpdateCheck) return;
  card.innerHTML = UpdateCheck.html(status);
  card.hidden = updateHidden();
}

async function loadUpdate(force) {
  const card = $("#update-card");
  const button = card && card.querySelector("[data-update-check]");
  const label = button ? button.textContent : "";
  if (button) { button.disabled = true; button.textContent = "Checking..."; }
  try {
    const response = await fetch(`/api/update${force ? "?force=1" : ""}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    renderUpdate(await response.json());
  } catch (_) {
    // The release feed is optional. A failure never blocks the registry.
    if (button && button.isConnected) { button.disabled = false; button.textContent = label; }
    if (force && card && !card.hidden) banner("Update check failed. Nothing was changed.", "bad");
  }
}

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  const ok = document.execCommand("copy");
  area.remove();
  if (!ok) throw new Error("copy failed");
}

async function copyUpdateCommand(button) {
  const command = button.getAttribute("data-update-copy") || "";
  const label = button.textContent;
  try {
    await copyText(command);
    button.textContent = "Copied";
    setTimeout(() => { if (button.isConnected) button.textContent = label; }, 1600);
  } catch (_) {
    button.textContent = "Copy failed";
    setTimeout(() => { if (button.isConnected) button.textContent = label; }, 1600);
  }
}

async function doctorModal() {
  if (!window.SetupCheck) return;
  if (!S.data) {
    modal(`<h3 id="modal-title">Check my setup</h3><p class="bad">The local registry did not load. Open the page from the running server.</p>`);
    return;
  }
  const runs = S.data.runs || [];
  modal(`<h3 id="modal-title">Check my setup</h3><p class="hint">Reading saved data and the release feed...</p>`);
  let latest = null;
  let releaseError = null;
  try {
    const control = new AbortController();
    const timer = setTimeout(() => control.abort(), 3500);
    const response = await fetch("/api/release", { cache: "no-store", signal: control.signal });
    clearTimeout(timer);
    if (response.ok) {
      const release = await response.json();
      latest = release.latest || null;
      releaseError = release.error || null;
    } else {
      releaseError = `release feed returned ${response.status}`;
    }
  } catch (_) {
    releaseError = "release feed offline";
  }
  let writable = null;
  try {
    const healthResponse = await fetch("/api/health", { cache: "no-store" });
    if (healthResponse.ok) {
      const health = await healthResponse.json();
      if (typeof health.writable === "boolean") writable = health.writable;
    }
  } catch (_) {
    writable = null;
  }
  const gateRows = typeof Coverage === "object" ? Coverage.points(runs, SAVED_GATE_KEYS) : [];
  const blind = gateRows.filter((row) => row.missing > 0).length;
  const info = {
    version: S.data.project?.app_version || S.data.project?.engine_version || "unknown",
    latest,
    releaseError,
    writable,
    browser: true,
    registry: runs.length,
    gateData: gateRows.length ? `${gateRows.length - blind} of ${gateRows.length} gates with data` : "not checked",
    gateGaps: blind > 0,
    missing: S.error ? "the local registry is offline" : !runs.length ? "no runs in the registry" : !S.results ? "runner artifacts are missing" : "nothing",
    lastError: S.error || (!S.results ? "runner artifacts are missing" : "none"),
  };
  const rows = SetupCheck.rows(info);
  modal(SetupCheck.html(rows));
  const copy = $("#doctor-copy");
  if (copy) {
    copy.onclick = async () => {
      const note = $("#doctor-copy-msg");
      try {
        await navigator.clipboard.writeText(SetupCheck.plain(rows));
        copy.textContent = "Copied";
        if (note) note.textContent = "Report copied as plain text.";
      } catch (_) {
        if (note) note.textContent = "Copy failed. Select the rows by hand.";
      }
    };
  }
}

function noteModal() {
  modal(`<h3 id="modal-title">Add note</h3>
    <p class="hint">Appended to the log with a timestamp and actor. It cannot be edited afterwards.</p>
    <textarea class="code" id="m-note" style="min-height:140px" placeholder="Decision, change of criteria, operational impact..."></textarea>
    <div class="row">
      <select id="m-actor" aria-label="Actor"><option value="human">human</option><option value="agent">agent</option><option value="runner">runner</option></select>
      <span class="muted" id="m-msg"></span><span class="spacer"></span>
      <button class="btn ghost" id="m-cancel">Cancel</button>
      <button class="btn primary" id="m-send">Add note</button>
    </div>`);
  $("#m-cancel").onclick = closeModal;
  $("#m-send").onclick = async () => {
    const message = $("#m-note").value.trim();
    if (!message) { $("#m-msg").textContent = "Write a note before saving."; $("#m-msg").className = "bad"; return; }
    const res = await fetch("/api/events", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, actor: $("#m-actor").value, type: "note" }),
    });
    if (res.ok) {
      closeModal();
      await refresh();
      location.hash = "#/log";
      route();
    } else {
      $("#m-msg").textContent = `HTTP ${res.status}`;
      $("#m-msg").className = "bad";
    }
  };
  $("#m-note").focus();
}

/* -------------------------------------------------------------------- runner */
const RUNNER_GATES = [
  ["data_integrity", "Integrity"], ["pbo", "PBO"], ["dsr", "DSR"],
  ["oos_t_stat", "t OOS"], ["oos_pf_ci_low", "95% CI PF"], ["trades", "Trades"],
  ["wfa_min_trades", "Trades/fold"], ["cost_stress_2x", "Cost 2×"],
  ["funding_included", "Funding"], ["plateau", "Plateau"],
  ["benchmark_alpha", "Alpha"], ["mdd_budget", "MDD"],
];

const GATE_WORDS = { included: "Incluido", none: "Ausente", excluded: "Ausente", required: "oblig." };

function runGateValue(key, g) {
  if (g.value === null || g.value === undefined) return "—";
  if (typeof g.value === "boolean") return g.value ? "Yeah" : "No";
  if (typeof g.value === "string") return GATE_WORDS[g.value] || g.value;
  if (key === "data_integrity") return `${fint(g.value)} gaps`;
  if (key === "mdd_budget") return `-${fpct(Math.abs(g.value))}`;
  if (key === "trades" || key === "wfa_min_trades") return fint(g.value);
  if (key === "benchmark_alpha") return `${fsigned(g.value * 100, 1)}%`;
  return fnum(g.value, 2);
}

function runGateLimit(key, g) {
  if (g.threshold === true || g.threshold === null || g.threshold === undefined) return "";
  if (typeof g.threshold !== "number") return esc(GATE_WORDS[g.threshold] || String(g.threshold));
  if (key === "data_integrity") return "";
  const op = g.op && !/^[<>]=?$/.test(g.op) ? g.op : g.op === ">=" ? "≥" : g.op === ">" ? ">" : g.op === "≤" ? "≤" : "=";
  const thr = key === "benchmark_alpha" ? `${fsigned(g.threshold * 100, 1)}%` : fnum(g.threshold, 2);
  return `${op} ${thr}`;
}

function runGateChip(key, label, g) {
  if (!g) return "";
  const unknown = g.pass === null || g.pass === undefined;
  const cls = unknown ? "unk" : g.pass ? "pass" : "fail";
  const aria = unknown ? "no data" : g.pass ? "pass" : "fail";
  const val = runGateValue(key, g);
  const lim = runGateLimit(key, g);
  return `<div class="gchip ${cls}" role="group" aria-label="${esc(label)}: ${aria}" title="${esc(`${label} · ${aria}`)}"><i></i><b>${esc(label)}</b><span class="num">${esc(val)}</span>${lim ? `<em>${lim}</em>` : ""}</div>`;
}

function splitRows(r) {
  const rows = [
    ["All", r.metrics?.all, "the complete record, without split"],
    ["IS", r.metrics?.is, `first ${fpct(parseFloat(r.validation?.split?.split("/")[0]) || 0.6, 0)}`],
    ["OOS", r.metrics?.oos, "reserved section, touched once"],
    ["Booking", r.metrics?.reserve, "not used to choose parameters"],
  ].filter(([, m]) => m && m.n);
  return `<div class="card table-wrap"><table class="table split">
    <thead><tr><th>Bucket</th><th class="num">Trades</th><th class="num">Net PF</th><th class="num">95% CI PF</th><th class="num col-aux">t</th><th class="num col-aux">MDD</th></tr></thead>
    <tbody>${rows.map(([name, m, note]) => `<tr>
      <td class="id"><span>${esc(name)}</span><div class="sub">${esc(note)}</div></td>
      <td class="num">${fint(m.n)}</td>
      <td class="num"><b>${fnum(m.pf_net, 3)}</b></td>
      <td class="num mono faint">${m.pf_ci95?.[0] == null ? "—" : `${fnum(m.pf_ci95[0], 2)}–${fnum(m.pf_ci95[1], 2)}`}</td>
      <td class="num col-aux ${m.t_stat >= 3 ? "ok" : "bad"}">${fsigned(m.t_stat, 2)}</td>
      <td class="num col-aux">${fpct(m.mdd, 1)}</td>
    </tr>`).join("")}</tbody>
  </table></div>`;
}

function runnerCard(r, spec) {
  if (r.error) return `<div class="banner bad">${esc(r.error)}</div>`;
  const a = r.artifacts || {};
  const st = r.stress || {};
  const pl = r.robustness?.perturbation || {};
  const bm = r.benchmark || {};
  const fails = Object.entries(r.gates || {}).filter(([, g]) => g.pass === false).length;
  const unknowns = Object.entries(r.gates || {}).filter(([, g]) => g.pass === null || g.pass === undefined).length;
  const eq = r.equity || [];
  const drawable = eq.length > 4 && Math.min(...eq) > 0.1;
  const regId = spec?.label ? `${r.spec_id}-v${r.version}-${spec.label}` : null;
  const reg = regId ? (S.data?.runs || []).find((x) => x.id === regId) : null;
  const clash = reg && reg.verdict !== r.verdict;
  return `
  <section class="card runner-card">
    <header>
      <h3>${esc(r.spec_id)} <span class="faint mono" style="font-size:11px">v${esc(r.version)}</span></h3>
      ${vtag(r.verdict)}
    </header>
    <div class="card-body">
      ${clash ? `<div class="banner mid"><b>Dissenting verdicts.</b> This artifact dictates ${esc(VERDICT_ES[r.verdict] || r.verdict)} with ${Object.keys(r.gates || {}).length} gates; the registry saved ${esc(VERDICT_ES[reg.verdict] || reg.verdict)} for the same run. Runs before the runner do not reevaluate alpha or plateau: logging is append-only.</div>` : ""}
      <div class="grid-specs four">
        <div><div class="k">Family</div><div class="v">${esc(r.family)} · ${esc(r.data?.timeframe_signal)}</div></div>
        <div><div class="k">Signal bars</div><div class="v">${fint(r.data?.bars_signal)}</div></div>
        <div><div class="k">Seed / entorno</div><div class="v" title="${esc(a.env || "")}">${fint(a.seed)}</div></div>
        <div><div class="k">Generado</div><div class="v mono">${esc(String(r.generated_at || "").replace("T", " ").replace("Z", "").slice(0, 16))}</div></div>
      </div>

      <div class="chips-gates">${RUNNER_GATES.map(([k, label]) => runGateChip(k, label, (r.gates || {})[k])).join("")}</div>
      <p class="hint foot">${fails} fail · ${unknowns} no data · ${12 - fails - unknowns} pass.${unknowns ? "Doors without data require the selection cycle." : "The 12 doors evaluated with real data."}</p>

      ${splitRows(r)}

      <div class="grid-specs">
        <div><div class="k">Applied cost</div><div class="v">${fnum(st.applied_rt_bps, 2)} bps RT</div></div>
        <div><div class="k">Break-even</div><div class="v">${st.breakeven_rt_bps == null ? "—" : `${fnum(st.breakeven_rt_bps, 1)} bps RT`}</div></div>
        <div><div class="k">2× cost → PF</div><div class="v">${fnum(st.cost_2x?.pf, 3)}</div></div>
        <div><div class="k">Alpha annual</div><div class="v">${bm.alpha_annual == null ? "—" : fsigned(bm.alpha_annual * 100, 1) + "%"}</div></div>
        <div><div class="k">IC95% alpha</div><div class="v mono" style="font-size:11.5px">${bm.ci95?.[0] == null ? "—" : `${fnum(bm.ci95[0] * 100, 1)}% … ${fnum(bm.ci95[1] * 100, 1)}%`}</div></div>
        <div><div class="k">Plateau ±20%</div><div class="v">${pl.pass == null ? "pendiente" : pl.pass ? "plano" : "pico aislado"}</div></div>
      </div>

      ${drawable ? `<div class="runner-chart">${equityChart(eq, r.verdict === "APPROVED" ? "var(--ok)" : r.verdict === "INCONCLUSIVE" ? "var(--mid)" : "var(--bad)",`${r.spec_id} · ${r.data?.timeframe_signal}`)}</div>` : ""}

      ${regimeBlock(r.robustness?.regimes)}

      ${(r.reasoning || []).length ? `<ul class="prose reasons">${r.reasoning.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${(r.missing_artifacts || []).length ? `<p class="missing">Missing loop artifacts: <span class="mono">${esc(r.missing_artifacts.join(", "))}</span></p>` : ""}
      <p class="hash-line" title="${esc(a.spec_hash || "")} · ${esc(a.data_hash || "")} · ${esc(a.code_sha || "")}"><span>spec ${esc((a.spec_hash || "").replace("sha256:", "").slice(0, 16))}</span><span>data ${esc((a.data_hash || "").replace("sha256:", "").slice(0, 16))}</span><span>code ${esc((a.code_sha || "").replace("sha256:", "").slice(0, 8))}</span></p>
      ${reg ? `<p class="reg-link"><a href="#/runs/${encodeURIComponent(reg.id)}">See the recorded run ${esc(reg.id)}</a> · ${esc(VERDICT_ES[reg.verdict] || reg.verdict)}</p>` : `<p class="reg-link faint">This spec does not yet have a run in the registry.</p>`}
    </div>
  </section>`;
}

/* ------------------------------------------------------- selection cycle card */
function verifyCard(v) {
  if (!v || v.error) return "";
  const ok = !v.failures;
  const fam = {};
  for (const r of v.runs || []) fam[r.family] = (fam[r.family] || 0) + 1;
  const famText = Object.entries(fam).map(([k, n]) => `${PORT[k] || k} ${n}`).join(" · ");
  const rows = (v.runs || []).map(r => {
    const same = Math.abs(Number(r.registry_pf_net) - Number(r.engine_pf_net)) <= 1.5e-3;
    const pfCell = same ? fnum(r.registry_pf_net, 3)
      : `${fnum(r.registry_pf_net, 3)} → ${fnum(r.engine_pf_net, 3)}`;
    const label = String(r.id || "").split(/-v[\d.]+-/).pop();
    // A defective row has no diffs (nothing was compared) and no verdict: a
    // missing field must not take the whole view down with it.
    const diffs = (r.diffs || []).join(" · ");
    const status = r.ok === true ? "reproduce" : r.ok === false ? "discrepa" : "omite";
    return `
    <tr${r.ok === false ? ' class="bad"' : r.ok === null ? ' class="muted"' : ""}>
      <td class="mono nowrap" title="${esc(r.id)}">${esc(label)}</td>
      <td class="num">${fint(r.trades)}</td>
      <td class="num mono">${pfCell}</td>
      <td title="${esc(diffs || (r.ok === null ? "registro defectuoso documentado" : ""))}">${status}</td>
    </tr>`;
  }).join("");
  const bench = v.benchmark || {};
  const vm = bench.vol_matched || {};
  const bRows = (v.runs || []).slice()
    .sort((a, b) => (b.alpha_annual ?? -9) - (a.alpha_annual ?? -9))
    .map(r => {
      const a = r.alpha_annual;
      const ci = r.alpha_ci95 || [null, null];
      const vmRow = r.vol_matched || {};
      const vTag = { bate: "beats", indistinguible: "unclear", pierde: "loses" }[r.alpha_verdict] || "—";
      return `
    <tr>
      <td class="mono nowrap" title="${esc(r.id)}">${esc(r.id.split(/-v[\d.]+-/).pop())}</td>
      <td class="num mono ${a >= 0 ? "pos" : "neg"}" title="IC95 [${fnum(ci[0] * 100, 0)}%, ${fnum(ci[1] * 100, 0)}%]">${fsigned(a * 100, 1)}%</td>
      <td class="num mono faint col-aux">[${fnum(ci[0] * 100, 0)}, ${fnum(ci[1] * 100, 0)}]</td>
      <td class="num mono ${(vmRow.alpha_annual ?? -1) >= 0 ? "pos" : "neg"}">${vmRow.alpha_annual == null ? "—" : fsigned(vmRow.alpha_annual * 100, 1) + "%"}</td>
      <td>${vTag}</td>
    </tr>`;
    }).join("");
  return `
  <div class="card runner-card verify-card">
    <div class="card-head">
      <div><h3>Verified registry</h3><div class="meta">Each run is rebuilt from its <span class="mono">params</span> and re-executed in the engine</div></div>
      <span class="pill ${ok ? "ok" : "bad"}">${ok ? `${v.checked}/${v.checked} reproduced` : `${v.failures} not reproduced`}</span>
    </div>
    <div class="card-body">
      <div class="grid-specs four">
        <div><div class="k">Runs</div><div class="v">${fint(v.checked)}</div></div>
        <div><div class="k">Mismatches</div><div class="v">${fint(v.failures || 0)}</div></div>
        <div><div class="k">Families</div><div class="v" style="font-size:11.5px">${esc(famText)}</div></div>
        <div><div class="k">Tolerance</div><div class="v" style="font-size:11.5px">exact n · PF ±0.0015</div></div>
      </div>
      <p class="hint">Engine and registry are independent: the first executes, the second stores. If a recorded number does not come from re-running its own parameters, the registry is not a source of truth.</p>
      <details class="disc"><summary>Run by run</summary>
        <table class="table split">
          <thead><tr><th>Config</th><th class="num">Trades</th><th class="num">Net PF</th><th>Result</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </details>
      ${bench.bate != null ? `<div class="bench-line">
        <span>Alpha vs buy and hold</span>
        <b>${fint(bench.bate)} beats</b><i>·</i><b>${fint(bench.indistinguible)} unclear</b><i>·</i><b class="neg">${fint(bench.pierde)} loses</b>
        <em>at equal risk: ${fint(vm.bate)} / ${fint(vm.indistinguible)} / ${fint(vm.pierde)}</em>
      </div>` : ""}
      <details class="disc"><summary>Alpha by configuration</summary>
        <table class="table split">
          <thead><tr><th>Config</th><th class="num"><span class="lc">α</span> annual</th><th class="num col-aux">95% CI</th><th class="num"><span class="lc">α</span> equal</th><th>Verdict</th></tr></thead>
          <tbody>${bRows}</tbody>
        </table>
        <p class="hint">The compared segment is out of sample (60–80% of the interval). <b>Risk-matched alpha</b> scales the strategy's daily returns by σ(B&H)/σ(strategy): it answers whether the rule beats the asset <em>at the same risk</em>, not with the position size the 0.5% per trade imposes. The measurement is appended to the registry as an <span class="mono">audit</span> event per run, not rewritten in the original row.</p>
      </details>
      <p class="hash-line"><span>data ${esc(v.data_hash || "")}</span><span>${esc(v._file || "")}</span><span>${esc(v._mtime || "")}</span></p>
    </div>
  </div>`;
}

function sensCard(v, canon) {
  if (!v || v.error || !canon) return "";
  const g = v.dsr_by_group || {};
  const rows = Object.entries(g)
    .sort((a, b) => (b[1].dsr || 0) - (a[1].dsr || 0))
    .map(([sid, d]) => `
    <tr>
      <td class="mono nowrap">${esc(sid.replace("BTC-", ""))}</td>
      <td class="num">${fint(d.trials)}</td>
      <td class="num mono ${d.dsr >= 0.95 ? "pos" : "neg"}">${fnum(d.dsr, 3)}</td>
      <td class="num mono">${fnum(d.sharpe_annual, 2)} vs ${fnum(d.sr0_annual, 2)}</td>
    </tr>`).join("");
  const cmp = (label, a, b, fmt) => `<tr><td>${label}</td><td class="num mono">${fmt(a)}</td><td class="num mono">${fmt(b)}</td></tr>`;
  const n3 = x => fnum(x, 3);
  return `
  <div class="card runner-card sens-card">
    <div class="card-head">
      <div><h3>Universe sensitivity</h3><div class="meta">The same gates over the 19 registered configurations, not over neighborhoods</div></div>
      <span class="pill mid">trial, not canonical</span>
    </div>
    <div class="card-body">
      <table class="table split">
        <thead><tr><th>Gate</th><th class="num">Canonical (15)</th><th class="num">Registry (19)</th></tr></thead>
        <tbody>
          ${cmp("PBO", canon.pbo?.pbo, v.pbo?.pbo, n3)}
          ${cmp("DSR", canon.dsr?.dsr, v.dsr?.dsr, n3)}
          ${cmp("SR₀ annual", canon.dsr?.sr0_annual, v.dsr?.sr0_annual, x => fnum(x, 2))}
          ${cmp("MinBTL (years)", canon.minbtl?.minbtl_years, v.minbtl?.minbtl_years, x => fnum(x, 1))}
          ${cmp("Trades/fold", canon.wfa?.min_trades_per_fold, v.wfa?.min_trades_per_fold, fint)}
        </tbody>
      </table>
      <p class="hint"><b>A PBO of 0.000 is not robustness.</b> Nine of the 19 configurations lose in every block, so the in-sample winner always wins out of sample too: CSCV has nothing to discriminate. PBO only says something within a homogeneous space, which is why the canonical cycle keeps parametric neighbourhoods.</p>
      <details class="disc"><summary>DSR by hypothesis group</summary>
        <table class="table split">
          <thead><tr><th>Family</th><th class="num">Trials</th><th class="num">DSR</th><th class="num">SR annual vs SR₀</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
        <p class="hint">Grouped by family, DSR ranks the timeframes: 1d is the only one near the threshold; everything at 5m stays at 0.000 because none of its variants beats the noise of its own search space.</p>
      </details>
      <p class="hash-line"><span>${esc(v._file || "")}</span><span>${fint(v.inputs?.universe_size)} configurations</span></p>
    </div>
  </div>`;
}

function crossCheck(pbo, cp, dsr, psr) {
  const p = pbo && pbo.pbo;
  const c = cp && cp.share_below_median;
  if (p == null && c == null) return "";
  const d = dsr && dsr.dsr;
  const q = psr && psr.psr;
  const disagree = p != null && c != null && ((p <= 0.2) !== (c <= 0.2));
  const rows = [];
  if (p != null) rows.push(`<div class="cc-row"><span class="cc-k">PBO · CSCV</span><span class="cc-v mono">${fnum(p, 3)}</span><span class="cc-n">${p <= 0.2 ? "pass" : "fail"} · ${fint((pbo.n_splits) || 0)} symmetric partitions</span></div>`);
  if (c != null) rows.push(`<div class="cc-row"><span class="cc-k">PBO CPCV</span><span class="cc-v mono">${fnum(c, 3)}</span><span class="cc-n">${c <= 0.2 ? "pass" : "fail"} ${fint(cp.paths)} paths with ${fint(cp.purge_blocks)} bleed block</span></div>`);
  if (d != null) rows.push(`<div class="cc-row"><span class="cc-k">DSR</span><span class="cc-v mono">${fnum(d, 3)}</span><span class="cc-n">${d >= 0.95 ? "pass" : "fail"} · ${fint(dsr.trials)} tests, SR₀ ${fnum(dsr.sr0_annual, 2)}</span></div>`);
  if (q != null) rows.push(`<div class="cc-row"><span class="cc-k">PSR</span><span class="cc-v mono">${fnum(q, 3)}</span><span class="cc-n">${q >= 0.95 ? "pass" : "fail"} · against zero, without deflation</span></div>`);
  return `<div class="cc-box">
    <div class="cc-head">Four views of the same question</div>
    ${rows.join("")}
    ${disagree ? `<p class="cc-warn">The PBO depends on the method: CSCV gives ${fnum(p, 3)} and CPCV gives ${fnum(c, 3)}, and the threshold of 0.20 falls in between. The gate is evaluated with CSCV because it is the declared method, but stating that "the PBO fails" with this difference would be more than what the data supports.</p>` : ""}
    ${q != null && d != null && q >= 0.95 && d < 0.95 ? `<p class="cc-warn">${fnum(q, 3)}'s PSR says there is signal versus zero; the DSR of ${fnum(d, 3)} says that it does not survive ${fint(dsr.trials)} tests. Both things are true: there is something, and it is not enough to attribute it to the rule.</p>` : ""}
  </div>`;
}

function cycleCard(v) {
  if (!v || v.error) return "";
  const pbo = v.pbo || {};
  const dsr = v.dsr || {};
  const mb = v.minbtl || {};
  const w = v.wfa || {};
  currentWfFolds = Array.isArray(w.folds) ? w.folds : [];
  const inp = v.inputs || {};
  const chip = (label, val, lim, ok) =>
    `<div class="gchip ${ok ? "pass" : "fail"}"><i></i><span>${esc(label)}</span><b>${val}</b><em>${esc(lim)}</em></div>`;
  const empty = pbo.pbo == null;
  const okCycle = pbo.pbo != null && pbo.pbo <= 0.2 && dsr.dsr != null && dsr.dsr >= 0.95;
  return `
  <section class="card cycle-card">
    <header>
      <h3>Selection cycle</h3>
      <div class="wf-head">
        ${empty ? `<span class="vtag INCONCLUSIVE"><span class="dot"></span>No data</span>`
        : `<span class="vtag ${okCycle ? "APPROVED" : "REJECTED"}"><span class="dot"></span>${okCycle ? "Passed" : "Refused"}</span>`}
        <label class="wf-limit-label">Windows
          <select data-wf-limit aria-label="Windows to show">
            <option value="5"${wfLimit === "5" ? " selected" : ""}>Last 5</option>
            <option value="10"${wfLimit === "10" ? " selected" : ""}>Last 10</option>
            <option value="all"${wfLimit === "all" ? " selected" : ""}>All</option>
          </select>
        </label>
        <button class="btn small ghost" type="button" data-wf-export ${(w.folds || []).length ? "" : "disabled"}>Export CSV</button>
      </div>
    </header>
    <div class="card-body">
      <div class="grid-specs four">
        <div><div class="k">Universe</div><div class="v">${fint(inp.universe_size)} configurations</div></div>
        <div><div class="k">Sample</div><div class="v">${fint(inp.daily_observations)} days · ${fnum(inp.coverage_years, 1)} years</div></div>
        <div><div class="k">CSCV partitions</div><div class="v">${fint(pbo.n_splits)} · ${fint(pbo.blocks)} blocks</div></div>
        <div><div class="k">Cycle</div><div class="v mono" style="font-size:11.5px">${esc(v.cycle_id || "—")}</div><div class="sub">${esc(String(v.generated_at || "").replace("T", " ").replace("Z", "").slice(0, 16))}</div></div>
      </div>
      <div class="chips-gates">
        ${chip("PBO", fnum(pbo.pbo, 3), "≤ 0,20", pbo.pbo != null && pbo.pbo <= 0.2)}
        ${chip("DSR", fnum(dsr.dsr, 3), "≥ 0,95", dsr.dsr != null && dsr.dsr >= 0.95)}
        ${chip("MinBTL", mb.minbtl_years == null ? "—" : `${fnum(mb.minbtl_years, 1)} years`, `≤ ${fnum(inp.coverage_years, 1)} years`, mb.minbtl_years != null && mb.minbtl_years <= (inp.coverage_years || 0))}
        ${chip("Trades/fold", w.min_trades_per_fold == null ? "—" : fint(w.min_trades_per_fold), "≥ 30", (w.min_trades_per_fold || 0) >= 30)}
      </div>
      ${crossCheck(pbo, v.cpcv, dsr, v.psr)}
      <div class="grid-specs">
        <div><div class="k">Sharpe annual vs SR₀</div><div class="v mono">${fnum(dsr.sharpe_annual, 2)} vs ${fnum(dsr.sr0_annual, 2)}</div><div class="sub">${fint(dsr.trials)} trials · ${esc(dsr.source || "")}</div></div>
        <div><div class="k">WFA out of sample</div><div class="v mono">${fint(w.total_oos_trades)} trades · PF ${fnum(w.oos_pf_aggregate, 3)}</div><div class="sub">${fint(w.evaluated_folds)} folds evaluated of ${fint(w.folds_requested)}</div></div>
        <div><div class="k">Winning config</div><div class="v mono">${esc(v.dsr_config || "—")}</div><div class="sub">best Sharpe in the universe</div></div>
        <div><div class="k">Artifact</div><div class="v mono hash" title="${esc(v._file || "")}">${esc((v._file || "").split("/").pop())}</div><div class="sub">${fint(v._bytes)} B · specs ${esc((inp.specs_hash || "").slice(7, 15))}</div></div>
      </div>
      ${typeof walkforwardChart === "function" ? walkforwardChart(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.equity === "function" ? walkforwardChart.equity(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.ranking === "function" ? walkforwardChart.ranking(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.summary === "function" ? walkforwardChart.summary(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.symbolTotals === "function" ? walkforwardChart.symbolTotals(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.symbols === "function" ? walkforwardChart.symbols(visibleWfFolds()) : ""}
      <details class="fold">
        <summary>Walk-forward per fold</summary>
        <div class="table-wrap">
          <table class="table split">
            <thead><tr><th>Fold</th><th>OOS</th><th>Config</th><th class="num">Trades</th><th class="num">PF</th></tr></thead>
            <tbody>${(w.folds || []).map((f) => `<tr>
              <td class="id">${fint(f.fold)}</td>
              <td class="mono" style="font-size:11px">${esc((f.oos || []).join(" → "))}</td>
              <td class="mono" style="font-size:11px">${esc(f.chosen || "—")}</td>
              <td class="num">${fint(f.oos_trades)}</td>
              <td class="num">${fnum(f.oos_pf, 3)}</td>
            </tr>`).join("")}</tbody>
          </table>
        </div>
      </details>
      ${(v.caveats || []).length ? `<ul class="prose reasons">${v.caveats.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}
    </div>
  </section>`;
}

/* --------------------------------------------------------------- regimes */
function regimeBlock(reg) {
  if (!reg || !reg.volatility) return "";
  const all = [...Object.values(reg.volatility.buckets || {}), ...Object.values(reg.trend?.buckets || {})]
    .filter((b) => b.pf != null);
  const allLose = all.length > 0 && all.every((b) => b.pf < 1.0);
  const axis = (name, block) => {
    const rows = Object.entries(block.buckets || {});
    return `<div class="reg-axis">
      <div class="k">${esc(name)}</div>
      <div class="reg-bars">${rows.map(([lab, b]) => {
        const bad = b.pf != null && b.pf < 1.0;
        return `<div class="reg-bar${bad ? " bad" : ""}" title="${esc(lab)}: ${fint(b.n)} trades · PF ${fnum(b.pf, 3)} · ${fnum((b.exp_r || 0), 3)} R">
          <span class="lab">${esc(lab)}</span>
          <span class="track"><span class="fill" style="width:${Math.max(2, Math.min(100, ((b.pf || 0) / 3) * 100))}%"></span></span>
          <span class="val">${fnum(b.pf, 2)}</span>
        </div>`;
      }).join("")}</div>
    </div>`;
  };
  return `<div class="regimes">
    <div class="reg-head">
      <span class="k">Market regime at entry</span>
      <span class="reg-flag ${reg.concentrated ? "bad" : (allLose ? "bad" : "ok")}">${allLose ? "no edge in any section" : reg.concentrated ? `concentrated: loses in ${Object.values(reg.losing_buckets || {}).flat().join(", ")}` : "the edge appears in all sections"}</span>
    </div>
    ${axis("Volatilidad ATR/close", reg.volatility)}
    ${axis("20-bar trend", reg.trend)}
  </div>`;
}

function universeCard(u) {
  if (!u || !u.aggregate) return "";
  const a = u.aggregate, c = u.correlation || {};
  const rows = (u.by_symbol || []).map((s) => `<tr>
    <td class="nowrap"><b>${esc(s.symbol.replace("USDT", ""))}</b></td>
    <td class="nowrap">${fint(s.n)}</td>
    <td class="nowrap ${s.pf_net >= 1 ? "pos" : "neg"}">${fnum(s.pf_net, 3)}</td>
    <td class="nowrap">${fnum(s.sharpe, 2)}</td>
    <td class="nowrap">${fnum(s.t_stat, 2)}</td>
    <td class="nowrap col-aux">${fpct(s.mdd)}</td></tr>`).join("");
  return `<div class="card">
    <header><h3>Multi-asset universe</h3><span class="pill mid">${esc(u.label)}</span></header>
    <div class="card-body">
      <p class="prose">The same rule on ${(u.aggregate.symbols || []).length} perpetuals. Raw t rises because there are more trades, but the assets move together: the correlation adjustment brings it back to the starting point.</p>
      <table class="table compact"><thead><tr><th>Activo</th><th>Trades</th><th>PF</th><th>Sharpe</th><th>t</th><th class="col-aux">MDD</th></tr></thead><tbody>${rows}</tbody></table>
      <div class="cc-box wide">
        <div class="cc-head">Aggregate t and its correction</div>
        <div class="cc-row"><span class="cc-k">Aggregate, independent assets</span><span class="cc-v">${fnum(a.t_stat, 2)}</span><span class="cc-n">${fint(a.n)} trades · PF ${fnum(a.pf_net, 3)}</span></div>
        <div class="cc-row"><span class="cc-k">Strategy correlation</span><span class="cc-v">${fnum(c.mean_rho, 3)}</span><span class="cc-n">low because it does not trade every day</span></div>
        <div class="cc-row"><span class="cc-k">Conditional correlation</span><span class="cc-v">${fnum(c.mean_rho_conditional, 3)}</span><span class="cc-n">when both books are in</span></div>
        <div class="cc-row"><span class="cc-k">Market correlation</span><span class="cc-v">${fnum(c.mean_rho_market, 3)}</span><span class="cc-n">the real dependence between assets</span></div>
        <div class="cc-row"><span class="cc-k">Adjusted t (correlation ${fnum(c.rho_used, 3)})</span><span class="cc-v">${fnum(a.t_stat_adjusted, 2)}</span><span class="cc-n">threshold 3.0 · fails</span></div>
        <div class="cc-warn">Quadrupling the assets bought no power: ${fnum(a.t_stat_adjusted, 2)} against the raw ${fnum(a.t_stat, 2)}. Counting the same move four times does not make it four observations.</div>
      </div>
      <p class="muted">MDD ${fpct(a.mdd)} with risk split across the assets that trade · 2× stress PF ${fnum(a.pf_stress, 3)} · ${fnum(a.years, 2)} years.</p>
    </div>
  </div>`;
}

function viewRunner() {
  if (!S.results) {
    return `<div class="card"><header><h3>No runner artifacts</h3></header><div class="card-body"><p class="prose">Could not read <code>/api/results</code>. Run the runner and reload.</p>
    <pre class="code">python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json</pre></div></div>`;
  }
  const results = S.results.results || [];
  const specs = S.results.specs || [];
  if (!results.length) {
    return `<div class="card"><header><h3>No results</h3><span class="mono faint" style="font-size:11px">${specs.length} specs</span></header><div class="card-body">
      <p class="prose">There are ${specs.length} declared specs and no <code>result.json</code>. The runner is the only legitimate way to produce metrics.</p>
      <pre class="code">python runner/run_strategy.py --spec runner/specs/&lt;spec&gt;.json</pre></div></div>`;
  }
  return `
    <div class="section"><h2>Runner results</h2><span class="meta">${results.length} artifacts · ${specs.length} declared specs</span></div>
    ${cycleCard(S.results.validation)}
    ${verifyCard(S.results.verification)}
    ${sensCard(S.results.sensitivity, S.results.validation)}
    ${(S.results.universe || []).map(universeCard).join("")}
    ${results.map((r) => runnerCard(r, specs.find((s) => s.id === r.spec_id && s.version === r.version))).join("")}
    <details class="fold">
      <summary>Runner contract · spec → result.json</summary>
      <pre class="code">python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json \\
    --register http:// 127.0.0.1:8787

# 1. check the spec against runner/strategy_spec.schema.json
# 2. apply the execution model of PROMPT_V4 §3 (fill open[t+1], stop-first, gap at the open)
# 3. compute metrics, block-bootstrap CI, 2x stress, break-even, plateau and alpha
# 4. evaluate the 12 gates of §6; those needing the cycle stay null, never invented
# 5. write runner/out/&lt;id&gt;-v&lt;version&gt;.json and, with --register, POST /api/runs</pre>
    </details>`;
}

/* ------------------------------------------------------------------- router */
function banner(text, cls = "ok") {
  $("#banner").innerHTML = text ? `<div class="banner ${esc(cls)}">${esc(text)}</div>` : "";
}

function renderFoot() {
  const d = S.data;
  const ds = d.project?.dataset || {};
  const ts = String(d.generated_at || "").replace("T", " ").replace("Z", "").slice(0, 16);
  const hash = (ds.sha256 || "").slice(0, 12);
  $("#pagefoot").innerHTML = `
    <span>state read <b>${esc(ts || "—")}</b></span>
    <span class="sep"></span>
    <span>dataset sha <b>${esc(hash || "—")}</b></span>
    <span class="sep"></span>
    <span>motor <b>v${esc(d.project?.engine_version || "4.0.0")}</b></span>
    <span class="sep"></span>
    <span>${fint(d.runs.length)} runs · ${fint(d.events.length)} events</span>
    <span class="sep"></span>
    <span>made by ezur</span>`;
}

function renderContext() {
  const d = S.data;
  const ds = d.project?.dataset || {};
  const cyc = d.cycles[0];
  $("#context").innerHTML = `
    <span class="ctx"><b>${esc(ds.instrument || "—")}</b> perpetual</span>
    <span class="sep"></span>
    <span class="ctx">${fint(ds.rows)} 5m bars</span>
    <span class="sep"></span>
    <span class="ctx">${esc((ds.start || "").slice(0, 10))} → ${esc((ds.end || "").slice(0, 10))}</span>
    <span class="sep"></span>
    <span class="ctx">${fint(ds.gaps)} gaps · ${fint(ds.duplicates)} duplicates</span>
    <span class="right">${cyc ? `${vtag(cyc.verdict)}<span class="sep"></span><span class="ctx mono">${esc(cyc.id)}</span>` : ""}</span>`;
}

function route(scroll = true) {
  if (!S.data) return;
  const hash = (location.hash || "#/summary").replace(/^#\/?/, "");
  const [view, ...rest] = hash.split("/");
  const id = decodeURIComponent(rest.join("/"));
  const name = PAGE[view] ? view : "summary";

  document.querySelectorAll("#nav a").forEach((a) => {
    const on = a.dataset.view === name;
    a.classList.toggle("active", on);
    if (on) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  const navEl = $("#nav");
  const activeLink = navEl && navEl.querySelector("a.active");
  if (navEl && activeLink) {
    let sc = navEl;
    while (sc && sc !== document.body && sc.scrollWidth <= sc.clientWidth + 1) sc = sc.parentElement;
    if (sc && sc !== document.body) {
      const sr = sc.getBoundingClientRect();
      const ar = activeLink.getBoundingClientRect();
      sc.scrollLeft += ar.left - sr.left - (sr.width - ar.width) / 2;
    }
  }
  $("#page-title").textContent = PAGE[name][0];
  $("#page-sub").textContent = PAGE[name][1];

  let html = "";
  if (name === "summary") html = viewResumen();
  else if (name === "strategies") html = id ? viewEstrategia(id) : viewEstrategias();
  else if (name === "runs") html = id ? viewCorrida(id) : viewCorridas();
  else if (name === "compare") html = viewComparar();
  else if (name === "runner") html = viewRunner();
  else if (name === "events") html = viewLog();
  else html = viewProyecto();
  const viewEl = $("#view");
  viewEl.innerHTML = html;
  viewEl.setAttribute("aria-busy", "false");

  const detail = id && (name === "runs" || name === "strategies") ? ` · ${id.split("-v")[0]}` : "";
  document.title = `${PAGE[name][0]}${detail} — BTC Quant`;
  if (scroll) window.scrollTo({ top: 0, behavior: "instant" });
}

/* ------------------------------------------------------------------- wiring */
async function refresh() {
  try {
    // Both reads are independent. Waiting for /api/state before starting
    // /api/results made the first screen wait for two round trips.
    const [stateRes, resultsRes] = await Promise.all([
      fetch("/api/state", { cache: "no-store" }),
      fetch("/api/results", { cache: "no-store" }).catch(() => null),
    ]);
    if (!stateRes.ok) throw new Error(`HTTP ${stateRes.status}`);
    S.data = await stateRes.json();
    S.results = resultsRes && resultsRes.ok ? await resultsRes.json() : null;
    S.byStrategy = Picks.groupRuns(S.data.runs || []);
    S.error = null;
    $("#nav-runs").textContent = S.data.runs.length;
    $("#nav-strategies").textContent = S.data.strategies.length;
    $("#nav-specs").textContent = (S.results?.specs || []).length || "";
    $("#health-dot").className = "dot ok";
    $("#health-text").textContent = "local registry";
    $("#engine").textContent = `v${S.data.project?.engine_version || "4.0.0"}`;
    renderContext();
    renderFoot();
    banner("");
  } catch (e) {
    S.error = e.message;
    $("#health-dot").className = "dot";
    $("#health-text").textContent = "offline";
    banner(`Could not read /api/state: ${e.message}`, "bad");
  }
}

function downloadWalkforwardCsv() {
  if (typeof walkforwardChart !== "function" || typeof walkforwardChart.csv !== "function") return;
  const rows = visibleWfFolds();
  const text = walkforwardChart.csv(rows);
  const last = rows.length ? rows[rows.length - 1] : {};
  const oos = Array.isArray(last.oos) ? last.oos[last.oos.length - 1] : "report";
  const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `motor-walkforward-${String(oos || "report").replace(/[^0-9-]/g, "") || "report"}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}

document.addEventListener("change", (e) => {
  const limit = e.target.closest("[data-wf-limit]");
  if (!limit) return;
  wfLimit = limit.value;
  route();
});

document.addEventListener("click", (e) => {
  const wfBtn = e.target.closest("[data-wf-export]");
  if (wfBtn) { downloadWalkforwardCsv(); return; }
  const themeBtn = e.target.closest("#theme-btn");
  if (themeBtn) { toggleTheme(); return; }
  const runEl = e.target.closest("[data-run]");  if (runEl) { location.hash = `#/runs/${encodeURIComponent(runEl.dataset.run)}`; return; }
  const stEl = e.target.closest("[data-strategy]");
  if (stEl) { location.hash = `#/strategies/${encodeURIComponent(stEl.dataset.strategy)}`; return; }
  const logBtn = e.target.closest("[data-log]");
  if (logBtn) { S.logFilter = logBtn.dataset.log; route(); }
});

document.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" && e.key !== " ") return;
  const el = e.target.closest("[data-run][role='link'], [data-strategy][role='link']");
  if (!el) return;
  e.preventDefault();
  if (el.dataset.run) location.hash = `#/runs/${encodeURIComponent(el.dataset.run)}`;
  else location.hash = `#/strategies/${encodeURIComponent(el.dataset.strategy)}`;
});

document.addEventListener("change", (e) => {
  if (e.target.id === "f-strategy") { S.filters.corridor = e.target.value; route(); }
  if (e.target.id === "f-verdict") { S.filters.verdict = e.target.value; route(); }
  if (e.target.id === "cmp-strategy") { S.compare.strategy = e.target.value; S.compare.for = ""; route(false); }
  if (e.target.matches && e.target.matches("[data-cmp-run]")) {
    if (e.target.checked) S.compare.picked.add(e.target.dataset.cmpRun);
    else S.compare.picked.delete(e.target.dataset.cmpRun);
    route(false);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "f-q") {
    S.filters.q = e.target.value;
    const pos = e.target.selectionStart;
    route(false);
    const el = $("#f-q");
    if (el) { el.focus(); el.setSelectionRange(pos, pos); }
  }
});

$("#btn-new").onclick = () => newRunModal();
$("#btn-note").onclick = () => noteModal();
$("#btn-doctor").onclick = () => doctorModal();

$("#update-card").addEventListener("click", (e) => {
  const check = e.target.closest("[data-update-check]");
  if (check) { loadUpdate(true); return; }
  const copy = e.target.closest("[data-update-copy]");
  if (copy) { copyUpdateCommand(copy); return; }
  const hide = e.target.closest("[data-update-hide]");
  if (hide) {
    try { sessionStorage.setItem(UPDATE_HIDDEN_KEY, "1"); } catch (_) { /* private mode */ }
    $("#update-card").hidden = true;
  }
});

let lastNarrow = window.innerWidth < 760;
window.addEventListener("resize", () => {
  const n = window.innerWidth < 760;
  if (n === lastNarrow) return;
  lastNarrow = n;
  route(false);
});

/* ------------------------------------------------------------------- theme */
// "auto" follows the OS; "dark" forces it. Only dark needs forcing, so there is
// no light override to get out of sync with the prefers-color-scheme blocks.
const THEME_KEY = "btcquant.theme";

function applyTheme(mode) {
  const osDark = matchMedia("(prefers-color-scheme: dark)").matches;
  // `forced` decides the attribute; `dark` is the resulting appearance, which is
  // what the button must report even when the OS is the one making it dark.
  const forced = mode === "dark";
  const dark = forced || osDark;
  if (forced) document.documentElement.dataset.theme = "dark";
  else delete document.documentElement.dataset.theme;
  const btn = $("#theme-btn");
  if (btn) {
    const label = !dark ? "Dark" : forced ? "Dark active" : "Dark system";
    btn.setAttribute("aria-pressed", String(dark));
    btn.title = forced ? "Follow the system topic again" : "Force dark theme";
    btn.querySelector(".tl").textContent = label;
  }
}

function toggleTheme() {
  const nowDark = document.documentElement.dataset.theme === "dark";
  const next = nowDark ? "auto" : "dark";
  try { localStorage.setItem(THEME_KEY, next); } catch { /* private mode */ }
  applyTheme(next);
}

function initTheme() {
  let saved = null;
  try { saved = localStorage.getItem(THEME_KEY); } catch { /* private mode */ }
  const mode = saved === "dark" ? "dark" : "auto";
  applyTheme(mode);
  if (mode === "auto") {
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => applyTheme("auto"));
  }
}

function errorState() {
  const view = $("#view");
  if (!view) return;
  view.innerHTML = `<div class="card empty-card">
    <p class="k">Registry unavailable</p>
    <p class="muted">The dashboard could not read the local registry. Start <b class="mono">app/server.py</b> and retry.</p>
    <details class="error-help"><summary>What to check</summary>
      <ul class="reasons">
        <li>The server is running on <b class="mono">127.0.0.1:8787</b>.</li>
        <li>The page was opened from that address, not a copied file.</li>
        <li>The terminal did not print a database error.</li>
      </ul>
    </details>
    <p><button class="btn small" id="retry-registry" type="button">Retry</button></p>
  </div>`;
  view.setAttribute("aria-busy", "false");
  const button = $("#retry-registry");
  if (button) button.onclick = async () => { await refresh(); if (S.data) route(); else errorState(); };
}

(async function boot() {
  initTheme();
  loadUpdate(false);
  await refresh();
  if (S.data) route();
  else errorState();
  window.addEventListener("hashchange", route);
})();
