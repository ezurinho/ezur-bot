/* Flat walk-forward chart: in-sample and out-of-sample profit factor per fold. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.walkforwardChart = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v, d = 2) => (v == null || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(d));

  function foldRows(folds, keep) {
    return (Array.isArray(folds) ? folds : [])
      .filter((f) => f && f.fold != null && (typeof keep !== "function" || keep(f)))
      .sort((a, b) => Number(a.fold) - Number(b.fold));
  }

  function csvCell(value) {
    const text = value === null || value === undefined ? "" : String(value);
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  }

  function walkforwardCsv(folds) {
    const rows = Array.isArray(folds) ? folds.filter((f) => f && f.fold != null) : [];
    const lines = rows.map((f) => {
      const is = f.is_end ? `end ${f.is_end}` : "";
      const oos = Array.isArray(f.oos) ? f.oos.join(" -> ") : "";
      const net = f.oos_net_r == null ? "" : Number(f.oos_net_r).toFixed(3);
      const pf = f.oos_pf == null ? "" : Number(f.oos_pf).toFixed(3);
      const trades = f.oos_trades == null ? "" : f.oos_trades;
      return [f.fold, is, oos, net, pf, trades].map(csvCell).join(",");
    });
    return ["window,IS,OOS,net,PF,trades", ...lines].join("\r\n") + "\r\n";
  }

  function walkforwardChart(folds) {
    const rows = Array.isArray(folds) ? folds.filter((f) => f && Number.isFinite(Number(f.is_pf)) && Number.isFinite(Number(f.oos_pf))) : [];
    if (!rows.length) return '<p class="wf-empty">No fold has both in-sample and out-of-sample profit factor.</p>';
    const top = Math.max(2, ...rows.map((f) => Math.max(Number(f.is_pf), Number(f.oos_pf))));
    const W = 660, H = 190, pad = 34, gap = 12;
    const slot = (W - pad * 2) / rows.length;
    const bar = Math.max(8, Math.min(22, slot / 3));
    const y = (v) => H - 26 - (Math.max(0, Math.min(top, Number(v))) / top) * (H - 54);
    const parts = [];
    parts.push(`<rect x="${pad}" y="${y(1)}" width="${W - pad * 2}" height="1" class="wf-one" />`);
    parts.push(`<text x="4" y="${y(1) + 3}" class="wf-axis">1</text>`);
    parts.push(`<text x="4" y="${y(top) + 3}" class="wf-axis">${esc(num(top, 1))}</text>`);
    rows.forEach((f, i) => {
      const x = pad + i * slot + slot / 2;
      const is = Number(f.is_pf), oos = Number(f.oos_pf);
      parts.push(`<rect data-fold="${esc(f.fold)}" class="wf-is" x="${x - bar - 2}" y="${y(is)}" width="${bar}" height="${H - 26 - y(is)}"><title>Fold ${esc(f.fold)} in sample PF ${esc(num(is))}</title></rect>`);
      parts.push(`<rect data-fold="${esc(f.fold)}" class="wf-oos ${oos < 1 ? "wf-lose" : ""}" x="${x + 2}" y="${y(oos)}" width="${bar}" height="${H - 26 - y(oos)}"><title>Fold ${esc(f.fold)} out of sample PF ${esc(num(oos))}</title></rect>`);
      parts.push(`<text x="${x}" y="${H - 8}" class="wf-axis" text-anchor="middle">${esc(f.fold)}</text>`);
    });
    return `<div class="wf-chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Walk-forward profit factor by fold">${parts.join("")}</svg><div class="wf-legend"><span><i class="wf-is"></i>in sample</span><span><i class="wf-oos"></i>out of sample</span><span>fold</span></div></div>`;
  }

  function foldStrip(folds) {
    const rows = (Array.isArray(folds) ? folds : [])
      .filter((f) => f && f.fold != null && Number.isFinite(Number(f.oos_pf)))
      .sort((a, b) => Number(a.fold) - Number(b.fold));
    if (!rows.length) return '<p class="wf-empty">No fold has an out-of-sample R result or profit factor.</p>';
    const wins = rows.filter((f) => Number(f.oos_pf) >= 1).length;
    const cells = rows.map((f) => {
      const ok = Number(f.oos_pf) >= 1;
      return `<span class="wf-cell ${ok ? "ok" : "bad"}" data-fold-pf="${esc(f.fold)}"><b>${esc(f.fold)}</b><em>PF ${esc(num(f.oos_pf, 2))}</em><small>${esc(f.oos_trades ?? "—")} trades</small></span>`;
    }).join("");
    return `<div class="wf-chart wf-fold-strip" role="group" aria-label="Walk-forward out-of-sample fold profit factor"><div class="wf-eq-head"><span>Out-of-sample folds</span><b>${wins}/${rows.length} above 1.00</b></div><div class="wf-cells">${cells}</div><p class="wf-note">This artifact has no out-of-sample R by fold. It shows the fold profit factor instead.</p></div>`;
  }

  function walkforwardEquity(folds) {
    const all = (Array.isArray(folds) ? folds : [])
      .filter((f) => f && f.fold != null)
      .sort((a, b) => Number(a.fold) - Number(b.fold));
    const rows = all.filter((f) => Number.isFinite(Number(f.oos_net_r)));
    if (!rows.length) return foldStrip(all);
    let running = 0;
    const points = rows.map((f) => {
      running += Number(f.oos_net_r);
      return { fold: f.fold, value: running };
    });
    const W = 660, H = 150, pad = 34;
    const values = [0, ...points.map((p) => p.value)];
    const low = Math.min(...values), high = Math.max(...values);
    const span = Math.max(1, high - low);
    const x = (i) => pad + (i * (W - pad * 2)) / Math.max(1, points.length - 1);
    const y = (v) => H - 24 - ((v - low) / span) * (H - 44);
    const line = points.map((p, i) => `${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
    const dots = points.map((p, i) =>
      `<circle data-equity-fold="${esc(p.fold)}" class="wf-eq-dot" cx="${x(i).toFixed(1)}" cy="${y(p.value).toFixed(1)}" r="3"><title>Fold ${esc(p.fold)} equity ${esc(num(p.value, 2))} R</title></circle>`).join("");
    const last = points[points.length - 1];
    return `<div class="wf-chart wf-eq-chart"><div class="wf-eq-head"><span>Out-of-sample equity by fold</span><b>${esc(num(last.value, 2))} R</b></div><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Walk-forward out-of-sample equity by fold"><line class="wf-eq-zero" x1="${pad}" y1="${y(0).toFixed(1)}" x2="${W - pad}" y2="${y(0).toFixed(1)}"></line><polyline class="wf-eq-line" points="${line}"></polyline>${dots}<text x="4" y="${y(high).toFixed(1)}" class="wf-axis">${esc(num(high, 1))}</text><text x="4" y="${y(low).toFixed(1)}" class="wf-axis">${esc(num(low, 1))}</text></svg><div class="wf-legend"><span><i class="wf-eq-key"></i>cumulative OOS R</span><span>fold</span></div></div>`;
  }

  function walkforwardRanking(folds) {
    const rows = (Array.isArray(folds) ? folds : [])
      .filter((f) => f && f.fold != null && Number.isFinite(Number(f.oos_net_r)))
      .sort((a, b) => Number(b.oos_net_r) - Number(a.oos_net_r) || Number(a.fold) - Number(b.fold));
    if (!rows.length) return '<p class="wf-empty">No fold has an out-of-sample R result to rank.</p>';
    const peak = Math.max(...rows.map((f) => Math.abs(Number(f.oos_net_r))), 0.0001);
    const cells = rows.map((f, index) => {
      const net = Number(f.oos_net_r);
      const width = (Math.abs(net) / peak) * 100;
      const tone = net < 0 ? "neg" : "pos";
      return `<div class="wf-rank-row" data-rank-fold="${esc(f.fold)}"><span class="wf-rank-n">${index + 1}</span><span class="wf-rank-f">Fold ${esc(f.fold)}</span><span class="wf-rank-track"><i class="${tone}" style="width:${width.toFixed(1)}%"></i></span><b class="${tone}">${net >= 0 ? "+" : ""}${esc(num(net, 2))} R</b><em>PF ${esc(num(f.oos_pf, 2))} · ${esc(f.oos_trades ?? "—")} trades</em></div>`;
    }).join("");
    return `<div class="wf-chart wf-rank-chart"><div class="wf-eq-head"><span>Fold ranking by out-of-sample R</span><b>best ${esc(rows[0].fold)} · worst ${esc(rows[rows.length - 1].fold)}</b></div><div class="wf-rank">${cells}</div><p class="wf-note">Best fold first. The bar is the absolute result against the largest fold; red folds lost money.</p></div>`;
  }

  function walkforwardSummary(folds) {
    const rows = foldRows(folds, (f) => f.oos_pf !== null && f.oos_pf !== undefined
      && f.oos_pf !== "" && Number.isFinite(Number(f.oos_pf)));
    if (!rows.length) return '<p class="wf-empty">No fold has an out-of-sample profit factor.</p>';
    const above = rows.filter((f) => Number(f.oos_pf) >= 1).length;
    const trades = rows.reduce((sum, f) => sum + (Number(f.oos_trades) || 0), 0);
    const worst = rows.reduce((left, right) => (Number(right.oos_pf) < Number(left.oos_pf) ? right : left));
    const best = rows.reduce((left, right) => (Number(right.oos_pf) > Number(left.oos_pf) ? right : left));
    const failed = rows.length - above;
    const span = (fold) => Array.isArray(fold.oos) && fold.oos.length ? fold.oos.join(" → ") : "no window";
    const verdict = failed
      ? `${failed} of ${rows.length} folds fell below 1.00. Worst F${esc(worst.fold)} · ${esc(num(worst.oos_pf, 2))} · ${esc(span(worst))}.`
      : `All ${rows.length} folds kept a profit factor of 1.00 or more.`;
    const cells = [
      ["Folds above 1.00", `${above}/${rows.length}`],
      ["Out-of-sample trades", String(trades)],
      ["Worst fold", `F${worst.fold} · ${num(worst.oos_pf, 2)}`],
      ["Best fold", `F${best.fold} · ${num(best.oos_pf, 2)}`],
    ].map(([label, value]) => `<div class="wf-sum-cell"><span>${esc(label)}</span><b>${esc(value)}</b></div>`).join("");
    return `<div class="wf-chart wf-sum-chart"><div class="wf-eq-head"><span>Out-of-sample consistency</span><b>${rows.length} folds</b></div><div class="wf-sum">${cells}</div><p class="wf-verdict ${failed ? "bad" : "ok"}" data-wf-verdict>${verdict}</p><p class="wf-note">Every number comes from the fold profit factor and its trade count. A fold below 1.00 lost money.</p></div>`;
  }

  function walkforwardSymbolTotals(folds) {
    const rows = foldRows(folds, (f) => f.by_symbol && typeof f.by_symbol === "object");
    const totals = new Map();
    for (const fold of rows) {
      for (const [symbol, cell] of Object.entries(fold.by_symbol)) {
        const raw = cell && cell.net_r;
        if (raw === null || raw === undefined) continue;
        const net = Number(raw);
        if (!Number.isFinite(net)) continue;
        const row = totals.get(symbol) || { symbol, folds: 0, positive: 0, trades: 0, net: 0, worst: null };
        row.folds += 1;
        if (net > 0) row.positive += 1;
        row.trades += Number(cell.trades) || 0;
        row.net += net;
        if (!row.worst || net < row.worst.net) row.worst = { fold: fold.fold, net };
        totals.set(symbol, row);
      }
    }
    const list = [...totals.values()].sort((a, b) => b.net - a.net || a.symbol.localeCompare(b.symbol));
    if (!list.length) return '<p class="wf-empty">No fold has an out-of-sample R result by symbol.</p>';
    const body = list.map((row, index) => {
      const perTrade = row.trades > 0 ? row.net / row.trades : null;
      const positivePct = row.folds > 0 ? Math.round((row.positive / row.folds) * 100) : null;
      return `<tr data-symbol-total="${esc(row.symbol)}" data-symbol-positive="${positivePct === null ? "" : positivePct}"><td>${index + 1}</td><td>${esc(row.symbol)}</td><td>${row.folds}</td><td>${row.positive}/${row.folds} · ${positivePct === null ? "—" : positivePct + "%"}</td><td>${row.trades}</td><td class="${row.net < 0 ? "neg" : "pos"}">${row.net >= 0 ? "+" : ""}${num(row.net, 2)}</td><td class="${perTrade !== null && perTrade < 0 ? "neg" : perTrade !== null ? "pos" : ""}">${perTrade === null ? "—" : `${perTrade >= 0 ? "+" : ""}${num(perTrade, 2)}`}</td><td>F${esc(row.worst.fold)} · ${num(row.worst.net, 2)}</td></tr>`;
    }).join("");
    return `<div class="wf-chart wf-total-chart"><div class="wf-eq-head"><span>Out-of-sample result by symbol</span><b>${list.length} symbols</b></div><table class="wf-total-table"><thead><tr><th>#</th><th>symbol</th><th>folds</th><th>positive</th><th>trades</th><th>net R</th><th>R/trade</th><th>worst fold</th></tr></thead><tbody>${body}</tbody></table><p class="wf-note">Each total adds the real out-of-sample net R of the same symbol across folds. Positive folds share counts folds with net R above zero. R/trade divides that total by its trades. A symbol with no close is absent, not zero.</p></div>`;
  }

  function walkforwardSymbols(folds) {
    const rows = foldRows(folds, (f) => f.by_symbol && typeof f.by_symbol === "object");
    const symbols = [...new Set(rows.flatMap((f) => Object.keys(f.by_symbol)))].sort();
    if (!rows.length || !symbols.length) {
      return '<p class="wf-empty">No fold has an out-of-sample R result by symbol.</p>';
    }
    const head = ['<span class="wf-heat-head wf-heat-sym">symbol</span>']
      .concat(rows.map((f) => `<span class="wf-heat-head">F${esc(f.fold)}</span>`)).join("");
    const body = symbols.map((symbol) => {
      const cells = rows.map((f) => {
        const cell = f.by_symbol[symbol] || {};
        const raw = cell.net_r;
        const known = raw !== null && raw !== undefined && Number.isFinite(Number(raw));
        const net = known ? Number(raw) : 0;
        const tone = !known ? "empty" : net > 0 ? "pos" : net < 0 ? "neg" : "zero";
        const value = known ? `${net >= 0 ? "+" : ""}${num(net, 2)}` : "—";
        const trades = cell.trades == null ? "—" : esc(cell.trades);
        const title = `Fold ${f.fold} · ${symbol} · ${known ? `${value} R` : "no close"} · ${trades} trades`;
        return `<span class="wf-heat-cell ${tone}" role="cell" data-heat-fold="${esc(f.fold)}" data-heat-symbol="${esc(symbol)}" title="${esc(title)}">${esc(value)}<small>${trades}</small></span>`;
      }).join("");
      return `<div class="wf-heat-row" role="row"><span class="wf-heat-sym" role="rowheader">${esc(symbol)}</span>${cells}</div>`;
    }).join("");
    const cols = `72px repeat(${rows.length}, minmax(48px, 1fr))`;
    return `<div class="wf-chart wf-heat-chart"><div class="wf-eq-head"><span>Out-of-sample R by fold and symbol</span><b>${rows.length} folds · ${symbols.length} symbols</b></div><div class="wf-heat-scroll"><div class="wf-heat" role="table" aria-label="Walk-forward out-of-sample R by fold and symbol" style="grid-template-columns:${cols}"><div class="wf-heat-row" role="row">${head}</div>${body}</div></div><p class="wf-note">Every cell is the OOS net R of that symbol in the fold window, not only the chosen config. A dash means no close.</p></div>`;
  }

  walkforwardChart.csv = walkforwardCsv;
  walkforwardChart.equity = walkforwardEquity;
  walkforwardChart.ranking = walkforwardRanking;
  walkforwardChart.summary = walkforwardSummary;
  walkforwardChart.symbolTotals = walkforwardSymbolTotals;
  walkforwardChart.symbols = walkforwardSymbols;
  return walkforwardChart;
}));
