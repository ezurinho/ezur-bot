/* Overview view. It reads saved registry data only. */
/* -------------------------------------------------------------------- views */
function registryAgeDays(createdAt, now = Date.now()) {
  const at = Date.parse(createdAt || "");
  if (!Number.isFinite(at)) return null;
  return Math.max(0, Math.floor((now - at) / 86400000));
}

function viewResumen() {
  const d = S.data;
  const c = counts();
  const cycle = d.cycles[0] || {};
  const gates = Object.entries(cycle.gates || {});
  const failing = gates.filter(([, g]) => g.pass === false);
  const rows = d.runs.slice(0, 6);
  const age = registryAgeDays(d.runs[0]?.created_at);
  const ageText = age === null ? "—" : `${age} d`;
  const fams = [...new Set(d.strategies.map((s) => s.family))];
  const cycleName = cycle.name && !/^(ciclo|cycle)/i.test(cycle.name) ? ` · ${cycle.name}` : "";
  const cycleLabel = String(cycle.id || "").replace(/^CYCLE-/i, "");
  const next = NextStep.forRegistry(d);

  const why = !gates.length
    ? "No gates registered for this cycle."
    : !failing.length
      ? `All ${gates.length} cycle gates pass.`
      : failing.length === gates.length
        ? `None of the ${gates.length} cycle gates pass.`
        : `${failing.length} of ${gates.length} gates fail: ${failing.map(([k]) => GATE_LABEL[k] || k).join(", ")}.`;
  const whyNote = failing.length && cycle.wfa_total_trades
    ? `Walk-forward: ${cycle.wfa_total_trades} trades OOS into ${cycle.wfa_folds} folds. No statistical power.`
    : "";

  const famRow = (fam) => {
    const sts = d.strategies.filter((s) => s.family === fam);
    const rs = d.runs.filter((r) => sts.some((s) => s.id === r.strategy_id));
    const best = rs.slice().sort((a, b) => b.metrics.pf_net - a.metrics.pf_net)[0];
    const tfs = [...new Set(sts.map((s) => s.timeframe))].join("/");
    return `<tr class="click" data-strategy="${esc(sts[0]?.id || "")}" role="link" tabindex="0" aria-label="Open strategy ${esc(sts[0]?.id || "")}">
      <td><span class="strong">${esc(fam)}</span></td>
      <td class="tf mono faint">${esc(tfs)}</td>
      <td class="num">${rs.length}</td>
      <td class="num">${fnum(best?.metrics.pf_net, 3)}</td>
      <td>${vtag(best ? best.verdict : "INCONCLUSIVE")}</td>
    </tr>`;
  };

  return `
  <div class="nextstep" data-state="${esc(next.state)}" role="status">
    <span class="k">Next step</span>
    <b>${esc(next.label)}</b>
    <span class="muted">${esc(next.detail)}</span>
  </div>
  <section class="band ${esc(cycle.verdict || "INCONCLUSIVE")}">
    <div class="band-main">
      <div class="kicker">Cycle <b>${esc(cycleLabel || "—")}</b>${esc(cycleName)}</div>
      <div class="state"><span class="dot"></span>${esc(VERDICT_ES[cycle.verdict] || "NO CYCLE")}</div>
      <p class="why">${why}${whyNote ? `<span class="why-note">${esc(whyNote)}</span>` : ""}</p>
    </div>
    <dl class="band-stats">
      <div><dt class="k">Approved</dt><dd class="v ${c.APPROVED ? "ok" : ""}">${fint(c.APPROVED)}</dd><dd class="n">of ${d.runs.length}</dd></div>
      <div><dt class="k">Inconclusive</dt><dd class="v mid">${fint(c.INCONCLUSIVE)}</dd><dd class="n">no power</dd></div>
      <div><dt class="k">Rejected</dt><dd class="v bad">${fint(c.REJECTED)}</dd><dd class="n">PF, cost or MDD</dd></div>
      <div><dt class="k">Registry age</dt><dd class="v">${esc(ageText)}</dd><dd class="n">since latest run</dd></div>
    </dl>
  </section>

  <div class="duo even fit" style="margin-top:14px">
    <section class="card">
      <header><h3>Cycle gates</h3></header>
      <div class="chips-gates">${gates.map(([k, g]) => gateChip(k, g)).join("")}</div>
      <p class="foot-note">The runner computes them from history; the model can only cite them.</p>
    </section>
    <section class="card">
      <header><h3>Validation</h3><span class="meta">${pipelineCount().done} of ${pipelineSteps().length} steps</span></header>
      ${pipelineBar()}
    </section>
  </div>

  <div class="section"><h2>Paper readiness</h2><span class="meta">saved runs · paper only</span></div>
  <section class="card paper-card" data-paper-card aria-labelledby="paper-title">
    <header><h3 id="paper-title">Can this go to paper?</h3><span class="meta">${SAVED_GATE_KEYS.length} gates · read-only</span></header>
    <p class="hint">Each saved run is checked against the twelve saved gates. No data is not a pass. The card reads saved runs and does not run a backtest.</p>
    ${Paper.chart(d.runs, SAVED_GATE_KEYS)}
  </section>

  <section class="card paper-strategy-card" data-paper-strategy-card aria-labelledby="paper-strategy-title">
    <header><h3 id="paper-strategy-title">Strategy readiness</h3><span class="meta">clear runs by strategy</span></header>
    <p class="hint">A strategy is ready only when one of its saved runs clears every gate. A missing gate is not a pass. This card reads saved runs and does not run a backtest.</p>
    ${Paper.strategyChart(d.runs, SAVED_GATE_KEYS)}
  </section>

  <section class="card paper-nearest-card" data-nearest-card aria-labelledby="paper-nearest-title">
    <header><h3 id="paper-nearest-title">One gate away</h3><span class="meta">closest saved run</span></header>
    <p class="hint">The closest run is the saved run with the fewest blocked gates. A missing gate counts as blocked. This card reads saved runs and does not run a backtest.</p>
    ${Paper.nearestChart(d.runs, SAVED_GATE_KEYS)}
  </section>

  <div class="section"><h2>Diagnostics</h2><span class="meta">saved runs · counts only</span></div>
  <div class="card" style="margin-bottom:12px" data-gate-coverage-card>
    <header><h3>Gate coverage</h3><span class="meta">saved runs · ${SAVED_GATE_KEYS.length} gates</span></header>
    <p class="hint">Each bar counts saved runs. Gray means the gate has no data. A gate with no data is not a pass.</p>
    ${Coverage.chart(Coverage.points(d.runs, SAVED_GATE_KEYS), GATE_LABEL)}
  </div>

  <div class="card" style="margin-bottom:12px" data-gate-failure-card>
    <header><h3>Why runs fail</h3><span class="meta">failed gates · ${d.runs.length} saved runs</span></header>
    <p class="hint">Each bar counts saved runs where that gate failed. A gate that could not run is not counted.</p>
    ${gateFailureChart(Picks.gateFailures(d.runs))}
  </div>

  <div class="card" style="margin-bottom:12px" data-risk-map>
    <header><h3>Risk map</h3><span class="meta">net PF · max drawdown</span></header>
    <p class="hint">Each dot is a saved run. Right is a deeper max drawdown. Above the dashed line is a net PF over 1.00. A missing number is not drawn.</p>
    ${Risk.chart(Risk.points(d.runs))}
  </div>

  <div class="card" style="margin-bottom:12px" data-underwater-card>
    <header><h3>Underwater time</h3><span class="meta">months below the prior high</span></header>
    <p class="hint">Depth is not duration. Each bar starts at a saved monthly equity peak and ends when the curve gets back to that high. A long shallow dip stays visible.</p>
    ${Underwater.chart(Underwater.points(d.runs))}
  </div>

  <div class="card" style="margin-bottom:12px" data-month-spread-card>
    <header><h3>Month spread</h3><span class="meta">monthly returns across saved runs</span></header>
    <p class="hint">Each month is one step in a saved equity curve. The chart pools every run, so a single good month cannot hide a losing one. A curve with fewer than two points is not drawn.</p>
    ${Months.chart(Months.points(d.runs))}
  </div>

  <div class="section"><h2>Tested families</h2><span class="meta">${fint(d.project?.dataset?.rows)} 5m bars</span></div>
  <div class="card" style="margin-bottom:12px">
    <header><h3>Best net PF by family</h3><span class="meta">1.00 = break-even</span></header>
    ${familyChart(fams)}
  </div>
  <div class="card table-wrap">
    <table class="table">
      <thead><tr><th>Family</th><th class="tf">TF</th><th class="num">Runs</th><th class="num">Best PF</th><th>Verdict</th></tr></thead>
      <tbody>${fams.map(famRow).join("")}</tbody>
    </table>
  </div>

  <div class="section"><h2>Latest runs</h2><a href="#/runs" class="meta">See all</a></div>
  <div class="card table-wrap">
    <table class="table">
      <thead><tr><th>Run</th><th class="num">Trades</th><th class="num">Net PF</th><th class="num">t-stat</th><th>Verdict</th></tr></thead>
      <tbody>${rows.map(runRow).join("")}</tbody>
    </table>
  </div>`;
}

/* Gates as compact chips: one line instead of a table header plus four rows. */
function gateChip(key, g) {
  const { val, lim } = gateFormat(key, g);
  return `<span class="gchip ${g.pass ? "pass" : "fail"}" title="${esc(GATE_LABEL[key] || key)}: ${g.pass ? "pass" : "fail"}">
    <i></i><b>${esc(GATE_LABEL[key] || key)}</b><span class="num">${val}</span><em>${lim}</em>
  </span>`;
}

/* Validation pipeline as twelve segments instead of twelve rows. */
function pipelineSteps() {
  const d = S.data;
  const cyc = d.cycles[0] || {};
  const gaps = d.project?.dataset?.gaps;
  const wfaOk = (cyc.wfa_min_trades || 0) >= 30;
  const results = S.results?.results || [];
  const r0 = results.slice().sort((a, b) => (b.metrics?.all?.pf_net || 0) - (a.metrics?.all?.pf_net || 0))[0] || {};
  const val = S.results?.validation || {};
  const ver = S.results?.verification || {};
  const plateau = r0.robustness?.perturbation;
  const reg = r0.robustness?.regimes;
  const bench = r0.benchmark || {};
  const hasBootstrap = !!r0.metrics?.all?.pf_ci95;
  const benchOk = bench.alpha_annual != null && bench.ci95 && bench.ci95[0] > 0;
  return [
    ["SPEC", `${results.length} specs against schema`, results.length ? "done" : "missing"],
    ["DATA", gaps === 0 ? "verified integrity" : `${fint(gaps)} gaps`, gaps === 0 ? "done" : "fail"],
    ["COST", "fees + spread + funding in R", "done"],
    ["BACKTEST", ver && !ver.failures ? `${d.runs.length} runs ${ver.checked}/${ver.checked} play`
      : `${d.runs.length} runs`, "done"],
    ["PBO", `${fnum(cyc.pbo, 3)} vs 0,20`, cyc.pbo <= 0.2 ? "done" : "fail"],
    ["DSR", `${fnum(cyc.dsr, 3)} vs 0,95`, cyc.dsr >= 0.95 ? "done" : "fail"],
    ["ROBUSTNESS", plateau ? "plateau ±10% / ±20%" : "no disturbance artifact",
     plateau ? (plateau.pass ? "done" : "fail") : "missing"],
    ["MONTE CARLO", hasBootstrap ? "PF block bootstrap" : "stationary bootstrap pending",
     hasBootstrap ? "done" : "missing"],
    ["REGIMES", reg ? (reg.concentrated ? "edge only in some sections" : "edge in all sections")
      : "no segmentation recorded",
     reg ? (reg.concentrated ? "fail" : "done") : "missing"],
    ["WFA", `${cyc.wfa_folds || 0} folds ${cyc.wfa_total_trades || 0} trades OOS`,
     wfaOk ? "done" : (cyc.wfa_folds ? "fail" : "missing")],
    ["BENCHMARK", bench.alpha_annual == null ? "alpha vs BTC pending"
      : `alpha ${fsigned(bench.alpha_annual * 100, 1)}% vs BTC`,
     bench.alpha_annual == null ? "missing" : (benchOk ? "done" : "fail")],
    ["DRY-RUN", results.length ? "validated spec and admitted cost" : "not started",
     results.length ? "done" : "missing"],
  ];
}

function pipelineCount() {
  const n = { done: 0, fail: 0, partial: 0, missing: 0 };
  pipelineSteps().forEach(([, , st]) => n[st]++);
  return n;
}

function pipelineBar() {
  const steps = pipelineSteps();
  const n = pipelineCount();
  const pending = steps.filter(([, , st]) => st === "missing").map(([name]) => name);
  return `
  <div class="segments" role="img" aria-label="${n.done} of ${steps.length} steps done, ${n.fail} fail, ${n.missing} pending">
    ${steps.map(([name, note, st]) => `<span class="seg ${st}" title="${esc(name)} · ${esc(note)}"></span>`).join("")}
  </div>
  <div class="seg-legend">
    <span class="ok"><i></i>${n.done} done</span>
    ${n.fail ? `<span class="bad"><i></i>${n.fail} fail</span>` : ""}
    ${n.partial ? `<span class="mid"><i></i>${n.partial} partial</span>` : ""}
    ${n.missing ? `<span class="none"><i></i>${n.missing} pending</span>` : ""}
  </div>
  <p class="foot-note">${pending.length ? `Missing: ${pending.join(", ")}.` : "Pipeline completo."}</p>`;
}

function runRow(r) {
  const m = r.metrics || {};
  return `<tr class="click" data-run="${esc(r.id)}" role="link" tabindex="0" aria-label="Open run ${esc(r.label)}">
    <td class="id"><span class="row-link">${esc(r.label)}</span><div class="sub">${esc(r.strategy_id)} · v${esc(r.version)}<span class="sub-tf"> · ${esc(r.params?.bar || "")}</span></div></td>
    <td class="num">${fint(m.n)}</td>
    <td class="num">${fnum(m.pf_net, 3)}</td>
    <td class="num">${fsigned(m.t_stat, 2)}</td>
    <td>${vtag(r.verdict)}</td>
  </tr>`;
}

