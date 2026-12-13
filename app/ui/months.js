/* Month spread: the real monthly returns behind every saved equity curve.
 * A run with fewer than two positive points has no month and is not drawn.
 * The card pools months across runs; it never averages runs into one curve.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Months = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var BINS = [-Infinity, -10, -5, 0, 5, 10, Infinity];
  var LABELS = ["≤ -10", "-10…-5", "-5…0", "0…5", "5…10", "≥ 10"];

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function fnum(value, digits) {
    return Number(value).toFixed(digits == null ? 1 : digits);
  }

  function median(values) {
    var list = (Array.isArray(values) ? values : []).slice().sort(function (a, b) { return a - b; });
    if (!list.length) return null;
    var mid = Math.floor(list.length / 2);
    return list.length % 2 ? list[mid] : (list[mid - 1] + list[mid]) / 2;
  }

  /* Returns in percent. The first equity point has no previous month. */
  function monthReturns(equity) {
    var vals = (Array.isArray(equity) ? equity : []).map(Number).filter(function (v) {
      return isFinite(v) && v > 0;
    });
    if (vals.length < 2) return null;
    var out = [];
    for (var i = 1; i < vals.length; i += 1) {
      var value = (vals[i] / vals[i - 1] - 1) * 100;
      if (isFinite(value)) out.push(value);
    }
    return out.length ? out : null;
  }

  function points(runs) {
    return (Array.isArray(runs) ? runs : []).map(function (run) {
      var returns = monthReturns(run && run.equity);
      if (!returns) return null;
      return {
        id: run.id || "",
        label: run.label || run.id || "run",
        version: run.version || "",
        months: returns.length,
        returns: returns,
        median: median(returns),
        best: Math.max.apply(null, returns),
        worst: Math.min.apply(null, returns),
        positive: returns.filter(function (v) { return v > 0; }).length,
      };
    }).filter(Boolean).sort(function (a, b) {
      return b.median - a.median || b.months - a.months || a.label.localeCompare(b.label);
    });
  }

  function pooled(rows) {
    var all = [];
    (Array.isArray(rows) ? rows : []).forEach(function (row) {
      all = all.concat(row.returns);
    });
    return all;
  }

  function bins(values) {
    var counts = LABELS.map(function () { return 0; });
    (Array.isArray(values) ? values : []).forEach(function (value) {
      for (var i = 0; i < LABELS.length; i += 1) {
        if (value < BINS[i + 1]) { counts[i] += 1; return; }
      }
    });
    return counts.map(function (count, i) {
      return { label: LABELS[i], count: count };
    });
  }

  function summary(rows) {
    var all = pooled(rows);
    if (!all.length) return { runs: 0, months: 0, median: null, positive: 0, best: null, worst: null };
    return {
      runs: rows.length,
      months: all.length,
      median: median(all),
      positive: all.filter(function (v) { return v > 0; }).length,
      best: Math.max.apply(null, all),
      worst: Math.min.apply(null, all),
    };
  }

  function table(rows) {
    if (!rows.length) return "";
    return '<details class="fold uw-data"><summary>All runs with monthly returns, in text</summary>' +
      '<div class="table-wrap"><table class="table uw-table">' +
      '<caption>Monthly returns per saved run, in percent.</caption>' +
      '<thead><tr><th>Run</th><th class="num">Months</th><th class="num">Median</th><th class="num">Best</th><th class="num">Worst</th></tr></thead><tbody>' +
      rows.map(function (row) {
        return '<tr><td>' + esc(row.label) + '<div class="sub">v' + esc(row.version || "—") + '</div></td>' +
          '<td class="num">' + row.months + '</td>' +
          '<td class="num">' + fnum(row.median, 2) + '%</td>' +
          '<td class="num">' + fnum(row.best, 2) + '%</td>' +
          '<td class="num">' + fnum(row.worst, 2) + '%</td></tr>';
      }).join("") + '</tbody></table></div></details>';
  }

  function chart(rows) {
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) {
      return '<div class="empty">No saved run has a monthly equity curve with at least two points.</div>';
    }
    var s = summary(list);
    var counts = bins(pooled(list));
    var max = Math.max.apply(null, counts.map(function (bin) { return bin.count; }));
    max = Math.max(1, max);
    var W = 720;
    var H = 250;
    var m = { l: 40, r: 18, t: 20, b: 52 };
    var slot = (W - m.l - m.r) / counts.length;
    var bar = slot * 0.62;
    var y = function (value) { return H - m.b - (value / max) * (H - m.t - m.b); };
    var ticks = [0, Math.ceil(max / 2), max];

    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="month-chart-title" preserveAspectRatio="xMidYMid meet">' +
      '<title id="month-chart-title">Monthly return spread across ' + s.months + ' months in ' + s.runs + ' saved runs</title>';
    ticks.forEach(function (tick) {
      svg += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y(tick).toFixed(1) + '" y2="' + y(tick).toFixed(1) + '" stroke="var(--line-2)" stroke-width="1" vector-effect="non-scaling-stroke"/>' +
        '<text x="' + (m.l - 7) + '" y="' + (y(tick) + 3).toFixed(1) + '" text-anchor="end" font-size="9.5" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">' + tick + '</text>';
    });
    counts.forEach(function (bin, i) {
      var x = m.l + i * slot + (slot - bar) / 2;
      var top = y(bin.count);
      var fill = BINS[i] < 0 ? "var(--bad)" : "var(--accent)";
      var height = Math.max(bin.count ? 2 : 0, H - m.b - top);
      svg += '<g data-month-bin="' + esc(bin.label) + '"><title>' + esc(bin.label) + '%: ' + bin.count + ' months</title>' +
        '<rect x="' + x.toFixed(1) + '" y="' + top.toFixed(1) + '" width="' + bar.toFixed(1) + '" height="' + height.toFixed(1) + '" fill="' + fill + '" opacity=".9"/>' +
        '<text x="' + (x + bar / 2).toFixed(1) + '" y="' + (top - 5).toFixed(1) + '" text-anchor="middle" font-size="10" fill="var(--mut)" font-family="Cascadia Mono, Consolas, monospace">' + bin.count + '</text>' +
        '<text x="' + (x + bar / 2).toFixed(1) + '" y="' + (H - 24) + '" text-anchor="middle" font-size="9" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">' + esc(bin.label) + '</text></g>';
    });
    svg += '<text x="' + (W / 2) + '" y="' + (H - 3) + '" text-anchor="middle" font-size="9" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">monthly return, percent</text>';
    svg += '</svg>';

    return '<div class="risk-summary uw-summary">' +
      '<div><span>Months pooled</span><b>' + s.months + '</b></div>' +
      '<div><span>Runs with months</span><b>' + s.runs + '</b></div>' +
      '<div><span>Median month</span><b>' + fnum(s.median, 2) + '%</b></div>' +
      '<div><span>Positive months</span><b>' + s.positive + '/' + s.months + '</b></div>' +
      '</div><div class="chart">' + svg + '</div>' +
      '<div class="chart-legend"><span><i style="background:var(--accent)"></i>Zero or positive</span><span><i style="background:var(--bad)"></i>Negative</span><span>Best ' + fnum(s.best, 2) + '% · worst ' + fnum(s.worst, 2) + '%</span></div>' +
      table(list);
  }

  return { monthReturns: monthReturns, points: points, summary: summary, bins: bins, chart: chart };
}));
