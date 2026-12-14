/* BTC Quant — router and boot. The views live in the modules above. */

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
  // The server names every run whose stored cells could not be read. The page
  // must say so too, or a damaged row looks like a clean one.
  const corrupt = S.data.corrupt_runs || [];
  if (corrupt.length) {
    const ids = corrupt.slice(0, 3).map((r) => r.id).join(", ");
    banner(`${corrupt.length} saved run${corrupt.length === 1 ? "" : "s"} with unreadable fields: ${ids}. The raw cells stay visible.`, "mid");
  }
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
