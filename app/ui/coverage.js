/* Gate coverage: pass, fail and no data for every saved gate.
   A gate with no data is not a pass. The chart counts saved runs only. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else {
    root.Coverage = factory();
    root.coverageChart = root.Coverage;
  }
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function points(runs, keys) {
    var list = Array.isArray(runs) ? runs : [];
    var gateKeys = Array.isArray(keys) ? keys : [];
    return gateKeys.map(function (key) {
      var pass = 0;
      var fail = 0;
      var missing = 0;
      list.forEach(function (run) {
        var gate = run && run.gates ? run.gates[key] : null;
        if (!gate || gate.pass === null || gate.pass === undefined) missing += 1;
        else if (gate.pass) pass += 1;
        else fail += 1;
      });
      var total = pass + fail + missing;
      return {
        key: key,
        pass: pass,
        fail: fail,
        missing: missing,
        total: total,
        share: total ? pass / total : 0,
        blind: pass + fail === 0 && missing > 0
      };
    });
  }

  function summary(rows) {
    var list = Array.isArray(rows) ? rows : [];
    var withData = list.filter(function (row) { return row.pass + row.fail > 0; }).length;
    var blind = list.filter(function (row) { return row.missing > 0; }).length;
    var noData = list.filter(function (row) { return row.blind; }).length;
    return {
      gates: list.length,
      withData: withData,
      blind: blind,
      noData: noData,
      runs: list.length ? list[0].total : 0
    };
  }

  function order(rows) {
    return rows.slice().sort(function (a, b) {
      return (b.missing - a.missing) || (a.share - b.share) || String(a.key).localeCompare(String(b.key));
    });
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (char) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char];
    });
  }

  function width(value, total) {
    return total ? ((value / total) * 100).toFixed(2) + "%" : "0%";
  }

  function chart(rows, labels) {
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) {
      return '<div class="empty">No saved runs yet. The coverage card needs a registry with saved runs.</div>';
    }
    var s = summary(list);
    var names = labels || {};
    var ordered = order(list);
    var body = ordered.map(function (row) {
      var name = names[row.key] || row.key;
      var aria = name + ": " + row.pass + " pass, " + row.fail + " fail, " + row.missing + " no data";
      var note = row.fail + " fail" + (row.missing ? " · " + row.missing + " no data" : "");
      return '<div class="cov-row" role="listitem" data-gate="' + esc(row.key) + '">' +
        '<div class="cov-head"><b>' + esc(name) + '</b>' +
        (row.blind ? '<span class="cov-badge">no data</span>' : "") +
        '<span class="cov-count">' + row.pass + " / " + row.total + " pass</span></div>" +
        '<div class="cov-track" role="img" aria-label="' + esc(aria) + '" title="' + esc(aria) + '">' +
        '<i class="cov-pass" style="width:' + width(row.pass, row.total) + '"></i>' +
        '<i class="cov-fail" style="width:' + width(row.fail, row.total) + '"></i>' +
        '<i class="cov-na" style="width:' + width(row.missing, row.total) + '"></i>' +
        "</div>" +
        '<div class="cov-note">' + esc(note) + "</div></div>";
    }).join("");
    var table = ordered.map(function (row) {
      var name = names[row.key] || row.key;
      return "<tr><td>" + esc(name) + '</td><td class="num">' + row.pass +
        '</td><td class="num">' + row.fail + '</td><td class="num">' + row.missing +
        '</td><td class="num">' + Math.round(row.share * 100) + "%</td></tr>";
    }).join("");
    return '<div class="cov-summary" role="group" aria-label="Gate coverage summary">' +
      '<div><span>Gates with data</span><b>' + s.withData + " / " + s.gates + "</b></div>" +
      '<div><span>Gates with a blind spot</span><b>' + s.blind + "</b></div>" +
      '<div><span>Saved runs</span><b>' + s.runs + "</b></div></div>" +
      '<div class="cov-grid" role="list" aria-label="Gate coverage by saved run">' + body + "</div>" +
      '<details class="cov-data"><summary>All gate coverage, in text</summary>' +
      '<table class="table"><caption>Gate coverage across ' + s.runs + ' saved runs</caption>' +
      '<thead><tr><th>Gate</th><th class="num">Pass</th><th class="num">Fail</th>' +
      '<th class="num">No data</th><th class="num">Pass share</th></tr></thead>' +
      "<tbody>" + table + "</tbody></table></details>";
  }

  return { points: points, summary: summary, chart: chart };
}));
