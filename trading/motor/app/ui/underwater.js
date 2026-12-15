/* Underwater time: how long each saved equity curve stayed below its peak.
 * Duration is read from the saved monthly equity, never from metrics.mdd.
 * A curve with fewer than two points is not drawn.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Underwater = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function fnum(value, digits) {
    return Number(value).toFixed(digits == null ? 1 : digits);
  }

  function short(text, limit) {
    var value = String(text == null ? "" : text);
    return value.length > limit ? value.slice(0, limit - 1) + "…" : value;
  }

  /* The equity is a monthly path. Peak is the running high-water mark.
   * An episode starts at the last peak and ends at the first value that
   * reaches it again. A final episode with no recovery stays open.
   */
  function series(equity) {
    var vals = (Array.isArray(equity) ? equity : []).map(Number).filter(function (v) {
      return isFinite(v) && v > 0;
    });
    if (vals.length < 2) return null;

    var peak = vals[0];
    var peakIndex = 0;
    var lowest = vals[0];
    var under = 0;
    var longest = { months: 0, depth: 0, start: null, end: null, recovered: true };
    var maxDepth = 0;
    var episodes = 0;

    for (var i = 1; i < vals.length; i += 1) {
      if (vals[i] >= peak) {
        if (under > 0) {
          episodes += 1;
          var depth = (peak - lowest) / peak * 100;
          maxDepth = Math.max(maxDepth, depth);
          if (under > longest.months || (under === longest.months && depth > longest.depth)) {
            longest = { months: under, depth: depth, start: peakIndex, end: i, recovered: true };
          }
          under = 0;
        }
        peak = vals[i];
        peakIndex = i;
        lowest = vals[i];
      } else {
        under += 1;
        if (vals[i] < lowest) lowest = vals[i];
        if (under > longest.months && !longest.recovered) {
          longest = { months: under, depth: (peak - lowest) / peak * 100, start: peakIndex, end: i, recovered: false };
        }
      }
    }

    if (under > 0) {
      episodes += 1;
      var openDepth = (peak - lowest) / peak * 100;
      maxDepth = Math.max(maxDepth, openDepth);
      if (under >= longest.months) {
        longest = { months: under, depth: openDepth, start: peakIndex, end: vals.length - 1, recovered: false };
      }
    }

    return {
      points: vals.length,
      months: longest.months,
      depth: longest.depth,
      maxDepth: maxDepth,
      episodes: episodes,
      still: under > 0,
      current: under,
      start: longest.start,
      end: longest.end,
      recovered: longest.recovered,
    };
  }

  function points(runs) {
    return (Array.isArray(runs) ? runs : []).map(function (run) {
      var stats = series(run && run.equity);
      if (!stats) return null;
      return {
        id: run.id || "",
        label: run.label || run.id || "run",
        version: run.version || "",
        verdict: run.verdict || "INCONCLUSIVE",
        months: stats.months,
        depth: stats.depth,
        maxDepth: stats.maxDepth,
        episodes: stats.episodes,
        still: stats.still,
        current: stats.current,
      };
    }).filter(Boolean).sort(function (a, b) {
      return b.months - a.months || b.depth - a.depth || a.label.localeCompare(b.label);
    });
  }

  function summary(rows) {
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) return { count: 0, longest: null, deepest: null, still: 0, median: null };
    var months = list.map(function (row) { return row.months; }).sort(function (a, b) { return a - b; });
    var mid = Math.floor(months.length / 2);
    var median = months.length % 2 ? months[mid] : (months[mid - 1] + months[mid]) / 2;
    return {
      count: list.length,
      longest: Math.max.apply(null, months),
      deepest: Math.max.apply(null, list.map(function (row) { return row.depth; })),
      still: list.filter(function (row) { return row.still; }).length,
      median: median,
    };
  }

  function status(row) {
    return row.still ? "under " + row.current + " mo" : "recovered";
  }

  function table(rows) {
    return '<details class="fold uw-data"><summary>All underwater runs, in text</summary>' +
      '<div class="table-wrap"><table class="table uw-table">' +
      '<caption>Longest time below the prior high for each saved run.</caption>' +
      '<thead><tr><th>Run</th><th class="num">Longest</th><th class="num">Depth</th><th>Status</th></tr></thead><tbody>' +
      rows.map(function (row) {
        return '<tr><td>' + esc(row.label) + '<div class="sub">v' + esc(row.version || "—") + '</div></td>' +
          '<td class="num">' + row.months + ' mo</td>' +
          '<td class="num">' + fnum(row.depth, 1) + '%</td>' +
          '<td>' + esc(status(row)) + '</td></tr>';
      }).join("") + '</tbody></table></div></details>';
  }

  function chart(rows) {
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) {
      return '<div class="empty">No saved run has a monthly equity curve with at least two points.</div>';
    }
    var s = summary(list);
    var shown = list.slice(0, 8);
    var narrow = typeof window !== "undefined" && window.innerWidth < 760;
    var W = narrow ? 380 : 760;
    var rowH = narrow ? 40 : 32;
    var m = { l: narrow ? 114 : 170, r: narrow ? 62 : 84, t: 18, b: 40 };
    var H = m.t + shown.length * rowH + m.b;
    var max = Math.max(12, Math.ceil(Math.max.apply(null, shown.map(function (row) { return row.months; })) / 12) * 12);
    var x = function (value) { return m.l + (value / max) * (W - m.l - m.r); };
    var tickStep = narrow && max > 48 ? 24 : 12;
    var ticks = [];
    for (var t = 0; t <= max; t += tickStep) ticks.push(t);

    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-labelledby="uw-chart-title" preserveAspectRatio="xMidYMid meet">' +
      '<title id="uw-chart-title">Months below the prior high for ' + s.count + ' saved runs</title>';
    ticks.forEach(function (tick) {
      svg += '<line x1="' + x(tick).toFixed(1) + '" x2="' + x(tick).toFixed(1) + '" y1="' + m.t + '" y2="' + (H - m.b) + '" stroke="var(--line-2)" stroke-width="1" vector-effect="non-scaling-stroke"/>';
      svg += '<text x="' + x(tick).toFixed(1) + '" y="' + (H - 12) + '" text-anchor="middle" font-size="9.5" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">' + (tick === 0 ? "0" : (tick / 12) + "y") + '</text>';
    });
    svg += '<text x="' + (W / 2) + '" y="' + (H - 1) + '" text-anchor="middle" font-size="9" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">months below the running high</text>';

    shown.forEach(function (row, i) {
      var y = m.t + i * rowH + 7;
      var width = Math.max(1.5, x(row.months) - m.l);
      var fill = row.still ? "var(--bad)" : "var(--accent)";
      var title = esc(row.label) + " · " + row.months + " months · " + fnum(row.depth, 1) + "% deep" + (row.still ? " · still under" : " · recovered");
      svg += '<text x="' + (m.l - (narrow ? 7 : 10)) + '" y="' + (y + 10) + '" text-anchor="end" font-size="' + (narrow ? 9.5 : 11) + '" fill="var(--fg)" font-weight="550">' + esc(short(row.label, narrow ? 14 : 21)) + '</text>';
      svg += '<g data-underwater-run="' + esc(row.id) + '"><title>' + title + '</title>';
      svg += '<rect x="' + m.l + '" y="' + y + '" width="' + width.toFixed(1) + '" height="14" fill="' + fill + '" opacity=".9"/>';
      svg += '<text x="' + (x(row.months) + 7).toFixed(1) + '" y="' + (y + 10) + '" font-size="' + (narrow ? 9 : 10) + '" fill="var(--mut)" font-family="Cascadia Mono, Consolas, monospace">' + row.months + ' mo · ' + fnum(row.depth, 1) + '%</text>';
      svg += '</g>';
    });
    svg += '</svg>';

    return '<div class="risk-summary uw-summary">' +
      '<div><span>Runs mapped</span><b>' + s.count + '</b></div>' +
      '<div><span>Longest</span><b>' + s.longest + ' mo</b></div>' +
      '<div><span>Still under</span><b>' + s.still + '/' + s.count + '</b></div>' +
      '<div><span>Deepest episode</span><b>' + fnum(s.deepest, 1) + '%</b></div>' +
      '</div><div class="chart">' + svg + '</div>' +
      '<div class="chart-legend"><span><i style="background:var(--accent)"></i>Recovered</span><span><i style="background:var(--bad)"></i>Still under the prior high</span></div>' +
      table(list);
  }

  return { series: series, points: points, summary: summary, chart: chart };
}));
