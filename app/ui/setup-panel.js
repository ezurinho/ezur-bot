/* Setup check and the update strip. Both read saved data and the release feed. */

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
  const nearestClear = Paper.nearest(runs, SAVED_GATE_KEYS);
  const info = {
    version: S.data.project?.app_version || S.data.project?.engine_version || "unknown",
    latest,
    releaseError,
    writable,
    paperOnly: true,
    browser: true,
    // The page counts its own modules, so the row reports the split that is
    // running, not a number written in this file.
    uiScripts: document.querySelectorAll("script[src$='.js']").length,
    registry: runs.length,
    gateData: gateRows.length ? `${gateRows.length - blind} of ${gateRows.length} gates with data` : "not checked",
    gateGaps: blind > 0,
    strategyReadiness: (() => {
      const rows = Paper.strategies(runs, SAVED_GATE_KEYS);
      const clear = rows.filter((row) => row.clear > 0).length;
      return `${clear} of ${rows.length} strategies clear`;
    })(),
    oneAway: nearestClear.oneAway,
    closestBlocker: nearestClear.best && nearestClear.best.blocks.length
      ? nearestClear.best.blocks[0].key + " " + nearestClear.best.blocks[0].state
      : "clear",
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


/* Plain text for one run: short enough to paste into a note or a chat, and
   every number comes from the same formatters the page shows. */
function runSummaryText(run) {
  const m = run.metrics || {};
  const ci = Array.isArray(m.pf_ci95) && m.pf_ci95[0] != null
    ? `${fnum(m.pf_ci95[0], 2)}–${fnum(m.pf_ci95[1], 2)}` : "—";
  const bar = run.params?.bar ? ` ${run.params.bar}` : "";
  return [
    `${run.label} · ${run.id}`,
    `${run.strategy_id}${bar} · v${run.version}`,
    `verdict: ${run.verdict} · net pf ${fnum(m.pf_net, 2)} (95% ${ci}) · t ${fsigned(m.t_stat, 2)}`,
    `mdd ${fpct(m.mdd)} · expectancy ${fsigned(m.exp_net_r, 3)} R · with 2× cost ${fsigned(m.exp_stress_r, 3)} R`,
    `cycle ${run.cycle_id}`,
  ].join("\n");
}

async function copyRunSummary(button, id) {
  const run = (S.data?.runs || []).find((r) => r.id === id);
  if (!run) { banner("That run is not in the loaded registry.", "bad"); return; }
  const label = button.textContent;
  try {
    await copyText(runSummaryText(run));
    button.textContent = "copied";
  } catch (_) {
    button.textContent = "copy failed";
  }
  setTimeout(() => { if (button.isConnected) button.textContent = label; }, 1600);
}
