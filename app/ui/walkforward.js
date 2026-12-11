/* Flat walk-forward chart: in-sample and out-of-sample profit factor per fold. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.walkforwardChart = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const esc = (v) => String(v ?? "").replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v, d = 2) => (v == null || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(d));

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

  return walkforwardChart;
}));
