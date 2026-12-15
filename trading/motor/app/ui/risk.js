/* Flat risk map: saved runs plotted by net profit factor and max drawdown.
 * A run without both real numbers is not drawn. A deep drawdown never hides
 * behind a good PF: the x axis is the saved max drawdown, not a score.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Risk = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function points(runs) {
    return (Array.isArray(runs) ? runs : []).map(function (run) {
      var m = run && run.metrics ? run.metrics : {};
      var pf = Number(m.pf_net);
      var mdd = Math.abs(Number(m.mdd));
      if (m.pf_net == null || m.mdd == null || !isFinite(pf) || !isFinite(mdd)) return null;
      return {
        id: run.id || "",
        label: run.label || run.id || "run",
        pf: pf,
        mdd: mdd * 100,
        trades: isFinite(Number(m.n)) ? Number(m.n) : null,
        verdict: run.verdict || "INCONCLUSIVE"
      };
    }).filter(Boolean).sort(function (a, b) {
      return a.mdd - b.mdd || b.pf - a.pf;
    });
  }

  function summary(rows) {
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) return { count: 0, above: 0, worst: null, median: null };
    var pfs = list.map(function (row) { return row.pf; }).sort(function (a, b) { return a - b; });
    var mid = Math.floor(pfs.length / 2);
    var median = pfs.length % 2 ? pfs[mid] : (pfs[mid - 1] + pfs[mid]) / 2;
    return {
      count: list.length,
      above: list.filter(function (row) { return row.pf > 1; }).length,
      worst: Math.max.apply(null, list.map(function (row) { return row.mdd; })),
      median: median
    };
  }

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function fnum(value, digits) {
    return Number(value).toFixed(digits == null ? 2 : digits);
  }

  function color(verdict) {
    if (verdict === "APPROVED") return "var(--ok)";
    if (verdict === "REJECTED") return "var(--bad)";
    return "var(--mid)";
  }

  function chart(rows) {
    var list = Array.isArray(rows) ? rows : [];
    if (!list.length) {
      return '<div class="empty">No saved run has both a net PF and a max drawdown.</div>';
    }
    var s = summary(list);
    var W = 720;
    var H = 300;
    var m = { l: 54, r: 24, t: 16, b: 42 };
    var maxMdd = Math.max(5, Math.ceil(Math.max.apply(null, list.map(function (row) { return row.mdd; })) / 5) * 5);
    var maxPf = Math.max(1.2, Math.ceil(Math.max.apply(null, list.map(function (row) { return row.pf; })) * 10) / 10);
    var x = function (value) { return m.l + (value / maxMdd) * (W - m.l - m.r); };
    var y = function (value) { return H - m.b - (value / maxPf) * (H - m.t - m.b); };
    var xTicks = [0, maxMdd / 2, maxMdd];
    var yTicks = [0, 0.5, 1, maxPf];

    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Net profit factor against max drawdown for ' + s.count + ' saved runs" preserveAspectRatio="xMidYMid meet">';
    svg += '<title>Net profit factor against max drawdown for ' + s.count + ' saved runs</title>';
    xTicks.forEach(function (tick) {
      svg += '<line x1="' + x(tick).toFixed(1) + '" x2="' + x(tick).toFixed(1) + '" y1="' + m.t + '" y2="' + (H - m.b) + '" stroke="var(--line-2)" stroke-width="1" vector-effect="non-scaling-stroke"/>';
      svg += '<text x="' + x(tick).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="9.5" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">' + (tick === 0 ? "0%" : fnum(tick, 0) + "%") + '</text>';
    });
    yTicks.forEach(function (tick) {
      svg += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y(tick).toFixed(1) + '" y2="' + y(tick).toFixed(1) + '" stroke="var(--line-2)" stroke-width="1" vector-effect="non-scaling-stroke"/>';
      svg += '<text x="' + (m.l - 8) + '" y="' + (y(tick) + 3).toFixed(1) + '" text-anchor="end" font-size="9.5" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">' + fnum(tick, tick === 1 ? 2 : 1) + '</text>';
    });
    svg += '<line x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y(1).toFixed(1) + '" y2="' + y(1).toFixed(1) + '" stroke="var(--faint)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" opacity=".85"/>';
    svg += '<text x="' + (m.l + 4) + '" y="' + (y(1) - 5).toFixed(1) + '" font-size="9.5" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">PF 1.00</text>';
    svg += '<text x="' + (W / 2) + '" y="' + (H - 1) + '" text-anchor="middle" font-size="9" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">max drawdown</text>';
    svg += '<text transform="translate(11 ' + (H / 2) + ') rotate(-90)" text-anchor="middle" font-size="9" fill="var(--faint)" font-family="Cascadia Mono, Consolas, monospace">net PF</text>';
    list.forEach(function (row) {
      var title = esc(row.label) + ' · PF ' + fnum(row.pf, 3) + ' · MDD ' + fnum(row.mdd, 1) + '%' + (row.trades == null ? '' : ' · ' + row.trades + ' trades');
      svg += '<circle class="risk-dot" data-risk-run="' + esc(row.id) + '" tabindex="0" aria-label="' + title + '" cx="' + x(row.mdd).toFixed(1) + '" cy="' + y(row.pf).toFixed(1) + '" r="4.5" fill="' + color(row.verdict) + '" opacity=".82"><title>' + title + '</title></circle>';
    });
    svg += '</svg>';

    var table = '<details class="fold chart-data"><summary>All risk points, in text</summary>' +
      '<div class="table-wrap"><table class="table"><caption>Net profit factor and max drawdown for each saved run.</caption>' +
      '<thead><tr><th>Run</th><th class="num">Net PF</th><th class="num">MDD</th><th>Verdict</th></tr></thead><tbody>' +
      list.map(function (row) {
        return '<tr><td>' + esc(row.label) + '</td><td class="num">' + fnum(row.pf, 3) + '</td><td class="num">' + fnum(row.mdd, 1) + '%</td><td>' + esc(row.verdict) + '</td></tr>';
      }).join('') + '</tbody></table></div></details>';

    return '<div class="risk-summary">' +
      '<div><span>Runs mapped</span><b>' + s.count + '</b></div>' +
      '<div><span>Above PF 1.00</span><b>' + s.above + '/' + s.count + '</b></div>' +
      '<div><span>Worst drawdown</span><b>' + fnum(s.worst, 1) + '%</b></div>' +
      '<div><span>Median PF</span><b>' + fnum(s.median, 3) + '</b></div>' +
      '</div><div class="chart">' + svg + '</div>' +
      '<div class="chart-legend"><span><i style="background:var(--ok)"></i>Approved</span><span><i style="background:var(--mid)"></i>Inconclusive</span><span><i style="background:var(--bad)"></i>Rejected</span></div>' + table;
  }

  return { points: points, summary: summary, chart: chart };
}));
