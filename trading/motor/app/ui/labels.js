/* Verdict words, tags and the gate table. The runner and the registry share them. */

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

function vtag(v) {
  return `<span class="vtag ${esc(v)}"><span class="dot"></span>${esc(VERDICT_TAG[v] || v)}</span>`;
}
function fileTag(ok, unreadable) {
  // A file that exists but cannot be read is not missing: the server says so
  // and the page must not hide it behind the same word.
  const word = unreadable ? "Unreadable" : ok ? "Verified" : "Missing";
  return `<span class="vtag ${ok && !unreadable ? "APPROVED" : "REJECTED"}"><span class="dot"></span>${word}</span>`;
}
function ciText(ci) {
  // A corrupt metrics cell is {}: the interval is absent, not zero.
  return ci?.[0] == null ? "—" : `${fnum(ci[0], 2)} – ${fnum(ci[1], 2)}`;
}
function corruptNote(row) {
  const bad = row.corrupt || [];
  if (!bad.length) return "";
  return `<p class="muted small">Unreadable fields: ${bad.map(esc).join(", ")}. The raw cells stay visible.</p>`;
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
    const THRESH = { required: "req.", "±20%": "±20%" };
    const VAL = {
      included: "Included", excluded: "Absent", pending: "Pending",
      "n/a (intraday)": "not applicable",
      "flat": "flat", "isolated peak": "isolated peak",
      "plano": "flat", "pico aislado": "isolated peak",
    };
    const known = VAL[String(g.value)];
    const val = known || esc(g.value);
    const lim = THRESH[String(g.threshold)] || (known ? "req." : esc(g.threshold));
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

/* Charts and view renderers live in charts.js and overview.js. */


/* Runs-page sort: the three numeric columns. A metric that is absent returns
   null so the row sinks; it never counts as zero. */
const RUN_SORT = { pf: "pf_net", t: "t_stat", mdd: "mdd" };
function runSortValue(run, key) {
  const v = (run.metrics || {})[RUN_SORT[key]];
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}
function runSortTh(f, key, label) {
  const on = f.sort === key, dir = on ? (f.dir === 1 ? "ascending" : "descending") : "none";
  const arrow = on ? (f.dir === 1 ? "\u2191" : "\u2193") : "";
  return `<th class="num" aria-sort="${dir}"><button class="th-sort" type="button" data-sort="${key}" title="Sort runs by ${esc(label)}">${esc(label)}<span class="sort-arrow" aria-hidden="true">${arrow}</span></button></th>`;
}
