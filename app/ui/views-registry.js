/* Registry views: strategy list, strategy detail, run list and run detail. */

function viewEstrategias() {
  const rows = S.data.strategies.map((s) => {
    const rs = runsOf(s.id);
    const b = bestRun(s.id);
    return `<tr class="click" data-strategy="${esc(s.id)}" role="link" tabindex="0" aria-label="Open strategy ${esc(s.name)}">
      <td><span class="row-link strong">${esc(s.name)}</span><div class="sub">${esc(s.id)} · ${rs.length} runs</div></td>
      <td><span class="chip">${esc(s.family)}</span> <span class="chip strong">${esc(s.timeframe)}</span></td>
      <td class="num">${fnum(b?.metrics.pf_net, 3)}</td>
      <td>${vtag(verdictOfStrategy(s.id))}</td>
    </tr>`;
  }).join("");
  return `<div class="card table-wrap"><table class="table">
    <thead><tr><th>Strategy</th><th>Class</th><th class="num">Best PF</th><th>Verdict</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

function viewEstrategia(id) {
  const s = strategyOf(id);
  if (!s) return `<div class="empty">Unregistered strategy</div>`;
  const rs = runsOf(id);
  const sparkDomain = Sparkline.domain(rs);
  return `
  <div class="detail-head">
    <div><h2>${esc(s.name)}</h2><div class="meta">${esc(s.id)} · created ${esc((s.created_at || "").slice(0, 10))}</div></div>
    <div>${pill(verdictOfStrategy(id))}</div>
  </div>
  <div class="duo even" style="margin-top:16px">
    <section class="card prose">
      <div class="k">Economic hypothesis</div><p>${esc(s.hypothesis)}</p>
      <div class="k">Rules</div><p>${esc(s.rules)}</p>
    </section>
    <section class="card prose">
      <div class="k">Residual risks</div><p>${esc(s.risks)}</p>
      <div class="k">Registered versions</div><p class="muted">${esc(verdictSummary(rs))}</p>
    </section>
  </div>
  <div class="section"><h2>Runs for this strategy</h2><span class="meta">${rs.length}</span></div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Run</th><th class="spark-col">Shape</th><th class="tf">TF</th><th class="num">Trades</th><th class="num">Net PF · 95% CI</th><th class="num tstat">t-stat</th><th>Verdict</th></tr></thead>
    <tbody>${rs.map((r) => `<tr class="click" data-run="${esc(r.id)}" role="link" tabindex="0" aria-label="Open run ${esc(r.label)}">
      <td class="id"><span class="row-link">${esc(r.label)}</span><div class="sub">v${esc(r.version)}</div></td><td class="spark-col">${Sparkline.cell(r, sparkDomain)}</td><td class="mono faint tf">${esc(r.params?.bar ?? "—")}</td>
      <td class="num">${fint(r.metrics.n)}</td>
      <td class="num">${fnum(r.metrics.pf_net, 3)}<div class="sub">${ciText(r.metrics.pf_ci95)}</div></td>
      <td class="num tstat">${fsigned(r.metrics.t_stat, 2)}</td><td>${vtag(r.verdict)}</td></tr>`).join("")}</tbody>
  </table></div>`;
}

// The three sortable columns and the metric each one reads. A run without the
// metric sinks to the bottom; it never counts as a zero.
const RUN_SORT = { pf: "pf_net", t: "t_stat", mdd: "mdd" };

function runSortValue(run, key) {
  const v = (run.metrics || {})[RUN_SORT[key]];
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function visibleRuns() {
  const f = S.filters;
  let rs = S.data.runs.slice();
  if (f.corridor) rs = rs.filter((r) => r.strategy_id === f.corridor);
  if (f.verdict) rs = rs.filter((r) => r.verdict === f.verdict);
  if (f.q) {
    const q = f.q.toLowerCase();
    rs = rs.filter((r) => `${r.id} ${r.label} ${r.strategy_id}`.toLowerCase().includes(q));
  }
  if (RUN_SORT[f.sort]) {
    const dir = f.dir === 1 ? 1 : -1;
    rs.sort((a, b) => {
      const va = runSortValue(a, f.sort);
      const vb = runSortValue(b, f.sort);
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      return (va - vb) * dir;
    });
  }
  return rs;
}

function runsSummary(rs) {
  const approved = rs.filter((r) => r.verdict === "APPROVED").length;
  const pfs = rs
    .map((r) => r.metrics?.pf_net)
    .filter((v) => typeof v === "number" && Number.isFinite(v))
    .sort((a, b) => a - b);
  const parts = [`${rs.length} run${rs.length === 1 ? "" : "s"}`, `${approved} approved`];
  if (pfs.length) {
    const mid = pfs.length % 2
      ? pfs[(pfs.length - 1) / 2]
      : (pfs[pfs.length / 2 - 1] + pfs[pfs.length / 2]) / 2;
    parts.push(`best pf ${fnum(pfs[pfs.length - 1], 2)}`, `median pf ${fnum(mid, 2)}`);
  }
  return parts.join(" · ");
}

function csvText(value) {
  const text = value == null ? "" : String(value);
  // A spreadsheet reads a leading =, +, - or @ as a formula. Quote the cell
  // and prefix the apostrophe, the same guard the server export uses.
  const guarded = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
  return /[",\r\n]/.test(guarded) ? `"${guarded.replace(/"/g, '""')}"` : guarded;
}

function exportVisibleRuns() {
  const head = ["id", "strategy_id", "label", "version", "created_at", "verdict"];
  const lines = [head.join(",")].concat(
    visibleRuns().map((r) => head.map((key) => csvText(r[key])).join(",")),
  );
  const blob = new Blob([lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "motor-runs.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Revoking in the same tick can cancel the download the click just started.
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function viewCorridas() {
  const f = S.filters;
  const rs = visibleRuns();
  const opts = S.data.strategies.map((s) => `<option value="${esc(s.id)}" ${f.corridor === s.id ? "selected" : ""}>${esc(s.id)}</option>`).join("");
  const sparkDomain = Sparkline.domain(rs);
  // A header that sorts: first click best value first, second click flips,
  // third click returns the registry order.
  const sortTh = (key, label) => {
    const on = f.sort === key;
    const dir = on ? (f.dir === 1 ? "ascending" : "descending") : "none";
    const arrow = on ? (f.dir === 1 ? "\u2191" : "\u2193") : "";
    return `<th class="num" aria-sort="${dir}"><button class="th-sort" type="button" data-sort="${key}" title="Sort runs by ${esc(label)}">${esc(label)}<span class="sort-arrow" aria-hidden="true">${arrow}</span></button></th>`;
  };
  const rows = rs.map((r) => {
    const m = r.metrics;
    return `<tr class="click" data-run="${esc(r.id)}" role="link" tabindex="0" aria-label="Open run ${esc(r.label)}">
      <td class="id"><span class="row-link">${esc(r.label)}</span><div class="sub">${esc(r.strategy_id)} · ${esc(r.params?.bar ?? "—")} · N=${esc(r.params?.N ?? r.params?.fast ?? r.params?.range_bars ?? "—")}</div>${corruptNote(r)}</td>
      <td class="spark-col">${Sparkline.cell(r, sparkDomain)}</td>
      <td class="num">${fnum(m.pf_net, 3)}<div class="sub">${m.pf_ci95?.[0] == null ? "—" : `${fnum(m.pf_ci95[0], 2)} – ${fnum(m.pf_ci95[1], 2)}`}</div></td>
      <td class="num">${fsigned(m.t_stat, 2)}</td>
      <td class="num">${fpct(m.mdd)}</td>
      <td>${vtag(r.verdict)}</td>
    </tr>`;
  }).join("");
  return `
  <div class="toolbar">
    <select id="f-strategy" aria-label="Strategy"><option value="">All strategies</option>${opts}</select>
    <select id="f-verdict" aria-label="Verdict">
      <option value="">All verdicts</option>
      ${["APPROVED", "INCONCLUSIVE", "REJECTED"].map((v) => `<option value="${v}" ${f.verdict === v ? "selected" : ""}>${VERDICT_TAG[v]}</option>`).join("")}
    </select>
    <input type="text" id="f-q" placeholder="Search" value="${esc(f.q)}" aria-label="Search">
    <span class="count" id="run-summary">${runsSummary(rs)}</span>
    <button class="btn small ghost" id="f-export" type="button">Export CSV</button>
  </div>
  <div class="card table-wrap"><table class="table">
    <thead><tr><th>Run</th><th class="spark-col">Shape</th>${sortTh("pf", "Net PF · 95% CI")}${sortTh("t", "t-stat")}${sortTh("mdd", "MDD")}<th>Verdict</th></tr></thead>
    <tbody>${rows || `<tr><td colspan="6" class="empty">No runs with that filter</td></tr>`}</tbody>
  </table></div>`;
}


function viewCorrida(id) {
  const r = S.data.runs.find((x) => x.id === id);
  if (!r) return `<div class="card empty-card">
    <p class="k">Run not recorded</p>
    <p class="muted">No run exists with id <b class="mono">${esc(id)}</b> in this registry.</p>
    <p><a class="btn small" href="#/runs">See all runs</a></p>
  </div>`;
  const s = strategyOf(r.strategy_id);
  const cyc = cycleOf(r.cycle_id);
  // The registry row is the source of truth; the runner artefact fills in metrics
  // the row does not carry (time_in_market arrived after the row was written).
  const art = (S.results?.results || []).find(
    (a) => a.spec_id === r.strategy_id && a.version === r.version);
  const m = { ...(art?.metrics?.all || {}), ...r.metrics };
  const extras = [
    ["Sharpe", fnum(m.sharpe, 2)],
    ["Win rate", fpct(m.win)],
    ["Years", fnum(m.years, 2)],
    // Exposure: What fraction of the time the book was inside. A high PF with
    // 5% exposure leaves the capital idle, and without this data it is not seen.
    ["Time in market", m.time_in_market == null ? "—" : fpct(m.time_in_market)],
    ["Trades per year", fnum(m.trades_per_year, 1)],
    ["R per year", `${fsigned(m.r_per_year, 2)} R`],
    ["Median stop", fpct(m.stop_frac_median, 2)],
    ["Expectancy", `${fsigned(m.exp_net_r, 3)} R`],
    ["With 2× cost", `${fsigned(m.exp_stress_r, 3)} R`],
  ].filter(([, v]) => v != null && v !== "—" && !/NaN|undefined/.test(v));
  return `
  <div class="detail-head">
    <div><h2>${esc(r.label)}</h2><div class="meta">${esc(r.id)} · v${esc(r.version)} · ${esc((r.created_at || "").replace("T", " ").replace("Z", " UTC"))}</div></div>
    <div>${pill(r.verdict)}</div>
  </div>
  <div class="detail-tools">
    <a class="btn small ghost" href="#/strategies/${esc(r.strategy_id)}">← ${esc(s?.name || r.strategy_id)}</a>
    <a class="btn small ghost" href="#/runs">All runs</a>
    <button class="btn small ghost" id="copy-run" type="button" data-copy-run="${esc(r.id)}">copy summary</button>
    <span class="spacer"></span>
    <span class="chip">${esc(r.params?.bar ?? "—")}</span>
    <span class="chip">${esc(s?.family || "")}</span>
  </div>

  <section class="card">
    <header><h3>Result</h3><span class="meta">${esc(r.params?.bar ?? "—")} · ${fnum(r.costs?.rt_bps, 2)} bps RT</span></header>
    ${gatesBlock(r.gates, ["pf_net", "pf_ci_low", "t_stat", "trades", "cost_stress_2x", "mdd_budget", "funding"])}
    <div class="extras">
      ${extras.map(([k, v]) => `<span><b>${esc(k)}</b> ${esc(v)}</span>`).join("")}
    </div>
    <p class="foot-note">Cycle <b class="mono">${esc(r.cycle_id)}</b>: PBO ${fnum(cyc?.pbo, 2)} · DSR ${fnum(cyc?.dsr, 2)} · ${cyc?.verdict === "REJECTED" ? "approval blocked" : "valid cycle"}.</p>
  </section>

  <div class="section"><h2>Capital curve</h2><span class="meta">monthly · 0.5% risk per trade</span></div>
  <section class="card">
    ${equityChart(r.equity, "var(--c1)", r.id)}
    <div class="chart-legend">
      <span><i style="background:var(--c1)"></i>capital (×)</span>
      <span>Funding ${m.funding_r ? `${fnum(m.funding_r, 3)} R/trade` : "not included"}</span>
    </div>
  </section>

  <details class="fold">
    <summary>Parameters, costs and artifacts</summary>
    <div class="trio">
      <section><h4>Parameters</h4><pre class="code">${esc(JSON.stringify(r.params, null, 2))}</pre></section>
      <section><h4>Costs</h4><pre class="code">${esc(JSON.stringify(r.costs, null, 2))}</pre></section>
      <section><h4>Artifacts</h4><pre class="code">${esc(JSON.stringify(r.artifacts, null, 2))}</pre></section>
    </div>
    ${r.notes ? `<p class="hint">${esc(r.notes)}</p>` : ""}
  </details>`;
}


