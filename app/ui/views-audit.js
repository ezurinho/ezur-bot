/* Audit views: the append-only event log and the project artifacts page. */

function viewLog() {
  const f = S.logFilter;
  const ev = S.data.events.filter((e) => f === "all" || e.type === f);
  const types = ["all", ...new Set(S.data.events.map((e) => e.type))];
  return `
  <div class="toolbar">
    ${types.map((t) => `<button class="btn small ghost ${f === t ? "on" : ""}" data-log="${esc(t)}">${t === "all" ? "All" : esc(t)}</button>`).join("")}
    <span class="count">${ev.length} events</span>
  </div>
  ${S.data.event_total > S.data.events.length
    ? `<p class="muted small">Showing the newest ${fint(S.data.events.length)} of ${fint(S.data.event_total)} events. Export the log for the full trail.</p>`
    : ""}
  <div class="card">
    ${ev.length ? ev.map((e, i) => {
      const stamp = String(e.ts).replace("T", " ").replace("Z", "");
      const day = stamp.slice(0, 10), clock = stamp.slice(11);
      const prev = i ? String(ev[i - 1].ts).replace("T", " ").replace("Z", "").slice(0, 10) : null;
      const when = day === prev ? esc(clock.slice(0, 5)) : esc(stamp);
      return `<div class="logrow${e.run_id ? " link" : ""}"${e.run_id ? ` data-run="${esc(e.run_id)}" role="link" tabindex="0"` : ""}>
      <div class="ts${day === prev ? " hms" : ""}">${when}</div>
      <div class="actor">${esc(e.actor)}</div>
      <div class="msg${e.message.length > 160 ? " clamp" : ""}"${e.message.length > 160 ? ` title="${esc(e.message)}"` : ""}>${esc(e.message)}</div>
    </div>`;
    }).join("") : `<div class="empty">No events</div>`}
  </div>`;
}

function viewProyecto() {
  const p = S.data.project || {};
  const ds = p.dataset || {};
  const files = S.data.files || [];
  return `
  <div class="duo even fit">
    <section class="card">
      <header><h3>Dataset</h3><span class="mono faint" style="font-size:11px">${esc(ds.instrument)}</span></header>
      <div class="stack">
        <div><div class="k">Source</div><div class="v">${esc(ds.source)}</div></div>
        <div><div class="k">Coverage</div><div class="v">${esc((ds.start || "").slice(0, 10))} → ${esc((ds.end || "").slice(0, 10))} · ${fint(ds.rows)} 5m bars</div></div>
        <div><div class="k">Integrity</div><div class="v">${fint(ds.gaps)} gaps · ${fint(ds.duplicates)} duplicates · ${fint(ds.funding_events)} funding events</div></div>
        <div><div class="k">Normalized hash</div><div class="v hash" title="${esc(ds.sha256 || "")}">${esc(ds.sha256 || "—")}</div></div>
      </div>
    </section>
    <section class="card">
      <header><h3>Governance</h3><span class="mono faint" style="font-size:11px">v${esc(p.engine_version)}</span></header>
      <div class="grid-specs">
        <div><div class="k">Risk per trade</div><div class="v">${fpct(p.risk_per_trade, 2)}</div></div>
        <div><div class="k">Maximum MDD</div><div class="v">${fpct(p.budget?.max_mdd, 0)}</div></div>
        <div><div class="k">Target vol</div><div class="v">${fpct(p.budget?.target_vol_annual, 0)} annual</div></div>
        <div><div class="k">Money management</div><div class="v">${esc(p.pm)}</div></div>
      </div>
      <p class="hint foot">Runs are inserted with a unique id and never updated. Events are append-only. The final verdict is human.</p>
    </section>
  </div>

  <div class="section"><h2>Project artifacts</h2><span class="meta">${files.filter((f) => f.exists).length}/${files.length} verified</span></div>
  <div class="card table-wrap"><table class="table files">
    <thead><tr><th>Path</th><th class="num bytes">Bytes</th><th>Modified</th><th>Status</th></tr></thead>
    <tbody>${files.map((f) => `<tr>
      <td class="id"><span class="fname" title="${esc(f.path)}">${esc(f.path)}</span><div class="sub mono" title="${esc(f.sha256 || "")}">${esc(f.sha256 || "—")}</div></td>
      <td class="num bytes">${f.exists ? fint(f.bytes) : "—"}</td>
      <td class="mono faint">${esc(f.mtime || "—")}</td>
      <td>${fileTag(f.exists, f.unreadable)}</td>
    </tr>`).join("")}</tbody>
  </table></div>

  <details class="fold">
    <summary>Contract for the runner · POST /api/runs</summary>
    <pre class="code">curl -X POST http:// 127.0.0.1:8787/api/runs -H "Content-Type: application/json" -d @run.json

{
  "strategy_id": "BTC-ORB-5M",
  "label": "orb_45min",
  "version": "1.0.1",
  "cycle_id": "CYCLE-2026-11",
  "params": { "bar": "5m", "range_bars": 9 },
  "costs": { "rt_bps": 10.14, "funding": false, "cost_r": 0.2 },
  "metrics": {
    "n": 4200, "pf_net": 0.71, "pf_stress": 0.49,
    "pf_ci95": [0.66, 0.76], "t_stat": -2.1, "mdd": -0.62,
    "sharpe": -1.2, "win": 0.36, "exp_net_r": -0.22
  },
  "artifacts": { "data_hash": "…", "seed": 7 }
}</pre>
    <p class="hint">The server recomputes the gates and the verdict: if the cycle fails PBO/DSR, no run can be APPROVED. Duplicating an id returns 409: the registry is append-only.</p>
  </details>`;
}

