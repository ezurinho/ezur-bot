/* Paper readiness: saved runs that clear every saved gate.
   A missing gate is not a pass. This reads saved runs only. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else {
    root.Paper = factory();
    root.paperReadiness = root.Paper;
  }
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (char) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char];
    });
  }

  function dateText(value) {
    var text = String(value == null ? "" : value);
    return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.slice(0, 10) : "—";
  }

  function nameOf(run) {
    return (run && (run.label || run.id)) || "unnamed run";
  }

  function rowFor(run, keys) {
    var gates = run && run.gates ? run.gates : {};
    var pass = 0;
    var fail = 0;
    keys.forEach(function (key) {
      var gate = gates[key];
      if (!gate || gate.pass === null || gate.pass === undefined) return;
      if (gate.pass) pass += 1;
      else fail += 1;
    });
    var missing = keys.length - pass - fail;
    return {
      id: (run && run.id) || "",
      strategy_id: (run && run.strategy_id) || "",
      label: (run && run.label) || "",
      created_at: (run && run.created_at) || "",
      pass: pass,
      fail: fail,
      missing: missing,
      total: keys.length,
      clear: keys.length > 0 && missing === 0 && fail === 0
    };
  }

  function newer(a, b) {
    var at = String(a.created_at || "");
    var bt = String(b.created_at || "");
    if (at !== bt) return at > bt ? -1 : 1;
    return String(a.id).localeCompare(String(b.id));
  }

  function summary(runs, keys) {
    var list = Array.isArray(runs) ? runs : [];
    var gateKeys = Array.isArray(keys) ? keys : [];
    var clear = 0;
    var blind = 0;
    var failed = 0;
    var latest = [];
    list.forEach(function (run) {
      var gates = run && run.gates ? run.gates : {};
      var pass = 0;
      var fail = 0;
      for (var i = 0; i < gateKeys.length; i += 1) {
        var gate = gates[gateKeys[i]];
        if (!gate || gate.pass === null || gate.pass === undefined) continue;
        if (gate.pass) pass += 1;
        else fail += 1;
      }
      var missing = gateKeys.length - pass - fail;
      if (gateKeys.length > 0 && missing === 0 && fail === 0) clear += 1;
      if (missing > 0) blind += 1;
      else if (fail > 0) failed += 1;
      if (gateKeys.length && (latest.length < 5 || newer(run, latest[latest.length - 1]) < 0)) {
        var row = rowFor(run, gateKeys);
        latest.push(row);
        latest.sort(newer);
        if (latest.length > 5) latest.pop();
      }
    });
    return {
      runs: list.length,
      gates: gateKeys.length,
      clear: clear,
      blind: blind,
      failed: failed,
      latest: latest
    };
  }

  function stateOf(row) {
    if (row.clear) return { key: "clear", label: "clear" };
    if (row.missing > 0) return { key: "blind", label: "blind" };
    return { key: "fail", label: "fail" };
  }

  function latestList(rows) {
    var body = rows.map(function (row) {
      var state = stateOf(row);
      return '<li data-paper-run="' + esc(row.id) + '">' +
        '<a class="paper-run" href="#/runs/' + esc(encodeURIComponent(row.id)) + '">' +
        '<b>' + esc(nameOf(row)) + '</b>' +
        '<span>' + esc(row.strategy_id || "no strategy") + ' · ' + esc(dateText(row.created_at)) + '</span></a>' +
        '<span class="paper-figure"><b>' + row.pass + '</b> / ' + row.total + ' pass</span>' +
        '<span class="paper-state ' + state.key + '">' + state.label + '</span></li>';
    }).join("");
    return '<ul class="paper-runs" aria-label="Latest saved runs">' + body + '</ul>';
  }

  function latestTable(rows) {
    var body = rows.map(function (row) {
      var state = stateOf(row);
      return "<tr><td>" + esc(nameOf(row)) + '<span class="sub">' + esc(row.strategy_id || "no strategy") +
        '</span></td><td class="num">' + row.pass + '</td><td class="num">' + row.fail +
        '</td><td class="num">' + row.missing + '</td><td>' + state.label + "</td></tr>";
    }).join("");
    return '<details class="paper-data"><summary>Latest runs, in text</summary>' +
      '<div class="table-wrap"><table class="table"><caption>Latest saved runs and their gate checks</caption>' +
      '<thead><tr><th>Run</th><th class="num">Pass</th><th class="num">Fail</th>' +
      '<th class="num">No data</th><th>State</th></tr></thead><tbody>' + body +
      "</tbody></table></div></details>";
  }

  function strategySummary(runs, keys) {
    var list = Array.isArray(runs) ? runs : [];
    var gateKeys = Array.isArray(keys) ? keys : [];
    var byId = {};
    var order = [];
    list.forEach(function (run) {
      var id = (run && run.strategy_id) || "no strategy";
      if (!byId[id]) {
        byId[id] = { id: id, runs: 0, clear: 0, blind: 0, fail: 0 };
        order.push(id);
      }
      var row = rowFor(run, gateKeys);
      var entry = byId[id];
      entry.runs += 1;
      if (row.clear) entry.clear += 1;
      else if (row.missing > 0) entry.blind += 1;
      else entry.fail += 1;
    });
    return order.map(function (id) { return byId[id]; }).sort(function (a, b) {
      if (a.clear !== b.clear) return b.clear - a.clear;
      if (a.runs !== b.runs) return b.runs - a.runs;
      return a.id.localeCompare(b.id);
    });
  }

  function strategyChart(runs, keys) {
    var gateKeys = Array.isArray(keys) ? keys : [];
    if (!Array.isArray(runs) || !runs.length) {
      return '<div class="paper-empty" role="status">No saved runs yet. Register a run to see which strategy has clear evidence.</div>';
    }
    if (!gateKeys.length) {
      return '<div class="paper-empty" role="status">No gate list is configured.</div>';
    }
    var rows = strategySummary(runs, gateKeys);
    var withClear = rows.filter(function (row) { return row.clear > 0; }).length;
    var body = rows.map(function (row) {
      var state = row.clear > 0 ? "clear" : row.blind > 0 ? "blind" : "fail";
      var label = row.clear > 0 ? "has a clear run" : row.blind > 0 ? "blind gate" : "fails a gate";
      return '<li data-strategy="' + esc(row.id) + '">' +
        '<div class="strategy-name"><b>' + esc(row.id) + '</b><span>' + row.runs + ' saved run' + (row.runs === 1 ? "" : "s") + '</span></div>' +
        '<span class="strategy-figure"><b>' + row.clear + '</b> of ' + row.runs + ' clear</span>' +
        '<span class="paper-state ' + state + '">' + label + '</span></li>';
    }).join("");
    var table = rows.map(function (row) {
      return "<tr><td>" + esc(row.id) + '</td><td class="num">' + row.runs + '</td><td class="num">' + row.clear +
        '</td><td class="num">' + row.blind + '</td><td class="num">' + row.fail + "</td></tr>";
    }).join("");
    return '<div class="paper-strategy-lead"><b>' + withClear + '</b><span>of ' + rows.length +
      ' strategies have a clear run</span></div>' +
      '<ul class="paper-strategies" aria-label="Clear runs by strategy">' + body + '</ul>' +
      '<details class="paper-data"><summary>Strategies, in text</summary><div class="table-wrap"><table class="table">' +
      '<caption>Saved runs and clear runs by strategy</caption><thead><tr><th>Strategy</th><th class="num">Runs</th>' +
      '<th class="num">Clear</th><th class="num">Blind</th><th class="num">Fail</th></tr></thead><tbody>' + table +
      "</tbody></table></div></details>";
  }

  function blocksOf(run, keys) {
    var gates = run && run.gates ? run.gates : {};
    var out = [];
    keys.forEach(function (key) {
      var gate = gates[key];
      if (!gate || gate.pass === null || gate.pass === undefined) out.push({ key: key, state: "no data" });
      else if (!gate.pass) out.push({ key: key, state: "fail" });
    });
    return out;
  }

  function nearest(runs, keys) {
    var list = Array.isArray(runs) ? runs : [];
    var gateKeys = Array.isArray(keys) ? keys : [];
    if (!list.length || !gateKeys.length) {
      return { runs: list.length, gates: gateKeys.length, best: null, oneAway: 0, closest: [] };
    }
    var rows = list.map(function (run) {
      var row = rowFor(run, gateKeys);
      row.blocks = blocksOf(run, gateKeys);
      row.name = nameOf(run);
      return row;
    });
    rows.sort(function (a, b) {
      if (a.blocks.length !== b.blocks.length) return a.blocks.length - b.blocks.length;
      if (a.pass !== b.pass) return b.pass - a.pass;
      return newer(a, b);
    });
    var oneAway = 0;
    rows.forEach(function (row) { if (row.blocks.length === 1) oneAway += 1; });
    return { runs: list.length, gates: gateKeys.length, best: rows[0], oneAway: oneAway, closest: rows.slice(0, 3) };
  }

  function blockerText(blocks) {
    var shown = blocks.slice(0, 3).map(function (block) { return block.key + " " + block.state; });
    if (blocks.length > 3) shown.push("+" + (blocks.length - 3) + " more");
    return shown.join(" · ");
  }

  function nearestState(row) {
    if (!row.blocks.length) return { key: "clear", label: "clear" };
    if (row.blocks.length === 1) return { key: "blind", label: "one gate away" };
    return { key: "fail", label: row.blocks.length + " gates away" };
  }

  function nearestChart(runs, keys) {
    if (!Array.isArray(runs) || !runs.length) {
      return '<div class="paper-empty" role="status">No saved runs yet. Register a run to see the closest one.</div>';
    }
    if (!Array.isArray(keys) || !keys.length) {
      return '<div class="paper-empty" role="status">No gate list is configured.</div>';
    }
    var n = nearest(runs, keys);
    var best = n.best;
    var note = n.oneAway
      ? (n.oneAway === 1 ? "One saved run is one gate away." : n.oneAway + " saved runs are one gate away.")
      : (best.blocks.length === 0
        ? "One saved run clears every gate."
        : "No saved run is one gate away. The closest run is " + best.blocks.length + " gates away.");
    var closest = '<div class="paper-nearest-run"><b>' + esc(best.name) + '</b><span>' +
      esc(best.strategy_id || "no strategy") + ' · ' + esc(dateText(best.created_at)) + '</span><em>' +
      esc(best.blocks.length ? blockerText(best.blocks) : "every gate passes") + '</em></div>';
    var list = n.closest.map(function (row) {
      var state = nearestState(row);
      return '<li data-nearest-run="' + esc(row.id) + '"><b>' + esc(row.name) + '</b><span>' + row.pass + ' of ' + row.total +
        ' pass</span><span class="paper-state ' + state.key + '">' + state.label + '</span></li>';
    }).join("");
    var table = n.closest.map(function (row) {
      var state = nearestState(row);
      return "<tr><td>" + esc(row.name) + '<span class="sub">' + esc(row.strategy_id || "no strategy") +
        '</span></td><td class="num">' + row.pass + '</td><td>' + esc(row.blocks.length ? blockerText(row.blocks) : "none") +
        '</td><td>' + state.label + "</td></tr>";
    }).join("");
    return '<div class="paper-nearest-lead"><b>' + n.oneAway + '</b><span>saved runs are one gate away</span></div>' +
      '<p class="paper-note">' + esc(note) + '</p>' + closest +
      '<ul class="paper-nearest-runs" aria-label="Runs closest to a clear">' + list + '</ul>' +
      '<details class="paper-data"><summary>Closest runs, in text</summary><div class="table-wrap"><table class="table">' +
      '<caption>Runs closest to a clear</caption><thead><tr><th>Run</th><th class="num">Pass</th><th>Blockers</th>' +
      '<th>State</th></tr></thead><tbody>' + table + "</tbody></table></div></details>";
  }

  function chart(runs, keys) {
    var list = Array.isArray(runs) ? runs : [];
    var gateKeys = Array.isArray(keys) ? keys : [];
    if (!list.length) {
      return '<div class="paper-empty" role="status">No saved runs yet. Register a run to see whether it clears every gate.</div>';
    }
    if (!gateKeys.length) {
      return '<div class="paper-empty" role="status">No gate list is configured.</div>';
    }
    var s = summary(list, gateKeys);
    var note = s.clear
      ? (s.clear === 1
        ? "One saved run clears every gate. Read it before you use it."
        : s.clear + " saved runs clear every gate. Read each one before you use it.")
      : "No saved run clears every gate. Keep the registry as raw evidence.";
    return '<div class="paper-hero">' +
      '<div class="paper-lead"><span class="paper-only">Paper only</span>' +
      '<div class="paper-count"><b>' + s.clear + '</b><span>of ' + s.runs +
      " saved runs clear every gate</span></div>" +
      '<p class="paper-note">' + note + "</p></div>" +
      '<dl class="paper-facts" aria-label="Paper readiness counts">' +
      '<div><dt>Saved runs</dt><dd>' + s.runs + "</dd></div>" +
      '<div><dt>Runs with a blind gate</dt><dd>' + s.blind + "</dd></div>" +
      '<div><dt>Runs that fail a gate</dt><dd>' + s.failed + "</dd></div></dl></div>" +
      '<h4 class="paper-sub">Latest runs</h4>' + latestList(s.latest) + latestTable(s.latest);
  }

  return { row: rowFor, summary: summary, strategies: strategySummary, nearest: nearest, chart: chart, nearestChart: nearestChart, strategyChart: strategyChart };
}));
