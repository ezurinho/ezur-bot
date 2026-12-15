/* Wiring: data refresh, row clicks, filters, page actions and resize. */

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
  const keysBtn = e.target.closest("#btn-keys");
  if (keysBtn) { shortcutsModal(); return; }
  const copyRun = e.target.closest("[data-copy-run]");
  if (copyRun) { copyRunSummary(copyRun, copyRun.dataset.copyRun); return; }
  const exportBtn = e.target.closest("#f-export");
  if (exportBtn) { exportVisibleRuns(); return; }
  const sortBtn = e.target.closest("[data-sort]");
  if (sortBtn) {
    const key = sortBtn.dataset.sort;
    if (S.filters.sort !== key) { S.filters.sort = key; S.filters.dir = -1; }
    else if (S.filters.dir === -1) S.filters.dir = 1;
    else { S.filters.sort = ""; S.filters.dir = -1; }
    route();
    return;
  }
  const runEl = e.target.closest("[data-run]");
  if (runEl) { location.hash = `#/runs/${encodeURIComponent(runEl.dataset.run)}`; return; }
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

/* The keys the shortcut sheet lists. A field keeps its own keys, and a dialog
   that is already open keeps the focus. */
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.closest("input, textarea, select, [contenteditable='true']")) return;
  if (e.key === "?") { e.preventDefault(); if (!$("#modal-root").innerHTML) shortcutsModal(); return; }
  if (e.key === "/") {
    if (!S.data || $("#modal-root").innerHTML) return;
    e.preventDefault();
    if (location.hash !== "#/runs") { location.hash = "#/runs"; route(); }
    const search = $("#f-q");
    if (search) { search.focus(); search.select(); }
    return;
  }
  if (e.key === "t" || e.key === "T") { if (!$("#modal-root").innerHTML) toggleTheme(); }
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

