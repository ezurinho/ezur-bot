/* Runner selection cycle: the PBO, DSR, MinBTL and walk-forward card. */

function crossCheck(pbo, cp, dsr, psr) {
  const p = pbo && pbo.pbo;
  const c = cp && cp.share_below_median;
  if (p == null && c == null) return "";
  const d = dsr && dsr.dsr;
  const q = psr && psr.psr;
  const disagree = p != null && c != null && ((p <= 0.2) !== (c <= 0.2));
  const rows = [];
  if (p != null) rows.push(`<div class="cc-row"><span class="cc-k">PBO · CSCV</span><span class="cc-v mono">${fnum(p, 3)}</span><span class="cc-n">${p <= 0.2 ? "pass" : "fail"} · ${fint((pbo.n_splits) || 0)} symmetric partitions</span></div>`);
  if (c != null) rows.push(`<div class="cc-row"><span class="cc-k">PBO CPCV</span><span class="cc-v mono">${fnum(c, 3)}</span><span class="cc-n">${c <= 0.2 ? "pass" : "fail"} ${fint(cp.paths)} paths with ${fint(cp.purge_blocks)} bleed block</span></div>`);
  if (d != null) rows.push(`<div class="cc-row"><span class="cc-k">DSR</span><span class="cc-v mono">${fnum(d, 3)}</span><span class="cc-n">${d >= 0.95 ? "pass" : "fail"} · ${fint(dsr.trials)} tests, SR₀ ${fnum(dsr.sr0_annual, 2)}</span></div>`);
  if (q != null) rows.push(`<div class="cc-row"><span class="cc-k">PSR</span><span class="cc-v mono">${fnum(q, 3)}</span><span class="cc-n">${q >= 0.95 ? "pass" : "fail"} · against zero, without deflation</span></div>`);
  return `<div class="cc-box">
    <div class="cc-head">Four views of the same question</div>
    ${rows.join("")}
    ${disagree ? `<p class="cc-warn">The PBO depends on the method: CSCV gives ${fnum(p, 3)} and CPCV gives ${fnum(c, 3)}, and the threshold of 0.20 falls in between. The gate is evaluated with CSCV because it is the declared method, but stating that "the PBO fails" with this difference would be more than what the data supports.</p>` : ""}
    ${q != null && d != null && q >= 0.95 && d < 0.95 ? `<p class="cc-warn">${fnum(q, 3)}'s PSR says there is signal versus zero; the DSR of ${fnum(d, 3)} says that it does not survive ${fint(dsr.trials)} tests. Both things are true: there is something, and it is not enough to attribute it to the rule.</p>` : ""}
  </div>`;
}

function cycleCard(v) {
  if (!v || v.error) return "";
  const pbo = v.pbo || {};
  const dsr = v.dsr || {};
  const mb = v.minbtl || {};
  const w = v.wfa || {};
  currentWfFolds = Array.isArray(w.folds) ? w.folds : [];
  const inp = v.inputs || {};
  const chip = (label, val, lim, ok) =>
    `<div class="gchip ${ok ? "pass" : "fail"}"><i></i><span>${esc(label)}</span><b>${val}</b><em>${esc(lim)}</em></div>`;
  const empty = pbo.pbo == null;
  const okCycle = pbo.pbo != null && pbo.pbo <= 0.2 && dsr.dsr != null && dsr.dsr >= 0.95;
  return `
  <section class="card cycle-card">
    <header>
      <h3>Selection cycle</h3>
      <div class="wf-head">
        ${empty ? `<span class="vtag INCONCLUSIVE"><span class="dot"></span>No data</span>`
        : `<span class="vtag ${okCycle ? "APPROVED" : "REJECTED"}"><span class="dot"></span>${okCycle ? "Passed" : "Refused"}</span>`}
        <label class="wf-limit-label">Windows
          <select data-wf-limit aria-label="Windows to show">
            <option value="5"${wfLimit === "5" ? " selected" : ""}>Last 5</option>
            <option value="10"${wfLimit === "10" ? " selected" : ""}>Last 10</option>
            <option value="all"${wfLimit === "all" ? " selected" : ""}>All</option>
          </select>
        </label>
        <button class="btn small ghost" type="button" data-wf-export ${(w.folds || []).length ? "" : "disabled"}>Export CSV</button>
      </div>
    </header>
    <div class="card-body">
      <div class="grid-specs four">
        <div><div class="k">Universe</div><div class="v">${fint(inp.universe_size)} configurations</div></div>
        <div><div class="k">Sample</div><div class="v">${fint(inp.daily_observations)} days · ${fnum(inp.coverage_years, 1)} years</div></div>
        <div><div class="k">CSCV partitions</div><div class="v">${fint(pbo.n_splits)} · ${fint(pbo.blocks)} blocks</div></div>
        <div><div class="k">Cycle</div><div class="v mono" style="font-size:11.5px">${esc(v.cycle_id || "—")}</div><div class="sub">${esc(String(v.generated_at || "").replace("T", " ").replace("Z", "").slice(0, 16))}</div></div>
      </div>
      <div class="chips-gates">
        ${chip("PBO", fnum(pbo.pbo, 3), "≤ 0,20", pbo.pbo != null && pbo.pbo <= 0.2)}
        ${chip("DSR", fnum(dsr.dsr, 3), "≥ 0,95", dsr.dsr != null && dsr.dsr >= 0.95)}
        ${chip("MinBTL", mb.minbtl_years == null ? "—" : `${fnum(mb.minbtl_years, 1)} years`, `≤ ${fnum(inp.coverage_years, 1)} years`, mb.minbtl_years != null && mb.minbtl_years <= (inp.coverage_years || 0))}
        ${chip("Trades/fold", w.min_trades_per_fold == null ? "—" : fint(w.min_trades_per_fold), "≥ 30", (w.min_trades_per_fold || 0) >= 30)}
      </div>
      ${crossCheck(pbo, v.cpcv, dsr, v.psr)}
      <div class="grid-specs">
        <div><div class="k">Sharpe annual vs SR₀</div><div class="v mono">${fnum(dsr.sharpe_annual, 2)} vs ${fnum(dsr.sr0_annual, 2)}</div><div class="sub">${fint(dsr.trials)} trials · ${esc(dsr.source || "")}</div></div>
        <div><div class="k">WFA out of sample</div><div class="v mono">${fint(w.total_oos_trades)} trades · PF ${fnum(w.oos_pf_aggregate, 3)}</div><div class="sub">${fint(w.evaluated_folds)} folds evaluated of ${fint(w.folds_requested)}</div></div>
        <div><div class="k">Winning config</div><div class="v mono">${esc(v.dsr_config || "—")}</div><div class="sub">best Sharpe in the universe</div></div>
        <div><div class="k">Artifact</div><div class="v mono hash" title="${esc(v._file || "")}">${esc((v._file || "").split("/").pop())}</div><div class="sub">${fint(v._bytes)} B · specs ${esc((inp.specs_hash || "").slice(7, 15))}</div></div>
      </div>
      ${typeof walkforwardChart === "function" ? walkforwardChart(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.equity === "function" ? walkforwardChart.equity(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.ranking === "function" ? walkforwardChart.ranking(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.summary === "function" ? walkforwardChart.summary(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.symbolTotals === "function" ? walkforwardChart.symbolTotals(visibleWfFolds()) : ""}
      ${typeof walkforwardChart === "function" && typeof walkforwardChart.symbols === "function" ? walkforwardChart.symbols(visibleWfFolds()) : ""}
      <details class="fold">
        <summary>Walk-forward per fold</summary>
        <div class="table-wrap">
          <table class="table split">
            <thead><tr><th>Fold</th><th>OOS</th><th>Config</th><th class="num">Trades</th><th class="num">PF</th></tr></thead>
            <tbody>${(w.folds || []).map((f) => `<tr>
              <td class="id">${fint(f.fold)}</td>
              <td class="mono" style="font-size:11px">${esc((f.oos || []).join(" → "))}</td>
              <td class="mono" style="font-size:11px">${esc(f.chosen || "—")}</td>
              <td class="num">${fint(f.oos_trades)}</td>
              <td class="num">${fnum(f.oos_pf, 3)}</td>
            </tr>`).join("")}</tbody>
          </table>
        </div>
      </details>
      ${(v.caveats || []).length ? `<ul class="prose reasons">${v.caveats.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}
    </div>
  </section>`;
}

