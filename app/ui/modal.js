/* Modal frame, the register-run form and the add-note form. */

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
  "strategy_id": "${sid}", "label": "new_config", "version": "1.0.1",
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
    msg.textContent = "Sending..."; msg.className = "muted";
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
      location.hash = "#/events";
      route();
    } else {
      $("#m-msg").textContent = `HTTP ${res.status}`;
      $("#m-msg").className = "bad";
    }
  };
  $("#m-note").focus();
}


/* The keys listed here are the ones wiring.js handles. Keep the sheet and the
   listener together: a key in the sheet that does nothing is a broken promise. */
const SHORTCUTS = [
  ["?", "open this shortcut sheet"],
  ["/", "search runs"],
  ["t", "switch light or dark"],
  ["Enter", "open the focused run or strategy"],
  ["Esc", "close a dialog"],
];

function shortcutsModal() {
  const rows = SHORTCUTS.map(([key, what]) =>
    `<div class="shortcut"><kbd>${esc(key)}</kbd><span>${esc(what)}</span></div>`).join("");
  modal(`<h3 id="modal-title">Keyboard shortcuts</h3>
    <p class="hint">These keys work when you are not typing in a field.</p>
    <div class="shortcut-list">${rows}</div>
    <div class="row"><span class="spacer"></span><button class="btn ghost" id="m-close" type="button">Close</button></div>`);
  $("#m-close").onclick = closeModal;
}
