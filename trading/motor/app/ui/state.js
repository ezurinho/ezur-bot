/* Dashboard state, selectors and the page map. The views read saved data only. */

const S = {
  data: null,
  results: null,
  error: null,
  // sort: "" keeps registry order. dir: -1 puts the best value first, 1 the worst.
  filters: { corridor: "", verdict: "", q: "", sort: "", dir: -1 },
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

const PAGE = {
  summary: ["Summary", "Cycle status, verdicts and pipeline gaps"],
  strategies: ["Strategies", "Hypotheses, rules and registered versions"],
  runs: ["Runs", "Append-only registry of backtests with their gates"],
  compare: ["Compare", "Variants of a strategy against buy & hold"],
  runner: ["Runner", "Deterministic artifacts: spec → result.json, no invented numbers"],
  events: ["Events", "Auditable log: appended, never edited"],
  project: ["Project", "Dataset, artifacts and API contract"],
};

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

function verdictSummary(rs) {
  const c = rs.reduce((a, r) => ({ ...a, [r.verdict]: (a[r.verdict] || 0) + 1 }), {});
  return ["APPROVED", "INCONCLUSIVE", "REJECTED"].filter((v) => c[v]).map((v) => `${c[v]} ${VERDICT_TAG[v].toLowerCase()}`).join(" · ") || "no runs";
}

