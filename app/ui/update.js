/* Flat update card. Pure markup: tests pass fixtures, the page passes the API. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else {
    root.UpdateCheck = factory();
    root.updateCheckView = root.UpdateCheck;
  }
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var RELEASE_PAGE = "https://github.com/ezurinho/motor-ia-estrategias-btc/releases/latest";

  function parseVersion(value) {
    var match = /^v?(\d+)\.(\d+)\.(\d+)$/.exec(String(value == null ? "" : value).trim());
    if (!match) return null;
    return [Number(match[1]), Number(match[2]), Number(match[3])];
  }

  function newerVersion(latest, installed) {
    var a = parseVersion(latest);
    var b = parseVersion(installed);
    if (!a || !b) return false;
    for (var i = 0; i < 3; i += 1) {
      if (a[i] !== b[i]) return a[i] > b[i];
    }
    return false;
  }

  function shown(value) {
    if (!value || value === "unknown") return "unknown";
    return parseVersion(value) ? "v" + value : String(value);
  }

  function describe(status) {
    status = status || {};
    var latest = status.latest;
    var current = status.current;
    var newer = status.update === "newer" || newerVersion(latest, current);
    var error = String(status.error || "").trim();
    if (error && !error.match(/[.!?]$/)) error += ".";
    if (status.stale && latest) {
      return String(latest) + " is the last release this app could see. The latest check failed: " + error;
    }
    if (newer) return "v" + latest + " is available. This app is running " + shown(current) + ".";
    if (latest && status.update === "current") return "This app is running the latest published release.";
    if (latest) return "Latest published release: v" + latest + ".";
    return error ? "Latest release not checked. " + error : "Latest release not checked.";
  }

  function installNote(status) {
    var install = status.install || {};
    var newer = status.update === "newer" || newerVersion(status.latest, status.current);
    if (!newer) return "";
    if (install.mode === "source") {
      return "Source checkout: nothing is installed for you. Copy the command, run it in the checkout, then restart the server.";
    }
    if (install.mode === "frozen") {
      return "The app does not replace its own executable. Download the newer Windows build from the release page and run it.";
    }
    return "";
  }

  function actions(status) {
    var install = status.install || {};
    var newer = status.update === "newer" || newerVersion(status.latest, status.current);
    var notes = status.notes_url || status.release_url || RELEASE_PAGE;
    var page = status.release_url || notes;
    var out = "";
    if (newer && install.mode === "source" && install.command) {
      out += '<button type="button" data-update-copy="' + esc(install.command) + '">Copy ' + esc(install.command) + "</button>";
    }
    if (newer && install.mode === "frozen") {
      out += '<a class="update-link" href="' + esc(page) + '" target="_blank" rel="noopener">Download ' + esc(shown(status.latest)) + "</a>";
    }
    out += '<a class="update-link" href="' + esc(notes) + '" target="_blank" rel="noopener">Release notes</a>';
    if (page !== notes) {
      out += '<a class="update-link" href="' + esc(page) + '" target="_blank" rel="noopener">Open release page</a>';
    }
    out += '<button type="button" data-update-check>Check now</button>' +
      '<button type="button" data-update-hide>Hide</button>';
    return out;
  }

  function html(status) {
    status = status || {};
    var current = status.current || "unknown";
    var latest = status.latest || "not checked";
    var checked = status.checked_at ? "checked " + status.checked_at : "not checked yet";
    var cached = status.cached ? " (cached)" : "";
    var note = installNote(status);
    return '<div class="update-card-head"><strong>Update</strong>' +
      '<span class="hint">' + esc(checked + cached) + "</span></div>" +
      '<div class="update-facts">' +
      "<span>Installed <b>" + esc(shown(current)) + "</b></span>" +
      "<span>Latest <b>" + esc(latest === "not checked" ? latest : shown(latest)) + "</b></span>" +
      "</div>" +
      '<p class="update-msg">' + esc(describe(status)) + "</p>" +
      (note ? '<p class="update-msg">' + esc(note) + "</p>" : "") +
      '<div class="update-actions">' + actions(status) + "</div>";
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  return { newer: newerVersion, parse: parseVersion, describe: describe, html: html };
}));
