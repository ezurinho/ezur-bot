/* Runner verification: the re-run check and the universe sensitivity table. */

/* ------------------------------------------------------- selection cycle card */
function verifyCard(v) {
  if (!v || v.error) return "";
  const ok = !v.failures;
  const fam = {};
  for (const r of v.runs || []) fam[r.family] = (fam[r.family] || 0) + 1;
  const famText = Object.entries(fam).map(([k, n]) => `${PORT[k] || k} ${n}`).join(" · ");
  const rows = (v.runs || []).map(r => {
    const same = Math.abs(Number(r.registry_pf_net) - Number(r.engine_pf_net)) <= 1.5e-3;
    const pfCell = same ? fnum(r.registry_pf_net, 3)
      : `${fnum(r.registry_pf_net, 3)} → ${fnum(r.engine_pf_net, 3)}`;
    const label = String(r.id || "").split(/-v[\d.]+-/).pop();
    // A defective row has no diffs (nothing was compared) and no verdict: a
    // missing field must not take the whole view down with it.
    const diffs = (r.diffs || []).join(" · ");
    const status = r.ok === true ? "reproduce" : r.ok === false ? "discrepa" : "omite";
    return `
    <tr${r.ok === false ? ' class="bad"' : r.ok === null ? ' class="muted"' : ""}>
      <td class="mono nowrap" title="${esc(r.id)}">${esc(label)}</td>
      <td class="num">${fint(r.trades)}</td>
      <td class="num mono">${pfCell}</td>
      <td title="${esc(diffs || (r.ok === null ? "registro defectuoso documentado" : ""))}">${status}</td>
    </tr>`;
  }).join("");
  const bench = v.benchmark || {};
  const vm = bench.vol_matched || {};
  const bRows = (v.runs || []).slice()
    .sort((a, b) => (b.alpha_annual ?? -9) - (a.alpha_annual ?? -9))
    .map(r => {
      const a = r.alpha_annual;
      const ci = r.alpha_ci95 || [null, null];
      const vmRow = r.vol_matched || {};
      const vTag = { bate: "beats", indistinguible: "unclear", pierde: "loses" }[r.alpha_verdict] || "—";
      return `
    <tr>
      <td class="mono nowrap" title="${esc(r.id)}">${esc(r.id.split(/-v[\d.]+-/).pop())}</td>
      <td class="num mono ${a >= 0 ? "pos" : "neg"}" title="IC95 [${fnum(ci[0] * 100, 0)}%, ${fnum(ci[1] * 100, 0)}%]">${fsigned(a * 100, 1)}%</td>
      <td class="num mono faint col-aux">[${fnum(ci[0] * 100, 0)}, ${fnum(ci[1] * 100, 0)}]</td>
      <td class="num mono ${(vmRow.alpha_annual ?? -1) >= 0 ? "pos" : "neg"}">${vmRow.alpha_annual == null ? "—" : fsigned(vmRow.alpha_annual * 100, 1) + "%"}</td>
      <td>${vTag}</td>
    </tr>`;
    }).join("");
  return `
  <div class="card runner-card verify-card">
    <div class="card-head">
      <div><h3>Verified registry</h3><div class="meta">Each run is rebuilt from its <span class="mono">params</span> and re-executed in the engine</div></div>
      <span class="pill ${ok ? "ok" : "bad"}">${ok ? `${v.checked}/${v.checked} reproduced` : `${v.failures} not reproduced`}</span>
    </div>
    <div class="card-body">
      <div class="grid-specs four">
        <div><div class="k">Runs</div><div class="v">${fint(v.checked)}</div></div>
        <div><div class="k">Mismatches</div><div class="v">${fint(v.failures || 0)}</div></div>
        <div><div class="k">Families</div><div class="v" style="font-size:11.5px">${esc(famText)}</div></div>
        <div><div class="k">Tolerance</div><div class="v" style="font-size:11.5px">exact n · PF ±0.0015</div></div>
      </div>
      <p class="hint">Engine and registry are independent: the first executes, the second stores. If a recorded number does not come from re-running its own parameters, the registry is not a source of truth.</p>
      <details class="disc"><summary>Run by run</summary>
        <table class="table split">
          <thead><tr><th>Config</th><th class="num">Trades</th><th class="num">Net PF</th><th>Result</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </details>
      ${bench.bate != null ? `<div class="bench-line">
        <span>Alpha vs buy and hold</span>
        <b>${fint(bench.bate)} beats</b><i>·</i><b>${fint(bench.indistinguible)} unclear</b><i>·</i><b class="neg">${fint(bench.pierde)} loses</b>
        <em>at equal risk: ${fint(vm.bate)} / ${fint(vm.indistinguible)} / ${fint(vm.pierde)}</em>
      </div>` : ""}
      <details class="disc"><summary>Alpha by configuration</summary>
        <table class="table split">
          <thead><tr><th>Config</th><th class="num"><span class="lc">α</span> annual</th><th class="num col-aux">95% CI</th><th class="num"><span class="lc">α</span> equal</th><th>Verdict</th></tr></thead>
          <tbody>${bRows}</tbody>
        </table>
        <p class="hint">The compared segment is out of sample (60–80% of the interval). <b>Risk-matched alpha</b> scales the strategy's daily returns by σ(B&H)/σ(strategy): it answers whether the rule beats the asset <em>at the same risk</em>, not with the position size the 0.5% per trade imposes. The measurement is appended to the registry as an <span class="mono">audit</span> event per run, not rewritten in the original row.</p>
      </details>
      <p class="hash-line"><span>data ${esc(v.data_hash || "")}</span><span>${esc(v._file || "")}</span><span>${esc(v._mtime || "")}</span></p>
    </div>
  </div>`;
}

function sensCard(v, canon) {
  if (!v || v.error || !canon) return "";
  const g = v.dsr_by_group || {};
  const rows = Object.entries(g)
    .sort((a, b) => (b[1].dsr || 0) - (a[1].dsr || 0))
    .map(([sid, d]) => `
    <tr>
      <td class="mono nowrap">${esc(sid.replace("BTC-", ""))}</td>
      <td class="num">${fint(d.trials)}</td>
      <td class="num mono ${d.dsr >= 0.95 ? "pos" : "neg"}">${fnum(d.dsr, 3)}</td>
      <td class="num mono">${fnum(d.sharpe_annual, 2)} vs ${fnum(d.sr0_annual, 2)}</td>
    </tr>`).join("");
  const cmp = (label, a, b, fmt) => `<tr><td>${label}</td><td class="num mono">${fmt(a)}</td><td class="num mono">${fmt(b)}</td></tr>`;
  const n3 = x => fnum(x, 3);
  return `
  <div class="card runner-card sens-card">
    <div class="card-head">
      <div><h3>Universe sensitivity</h3><div class="meta">The same gates over the 19 registered configurations, not over neighborhoods</div></div>
      <span class="pill mid">trial, not canonical</span>
    </div>
    <div class="card-body">
      <table class="table split">
        <thead><tr><th>Gate</th><th class="num">Canonical (15)</th><th class="num">Registry (19)</th></tr></thead>
        <tbody>
          ${cmp("PBO", canon.pbo?.pbo, v.pbo?.pbo, n3)}
          ${cmp("DSR", canon.dsr?.dsr, v.dsr?.dsr, n3)}
          ${cmp("SR₀ annual", canon.dsr?.sr0_annual, v.dsr?.sr0_annual, x => fnum(x, 2))}
          ${cmp("MinBTL (years)", canon.minbtl?.minbtl_years, v.minbtl?.minbtl_years, x => fnum(x, 1))}
          ${cmp("Trades/fold", canon.wfa?.min_trades_per_fold, v.wfa?.min_trades_per_fold, fint)}
        </tbody>
      </table>
      <p class="hint"><b>A PBO of 0.000 is not robustness.</b> Nine of the 19 configurations lose in every block, so the in-sample winner always wins out of sample too: CSCV has nothing to discriminate. PBO only says something within a homogeneous space, which is why the canonical cycle keeps parametric neighbourhoods.</p>
      <details class="disc"><summary>DSR by hypothesis group</summary>
        <table class="table split">
          <thead><tr><th>Family</th><th class="num">Trials</th><th class="num">DSR</th><th class="num">SR annual vs SR₀</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
        <p class="hint">Grouped by family, DSR ranks the timeframes: 1d is the only one near the threshold; everything at 5m stays at 0.000 because none of its variants beats the noise of its own search space.</p>
      </details>
      <p class="hash-line"><span>${esc(v._file || "")}</span><span>${fint(v.inputs?.universe_size)} configurations</span></p>
    </div>
  </div>`;
}

