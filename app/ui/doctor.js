/* Flat setup check. Pure rows: the browser passes saved state, tests pass fixtures. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.setupCheck = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function setupRows(info) {
    var i = info || {};
    return [
      ["Installed version", i.version || "unknown"],
      ["Newer release", i.latest && i.version && i.latest !== i.version ? "yes · " + i.latest : i.latest ? "no" : "not checked"],
      ["Browser", i.browser ? "connected" : "not connected"],
      ["Registry", i.registry ? i.registry + " runs" : "not loaded"],
      ["What is missing", i.missing || "nothing"],
      ["Last error", i.lastError || "none"]
    ];
  }

  function setupHtml(rows) {
    var body = (Array.isArray(rows) ? rows : []).map(function (row) {
      return '<div class="doctor-row"><span>' + esc(row[0]) + '</span><b>' + esc(row[1]) + '</b></div>';
    }).join("");
    return '<h3 id="modal-title">Check my setup</h3><div class="doctor">' + body + '</div><p class="hint">This screen reads saved data. It does not run a backtest or change the registry.</p>';
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  return { rows: setupRows, html: setupHtml };
}));
