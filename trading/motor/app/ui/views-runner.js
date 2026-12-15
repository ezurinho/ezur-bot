/* Runner page: the multi-asset universe card and the page composition. */

function universeCard(u) {
  if (!u || !u.aggregate) return "";
  const a = u.aggregate, c = u.correlation || {};
  const rows = (u.by_symbol || []).map((s) => `<tr>
    <td class="nowrap"><b>${esc(s.symbol.replace("USDT", ""))}</b></td>
    <td class="nowrap">${fint(s.n)}</td>
    <td class="nowrap ${s.pf_net >= 1 ? "pos" : "neg"}">${fnum(s.pf_net, 3)}</td>
    <td class="nowrap">${fnum(s.sharpe, 2)}</td>
    <td class="nowrap">${fnum(s.t_stat, 2)}</td>
    <td class="nowrap col-aux">${fpct(s.mdd)}</td></tr>`).join("");
  return `<div class="card">
    <header><h3>Multi-asset universe</h3><span class="pill mid">${esc(u.label)}</span></header>
    <div class="card-body">
      <p class="prose">The same rule on ${(u.aggregate.symbols || []).length} perpetuals. Raw t rises because there are more trades, but the assets move together: the correlation adjustment brings it back to the starting point.</p>
      <table class="table compact"><thead><tr><th>Activo</th><th>Trades</th><th>PF</th><th>Sharpe</th><th>t</th><th class="col-aux">MDD</th></tr></thead><tbody>${rows}</tbody></table>
      <div class="cc-box wide">
        <div class="cc-head">Aggregate t and its correction</div>
        <div class="cc-row"><span class="cc-k">Aggregate, independent assets</span><span class="cc-v">${fnum(a.t_stat, 2)}</span><span class="cc-n">${fint(a.n)} trades · PF ${fnum(a.pf_net, 3)}</span></div>
        <div class="cc-row"><span class="cc-k">Strategy correlation</span><span class="cc-v">${fnum(c.mean_rho, 3)}</span><span class="cc-n">low because it does not trade every day</span></div>
        <div class="cc-row"><span class="cc-k">Conditional correlation</span><span class="cc-v">${fnum(c.mean_rho_conditional, 3)}</span><span class="cc-n">when both books are in</span></div>
        <div class="cc-row"><span class="cc-k">Market correlation</span><span class="cc-v">${fnum(c.mean_rho_market, 3)}</span><span class="cc-n">the real dependence between assets</span></div>
        <div class="cc-row"><span class="cc-k">Adjusted t (correlation ${fnum(c.rho_used, 3)})</span><span class="cc-v">${fnum(a.t_stat_adjusted, 2)}</span><span class="cc-n">threshold 3.0 · fails</span></div>
        <div class="cc-warn">Quadrupling the assets bought no power: ${fnum(a.t_stat_adjusted, 2)} against the raw ${fnum(a.t_stat, 2)}. Counting the same move four times does not make it four observations.</div>
      </div>
      <p class="muted">MDD ${fpct(a.mdd)} with risk split across the assets that trade · 2× stress PF ${fnum(a.pf_stress, 3)} · ${fnum(a.years, 2)} years.</p>
    </div>
  </div>`;
}

function viewRunner() {
  if (!S.results) {
    return `<div class="card"><header><h3>No runner artifacts</h3></header><div class="card-body"><p class="prose">Could not read <code>/api/results</code>. Run the runner and reload.</p>
    <pre class="code">python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json</pre></div></div>`;
  }
  const results = S.results.results || [];
  const specs = S.results.specs || [];
  if (!results.length) {
    return `<div class="card"><header><h3>No results</h3><span class="mono faint" style="font-size:11px">${specs.length} specs</span></header><div class="card-body">
      <p class="prose">There are ${specs.length} declared specs and no <code>result.json</code>. The runner is the only legitimate way to produce metrics.</p>
      <pre class="code">python runner/run_strategy.py --spec runner/specs/&lt;spec&gt;.json</pre></div></div>`;
  }
  return `
    <div class="section"><h2>Runner results</h2><span class="meta">${results.length} artifacts · ${specs.length} declared specs</span></div>
    ${cycleCard(S.results.validation)}
    ${verifyCard(S.results.verification)}
    ${sensCard(S.results.sensitivity, S.results.validation)}
    ${(S.results.universe || []).map(universeCard).join("")}
    ${results.map((r) => runnerCard(r, specs.find((s) => s.id === r.spec_id && s.version === r.version))).join("")}
    <details class="fold">
      <summary>Runner contract · spec → result.json</summary>
      <pre class="code">python runner/run_strategy.py --spec runner/specs/btc-trend-1d-donchian-40.json \\
    --register http:// 127.0.0.1:8787

# 1. check the spec against runner/strategy_spec.schema.json
# 2. apply the execution model of PROMPT_V4 §3 (fill open[t+1], stop-first, gap at the open)
# 3. compute metrics, block-bootstrap CI, 2x stress, break-even, plateau and alpha
# 4. evaluate the 12 gates of §6; those needing the cycle stay null, never invented
# 5. write runner/out/&lt;id&gt;-v&lt;version&gt;.json and, with --register, POST /api/runs</pre>
    </details>`;
}

