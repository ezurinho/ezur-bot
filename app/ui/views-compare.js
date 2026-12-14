/* Compare view: one version per strategy against BTC buy and hold. */

function viewComparar() {
  const choices = [...new Set(S.data.strategies.map((s) => s.id))]
    .filter((id) => runsOf(id).length >= 2);
  if (!choices.length) {
    return `<div class="card empty-card"><p class="k">No variants to compare</p>
      <p class="muted">At least one strategy with two registered versions is required.</p>
      <p><a class="btn small" href="#/runs">See all runs</a></p></div>`;
  }
  const current = choices.includes(S.compare.strategy) ? S.compare.strategy : choices[0];
  const runs = runsOf(current).slice().sort((a, b) =>
    String(a.version || "").localeCompare(String(b.version || ""), undefined, { numeric: true }));
  if (S.compare.for !== current) {
    S.compare.for = current;
    S.compare.strategy = current;
    // One run per version: nine grid variants of v1.0.0 on one axis is noise.
    // When the runner has a canonical spec for a version, use its label (the
    // registry adds a grid prefix such as 1d_donchian_40); never default to an
    // arbitrary grid point like 1d_donchian_10.
    const specs = S.results?.specs || [];
    const canonicalFor = (version) => {
      const spec = specs.find((s) => s.id === current && s.version === version);
      if (!spec || !spec.label) return null;
      const tail = String(spec.label).split("_").pop();
      return runs.find((r) => r.version === version
        && (r.label === spec.label || (tail && String(r.label).endsWith(`_${tail}`)))) || null;
    };
    const byVersion = new Map();
    for (const r of runs) {
      const canonical = canonicalFor(r.version);
      if (canonical) { byVersion.set(r.version, canonical); continue; }
      const previous = byVersion.get(r.version);
      if (!previous || String(r.created_at || "") > String(previous.created_at || "")) {
        byVersion.set(r.version, r);
      }
    }
    S.compare.picked = new Set([...byVersion.values()].map((r) => r.id));
  }
  const picked = runs.filter((r) => S.compare.picked.has(r.id));
  const colors = ["var(--c1)", "var(--c1-2)", "var(--ok)", "var(--mid)", "var(--bad)", "var(--mut)"];
  const series = picked.map((r, i) => ({
    label: `v${r.version} · ${r.label}`, vals: r.equity, color: colors[i % colors.length],
  }));
  const bh = S.results?.benchmark;
  if (bh && Array.isArray(bh.equity) && bh.equity.length >= 2) {
    series.push({ label: "BTC buy & hold", vals: bh.equity, color: "var(--faint)", dashed: true });
  }
  const opts = choices.map((id) => `<option value="${esc(id)}" ${id === current ? "selected" : ""}>${esc(id)}</option>`).join("");
  const rows = runs.map((r) => {
    const m = r.metrics || {};
    const on = S.compare.picked.has(r.id);
    return `<tr class="${on ? "" : "faint"}">
      <td><label class="cmp-pick"><input type="checkbox" data-cmp-run="${esc(r.id)}" ${on ? "checked" : ""}> <span class="mono">v${esc(r.version)}</span> ${esc(r.label)}</label></td>
      <td class="num">${fint(m.n)}</td>
      <td class="num">${fnum(m.pf_net, 3)}</td>
      <td class="num">${fsigned(m.t_stat, 2)}</td>
      <td class="num">${fpct(m.mdd)}</td>
      <td class="num">${fnum(m.sharpe, 2)}</td>
      <td>${vtag(r.verdict)}</td>
    </tr>`;
  }).join("");
  const bhCard = bh && !bh.error
    ? `<section class="card">
        <header><h3>BTC buy & hold</h3><span class="meta">benchmark · ${esc(bh._file || "study_results.json")}</span></header>
        <div class="extras">
          <span><b>CAGR</b> ${fpct(bh.cagr)}</span>
          <span><b>Sharpe</b> ${fnum(bh.sharpe, 2)}</span>
          <span><b>MDD</b> ${fpct(bh.mdd)}</span>
          <span><b>Price</b> ${fnum(bh.first, 2)} → ${fnum(bh.last, 2)} USD</span>
        </div>
        <p class="foot-note">Buy and hold, with no costs or funding. It is a reference, not an approved strategy.</p>
      </section>`
    : `<section class="card"><header><h3>BTC buy & hold</h3></header><p class="foot-note">No benchmark in cache: regenerate <b class="mono">research/study_costs.py</b>.</p></section>`;
  return `
  <div class="toolbar">
    <select id="cmp-strategy" aria-label="Strategy to compare">${opts}</select>
    <span class="count">${picked.length} of ${runs.length} variants</span>
  </div>
  <div class="card">
    <header><h3>Normalized capital</h3><span class="meta">first point = 1</span></header>
    ${multiChart(series, `${current} comparison`)}
    <p class="foot-note">Each variant is normalised in its first month. The dashed line is BTC buy & hold; it pays no costs.</p>
  </div>
  <div class="section"><h2>Variant metrics</h2><span class="meta">${runs.length} versions</span></div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Variant</th><th class="num">Trades</th><th class="num">Net PF</th><th class="num">t-stat</th><th class="num">MDD</th><th class="num">Sharpe</th><th>Verdict</th></tr></thead>
    <tbody>${rows}</tbody>
  </table></div>
  <div class="section"><h2>Benchmark</h2></div>
  ${bhCard}`;
}


