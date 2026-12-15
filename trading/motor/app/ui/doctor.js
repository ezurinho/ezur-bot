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

  function nextStep(info) {
    var i = info || {};
    if (i.registry == null || i.registry === "") return "Start app/server.py --port 8787, then reload this page.";
    if (i.missing && i.missing !== "nothing") {
      if (i.missing === "no runs in the registry") return "Run a spec, or open a registry with saved runs.";
      return "Restore the runner artifacts under runner/out and runner/validation, then reload.";
    }
    if (i.writable === false) return "Move the registry to a writable folder, or start it with --db on a writable path.";
    if (i.gateGaps) return "Run the selection cycle to fill the gates without data.";
    if (i.strategyReadiness && i.strategyReadiness.indexOf("0 of") === 0) return "No strategy has a clear run. Keep the registry as raw evidence.";
    if (i.oneAway > 0) return "Open the closest run and fill " + (i.closestBlocker || "the first blocked gate") + ".";
    if (i.paperOnly === false) return "This build is paper only. Remove the live order route before you run it.";
    if (i.releaseError || !i.latest) return "Set GH_TOKEN with read access, then run this check again.";
    if (newerVersion(i.latest, i.version)) return "Download the newer release from the project page.";
    return "No action needed.";
  }

  function setupRows(info) {
    var i = info || {};
    return [
      ["Installed version", i.version || "unknown"],
      ["Newer release", releaseText(i)],
      ["Browser", i.browser ? "connected" : "not connected"],
      ["UI split", i.uiScripts ? (i.uiScripts - 1) + " modules + app.js" : "not checked"],
      ["Registry", i.registry == null ? "not loaded" : i.registry + " runs"],
      ["Gate data", i.gateData || "not checked"],
      ["Strategy readiness", i.strategyReadiness || "not checked"],
      ["One gate away", i.oneAway == null ? "not checked" : i.oneAway + " runs · closest blocker " + (i.closestBlocker || "clear")],
      ["Paper only", i.paperOnly === false ? "off · live path" : "on · no live path"],
      ["Storage", i.writable == null ? "not checked" : i.writable ? "writable" : "read-only"],
      ["What is missing", i.missing || "nothing"],
      ["Last error", i.lastError || "none"],
      ["Next step", nextStep(i)]
    ];
  }

  function plain(rows) {
    return ["Check my setup"].concat((Array.isArray(rows) ? rows : []).map(function (row) {
      return row[0] + ": " + row[1];
    })).join("\n");
  }

  function setupHtml(rows) {
    var body = (Array.isArray(rows) ? rows : []).map(function (row) {
      return '<div class="doctor-row"><span>' + esc(row[0]) + '</span><b>' + esc(row[1]) + '</b></div>';
    }).join("");
    return '<h3 id="modal-title">Check my setup</h3><div class="doctor">' + body + '</div>' +
      '<div class="doctor-actions"><button class="btn small ghost" id="doctor-copy" type="button">Copy report</button><span class="hint" id="doctor-copy-msg" aria-live="polite"></span></div>' +
      '<p class="hint">This screen reads saved data. It does not run a backtest or change the registry.</p>';
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  return { rows: setupRows, plain: plain, html: setupHtml };
}));
