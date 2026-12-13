/* Equity sparkline for the Runs table.
 *
 * Each line is the change from the first saved equity point, in percent.
 * Every line in one table shares the same y domain, so the shapes compare.
 * A run with fewer than two finite points has no line and shows a dash.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Sparkline = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var W = 76;
  var H = 20;
  var PAD = 2;

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function signed(value) {
    var n = Number(value);
    if (!isFinite(n)) return "—";
    var text = Math.abs(n).toFixed(1);
    if (Math.abs(n) < 0.05) return "0.0";
    return (n > 0 ? "+" : "−") + text;
  }

  /* Percent change from the first finite point. Null when there is no curve. */
  function series(equity) {
    var values = (Array.isArray(equity) ? equity : []).filter(function (v) {
      return v !== null && v !== "" && typeof v !== "boolean";
    }).map(Number).filter(function (v) {
      return isFinite(v);
    });
    if (values.length < 2 || !(values[0] > 0)) return null;
    var base = values[0];
    return values.map(function (v) {
      return (v / base - 1) * 100;
    });
  }

  /* One y domain for every line in a table. It always includes zero. */
  function domain(runs) {
    var low = 0;
    var high = 0;
    var seen = false;
    (Array.isArray(runs) ? runs : []).forEach(function (run) {
      var values = series(run && run.equity);
      if (!values) return;
      seen = true;
      values.forEach(function (value) {
        if (value < low) low = value;
        if (value > high) high = value;
      });
    });
    if (!seen) return { min: -1, max: 1 };
    if (high - low < 1e-9) return { min: -1, max: 1 };
    var pad = (high - low) * 0.08;
    return { min: low - pad, max: high + pad };
  }

  function geometry(equity, yDomain, width, height) {
    var values = series(equity);
    if (!values) return null;
    var w = width || W;
    var h = height || H;
    var d = yDomain || domain([{ equity: equity }]);
    var low = Number(d.min);
    var high = Number(d.max);
    if (!isFinite(low) || !isFinite(high) || high <= low) {
      low = -1;
      high = 1;
    }
    var plotW = w - PAD * 2;
    var plotH = h - PAD * 2;
    var points = values.map(function (value, index) {
      var x = PAD + (index / (values.length - 1)) * plotW;
      var y = PAD + (1 - (value - low) / (high - low)) * plotH;
      return [x, y];
    });
    var path = points.map(function (point, index) {
      return (index ? "L" : "M") + point[0].toFixed(1) + " " + point[1].toFixed(1);
    }).join(" ");
    return {
      series: values,
      points: points,
      path: path,
      first: values[0],
      last: values[values.length - 1],
      low: Math.min.apply(null, values),
      high: Math.max.apply(null, values),
      zero: low < 0 && high > 0 ? PAD + (1 - (0 - low) / (high - low)) * plotH : null,
      width: w,
      height: h
    };
  }

  function direction(value) {
    if (value > 0.05) return "up";
    if (value < -0.05) return "down";
    return "flat";
  }

  function title(geo) {
    return "Equity change " + signed(geo.last) + "%, low " + signed(geo.low)
      + "%, high " + signed(geo.high) + "%";
  }

  function cell(run, yDomain) {
    var geo = geometry(run && run.equity, yDomain);
    if (!geo) {
      return '<span class="spark none" title="No saved equity curve">—</span>';
    }
    var label = title(geo);
    var cls = direction(geo.last);
    var zero = geo.zero == null ? "" :
      '<line class="spark-zero" x1="' + PAD + '" x2="' + (geo.width - PAD) + '" y1="'
      + geo.zero.toFixed(1) + '" y2="' + geo.zero.toFixed(1) + '"/>';
    return '<span class="spark" data-spark="' + esc(run && run.id) + '">'
      + '<svg viewBox="0 0 ' + geo.width + ' ' + geo.height + '" width="' + geo.width
      + '" height="' + geo.height + '" role="img" aria-label="' + esc(label) + '" focusable="false">'
      + '<title>' + esc(label) + '</title>' + zero
      + '<path class="spark-line ' + cls + '" d="' + geo.path + '" fill="none"/>'
      + '</svg><em class="spark-pct ' + cls + '">' + signed(geo.last) + '%</em></span>';
  }

  return {
    series: series,
    domain: domain,
    geometry: geometry,
    cell: cell
  };
}));
