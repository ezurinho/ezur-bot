/* Runner cards: one gate chip row, one split table, one result and its regimes. */

/* -------------------------------------------------------------------- runner */
const RUNNER_GATES = [
  ["data_integrity", "Integrity"], ["pbo", "PBO"], ["dsr", "DSR"],
  ["oos_t_stat", "t OOS"], ["oos_pf_ci_low", "95% CI PF"], ["trades", "Trades"],
  ["wfa_min_trades", "Trades/fold"], ["cost_stress_2x", "Cost 2×"],
  ["funding_included", "Funding"], ["plateau", "Plateau"],
  ["benchmark_alpha", "Alpha"], ["mdd_budget", "MDD"],
];

const GATE_WORDS = { included: "Incluido", none: "Ausente", excluded: "Ausente", required: "oblig." };

function runGateValue(key, g) {
  if (g.value === null || g.value === undefined) return "—";
  if (typeof g.value === "boolean") return g.value ? "Yeah" : "No";
  if (typeof g.value === "string") return GATE_WORDS[g.value] || g.value;
  if (key === "data_integrity") return `${fint(g.value)} gaps`;
  if (key === "mdd_budget") return `-${fpct(Math.abs(g.value))}`;
  if (key === "trades" || key === "wfa_min_trades") return fint(g.value);
  if (key === "benchmark_alpha") return `${fsigned(g.value * 100, 1)}%`;
  return fnum(g.value, 2);
}

function runGateLimit(key, g) {
  if (g.threshold === true || g.threshold === null || g.threshold === undefined) return "";
  if (typeof g.threshold !== "number") return esc(GATE_WORDS[g.threshold] || String(g.threshold));
  if (key === "data_integrity") return "";
  const op = g.op && !/^[<>]=?$/.test(g.op) ? g.op : g.op === ">=" ? "≥" : g.op === ">" ? ">" : g.op === "≤" ? "≤" : "=";
  const thr = key === "benchmark_alpha" ? `${fsigned(g.threshold * 100, 1)}%` : fnum(g.threshold, 2);
  return `${op} ${thr}`;
}

function runGateChip(key, label, g) {
  if (!g) return "";
  const unknown = g.pass === null || g.pass === undefined;
  const cls = unknown ? "unk" : g.pass ? "pass" : "fail";
  const aria = unknown ? "no data" : g.pass ? "pass" : "fail";
  const val = runGateValue(key, g);
  const lim = runGateLimit(key, g);
  return `<div class="gchip ${cls}" role="group" aria-label="${esc(label)}: ${aria}" title="${esc(`${label} · ${aria}`)}"><i></i><b>${esc(label)}</b><span class="num">${esc(val)}</span>${lim ? `<em>${lim}</em>` : ""}</div>`;
}

function splitRows(r) {
  const rows = [
    ["All", r.metrics?.all, "the complete record, without split"],
    ["IS", r.metrics?.is, `first ${fpct(parseFloat(r.validation?.split?.split("/")[0]) || 0.6, 0)}`],
    ["OOS", r.metrics?.oos, "reserved section, touched once"],
    ["Booking", r.metrics?.reserve, "not used to choose parameters"],
  ].filter(([, m]) => m && m.n);
  return `<div class="card table-wrap"><table class="table split">
    <thead><tr><th>Bucket</th><th class="num">Trades</th><th class="num">Net PF</th><th class="num">95% CI PF</th><th class="num col-aux">t</th><th class="num col-aux">MDD</th></tr></thead>
    <tbody>${rows.map(([name, m, note]) => `<tr>
      <td class="id"><span>${esc(name)}</span><div class="sub">${esc(note)}</div></td>
      <td class="num">${fint(m.n)}</td>
      <td class="num"><b>${fnum(m.pf_net, 3)}</b></td>
      <td class="num mono faint">${m.pf_ci95?.[0] == null ? "—" : `${fnum(m.pf_ci95[0], 2)}–${fnum(m.pf_ci95[1], 2)}`}</td>
      <td class="num col-aux ${m.t_stat >= 3 ? "ok" : "bad"}">${fsigned(m.t_stat, 2)}</td>
      <td class="num col-aux">${fpct(m.mdd, 1)}</td>
    </tr>`).join("")}</tbody>
  </table></div>`;
}

function runnerCard(r, spec) {
  if (r.error) return `<div class="banner bad">${esc(r.error)}</div>`;
  const a = r.artifacts || {};
  const st = r.stress || {};
  const pl = r.robustness?.perturbation || {};
  const bm = r.benchmark || {};
  const fails = Object.entries(r.gates || {}).filter(([, g]) => g.pass === false).length;
  const unknowns = Object.entries(r.gates || {}).filter(([, g]) => g.pass === null || g.pass === undefined).length;
  const eq = r.equity || [];
  const drawable = eq.length > 4 && Math.min(...eq) > 0.1;
  const regId = spec?.label ? `${r.spec_id}-v${r.version}-${spec.label}` : null;
  const reg = regId ? (S.data?.runs || []).find((x) => x.id === regId) : null;
  const clash = reg && reg.verdict !== r.verdict;
  return `
  <section class="card runner-card">
    <header>
      <h3>${esc(r.spec_id)} <span class="faint mono" style="font-size:11px">v${esc(r.version)}</span></h3>
      ${vtag(r.verdict)}
    </header>
    <div class="card-body">
      ${clash ? `<div class="banner mid"><b>Dissenting verdicts.</b> This artifact dictates ${esc(VERDICT_ES[r.verdict] || r.verdict)} with ${Object.keys(r.gates || {}).length} gates; the registry saved ${esc(VERDICT_ES[reg.verdict] || reg.verdict)} for the same run. Runs before the runner do not reevaluate alpha or plateau: logging is append-only.</div>` : ""}
      <div class="grid-specs four">
        <div><div class="k">Family</div><div class="v">${esc(r.family)} · ${esc(r.data?.timeframe_signal)}</div></div>
        <div><div class="k">Signal bars</div><div class="v">${fint(r.data?.bars_signal)}</div></div>
        <div><div class="k">Seed / entorno</div><div class="v" title="${esc(a.env || "")}">${fint(a.seed)}</div></div>
        <div><div class="k">Generado</div><div class="v mono">${esc(String(r.generated_at || "").replace("T", " ").replace("Z", "").slice(0, 16))}</div></div>
      </div>

      <div class="chips-gates">${RUNNER_GATES.map(([k, label]) => runGateChip(k, label, (r.gates || {})[k])).join("")}</div>
      <p class="hint foot">${fails} fail · ${unknowns} no data · ${12 - fails - unknowns} pass.${unknowns ? "Doors without data require the selection cycle." : "The 12 doors evaluated with real data."}</p>

      ${splitRows(r)}

      <div class="grid-specs">
        <div><div class="k">Applied cost</div><div class="v">${fnum(st.applied_rt_bps, 2)} bps RT</div></div>
        <div><div class="k">Break-even</div><div class="v">${st.breakeven_rt_bps == null ? "—" : `${fnum(st.breakeven_rt_bps, 1)} bps RT`}</div></div>
        <div><div class="k">2× cost → PF</div><div class="v">${fnum(st.cost_2x?.pf, 3)}</div></div>
        <div><div class="k">Alpha annual</div><div class="v">${bm.alpha_annual == null ? "—" : fsigned(bm.alpha_annual * 100, 1) + "%"}</div></div>
        <div><div class="k">IC95% alpha</div><div class="v mono" style="font-size:11.5px">${bm.ci95?.[0] == null ? "—" : `${fnum(bm.ci95[0] * 100, 1)}% … ${fnum(bm.ci95[1] * 100, 1)}%`}</div></div>
        <div><div class="k">Plateau ±20%</div><div class="v">${pl.pass == null ? "pendiente" : pl.pass ? "plano" : "pico aislado"}</div></div>
      </div>

      ${drawable ? `<div class="runner-chart">${equityChart(eq, r.verdict === "APPROVED" ? "var(--ok)" : r.verdict === "INCONCLUSIVE" ? "var(--mid)" : "var(--bad)",`${r.spec_id} · ${r.data?.timeframe_signal}`)}</div>` : ""}

      ${regimeBlock(r.robustness?.regimes)}

      ${(r.reasoning || []).length ? `<ul class="prose reasons">${r.reasoning.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${(r.missing_artifacts || []).length ? `<p class="missing">Missing loop artifacts: <span class="mono">${esc(r.missing_artifacts.join(", "))}</span></p>` : ""}
      <p class="hash-line" title="${esc(a.spec_hash || "")} · ${esc(a.data_hash || "")} · ${esc(a.code_sha || "")}"><span>spec ${esc((a.spec_hash || "").replace("sha256:", "").slice(0, 16))}</span><span>data ${esc((a.data_hash || "").replace("sha256:", "").slice(0, 16))}</span><span>code ${esc((a.code_sha || "").replace("sha256:", "").slice(0, 8))}</span></p>
      ${reg ? `<p class="reg-link"><a href="#/runs/${encodeURIComponent(reg.id)}">See the recorded run ${esc(reg.id)}</a> · ${esc(VERDICT_ES[reg.verdict] || reg.verdict)}</p>` : `<p class="reg-link faint">This spec does not yet have a run in the registry.</p>`}
    </div>
  </section>`;
}


/* --------------------------------------------------------------- regimes */
function regimeBlock(reg) {
  if (!reg || !reg.volatility) return "";
  const all = [...Object.values(reg.volatility.buckets || {}), ...Object.values(reg.trend?.buckets || {})]
    .filter((b) => b.pf != null);
  const allLose = all.length > 0 && all.every((b) => b.pf < 1.0);
  const axis = (name, block) => {
    const rows = Object.entries(block.buckets || {});
    return `<div class="reg-axis">
      <div class="k">${esc(name)}</div>
      <div class="reg-bars">${rows.map(([lab, b]) => {
        const bad = b.pf != null && b.pf < 1.0;
        return `<div class="reg-bar${bad ? " bad" : ""}" title="${esc(lab)}: ${fint(b.n)} trades · PF ${fnum(b.pf, 3)} · ${fnum((b.exp_r || 0), 3)} R">
          <span class="lab">${esc(lab)}</span>
          <span class="track"><span class="fill" style="width:${Math.max(2, Math.min(100, ((b.pf || 0) / 3) * 100))}%"></span></span>
          <span class="val">${fnum(b.pf, 2)}</span>
        </div>`;
      }).join("")}</div>
    </div>`;
  };
  return `<div class="regimes">
    <div class="reg-head">
      <span class="k">Market regime at entry</span>
      <span class="reg-flag ${reg.concentrated ? "bad" : (allLose ? "bad" : "ok")}">${allLose ? "no edge in any section" : reg.concentrated ? `concentrated: loses in ${Object.values(reg.losing_buckets || {}).flat().join(", ")}` : "the edge appears in all sections"}</span>
    </div>
    ${axis("Volatilidad ATR/close", reg.volatility)}
    ${axis("20-bar trend", reg.trend)}
  </div>`;
}


