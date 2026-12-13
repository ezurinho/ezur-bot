/* Flat setup check. Pure rows: the browser passes saved state, tests pass fixtures. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else {
    root.SetupCheck = factory();
    root.setupCheck = root.SetupCheck;
  }
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function newerVersion(latest, installed) {
    if (!latest) return null;
    if (!installed || installed === "unknown") return true;
    var a = String(latest).split(".").map(Number);
    var b = String(installed).split(".").map(Number);
    var len = Math.max(a.length, b.length);
    for (var i = 0; i < len; i += 1) {
      if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) > (b[i] || 0);
    }
    return false;
  }

  function releaseText(i) {
    if (i.latest) {
      if (!i.version || i.version === "unknown") return "latest " + i.latest;
      return newerVersion(i.latest, i.version) ? "yes · " + i.latest : "no · latest " + i.latest;
    }
    return "not checked · " + (i.releaseError || "no release feed");
  }

  function setupRows(info) {
    var i = info || {};
    return [
      ["Installed version", i.version || "unknown"],
      ["Newer release", releaseText(i)],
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
