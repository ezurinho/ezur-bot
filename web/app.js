"use strict";

const $ = (sel) => document.querySelector(sel);
const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 0,
});
const int = new Intl.NumberFormat("en-US");

const state = {
  symbol: "BTC", market: "spot", days: 90, overview: null, screenWindow: null,
  coverageRows: [], coverageFilter: "",
};
const charts = { price: null, funding: null, basis: null };
const REFRESH_MS = 60_000;
const graphView = window.ParesGraph.create({
  canvas: $("#graph"),
  tip: $("#graph-tip"),
  chip: $("#graph-chip"),
  sub: $("#graph-sub"),
  top: $("#graph-top"),
});
const screenView = window.ParesScreen.create({
  select: $("#screen-window"),
  body: $("#screen-body"),
  empty: $("#screen-empty"),
  chip: $("#screen-chip"),
  sub: $("#screen-sub"),
  funnel: $("#screen-funnel"),
  meta: $("#screen-meta"),
  table: $("#screen-pairs"),
  scroll: $("#screen-table-scroll"),
  onSelect: (windowId) => {
    state.screenWindow = windowId;
    loadScreen(true);
  },
});
const reportsView = {
  chip: $("#reports-chip"),
  sub: $("#reports-sub"),
  hint: $("#reports-hint"),
  empty: $("#reports-empty"),
  scroll: $("#reports-table-scroll"),
  rows: $("#reports-rows"),
};
const coverageView = window.ParesCoverage.create({
  root: $("#calendar-body"),
  sub: $("#calendar-sub"),
  chip: $("#calendar-chip"),
});
const focusView = window.ParesFocus.create({
  root: $("#focus-body"),
  onShow: (a, b) => {
    $("#screen-panel").scrollIntoView({ block: "start", behavior: "smooth" });
    screenView.reveal(a, b);
  },
});
const healthView = window.ParesHealth.create({ root: $("#health-grid"), score: $("#health-score") });
const health = {
  loading: true,
  quality: null,
  latestBar: null,
  walkforward: null,
  screen: null,
};

function paintHealth() {
  healthView.paint({ ...health, now: Date.now() });
}

/* ---------- formatting ---------- */

function fmtPrice(value) {
  if (!Number.isFinite(value)) return "—";
  const digits = value >= 1000 ? 2 : value >= 1 ? 3 : 5;
  return value.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function fmtDay(ts) {
  if (!ts) return "—";
  return new Date(ts).toISOString().slice(0, 10);
}

function fmtPct(value, digits = 2) {
  if (!Number.isFinite(value)) return "—";
  return (value * 100).toFixed(digits) + "%";
}

// The quality chip says how old its report is: a passing report from a week
// ago is not the same news as one written after the last backfill.
function ageLabel(iso) {
  const then = Date.parse(iso);
  if (!Number.isFinite(then)) return "";
  const minutes = Math.max(0, Math.round((Date.now() - then) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min old`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} h old`;
  return `${Math.round(hours / 24)} d old`;
}

// The manifest inventory is cached for a few seconds; name when it ran so a
// frozen panel does not look like a fresh check.
function checkedLabel(iso) {
  const then = Date.parse(iso);
  if (!Number.isFinite(then)) return "";
  const at = new Date(then).toISOString();
  const today = new Date().toISOString().slice(0, 10);
  const day = at.slice(0, 10);
  return `checked ${day === today ? at.slice(11, 16) : `${day} ${at.slice(11, 16)}`} UTC`;
}

function quantile(sorted, q) {
  if (!sorted.length) return 0;
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  const next = sorted[base + 1] ?? sorted[base];
  return sorted[base] + rest * (next - sorted[base]);
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function dayLabel(seconds) {
  const d = new Date(seconds * 1000);
  return `${MONTHS[d.getUTCMonth()]} ${String(d.getUTCDate()).padStart(2, "0")}`;
}

// uPlot calls `values` with a splits array, but also with a bare number while
// measuring space. Handle both instead of assuming an array.
function axisDate(u, splits) {
  if (Array.isArray(splits)) return splits.map(dayLabel);
  if (typeof splits === "number") return dayLabel(splits);
  return "";
}

const AXIS = {
  stroke: "#6b6353",
  grid: { stroke: "rgba(29,27,22,0.09)", width: 1 },
  ticks: { stroke: "rgba(29,27,22,0.14)", width: 1 },
  font: "11px ui-monospace, monospace",
};

/* ---------- charts ---------- */

function makeChart(elementId, spec) {
  const target = document.getElementById(elementId);
  const options = {
    height: spec.height,
    padding: [10, 8, 4, 8],
    cursor: { drag: { x: true, y: false, setScale: false } },
    legend: { show: false },
    scales: { x: { time: true } },
    axes: [
      { ...AXIS, values: axisDate, size: 30 },
      {
        ...AXIS,
        size: 58,
        label: spec.yLabel,
        labelSize: 12,
        labelFont: "10px ui-monospace, monospace",
      },
    ],
    series: [
      {},
      {
        label: spec.label,
        stroke: spec.stroke,
        width: spec.width ?? 1.2,
        fill: spec.fill,
        paths: spec.bars ? uPlot.paths.bars({ size: [0.62, 8] }) : undefined,
        points: { show: false },
      },
    ],
  };
  const chart = new uPlot(options, [[], []], target);
  const fit = () => chart.setSize({ width: target.clientWidth, height: target.clientHeight });
  new ResizeObserver(fit).observe(target);
  fit();
  return chart;
}

function ensureChart(kind) {
  if (charts[kind]) return charts[kind];
  const specs = {
    price: {
      height: 300,
      yLabel: "USD",
      label: "close",
      stroke: "#2e5b4f",
      width: 1.4,
      fill: "rgba(46,91,79,0.12)",
    },
    funding: {
      height: 150,
      yLabel: "%",
      label: "rate",
      stroke: "#2f6b4f",
      fill: "rgba(47,107,79,0.18)",
      bars: true,
    },
    basis: { height: 150, yLabel: "bp", label: "basis", stroke: "#8a5f1a" },
  };
  charts[kind] = makeChart(`${kind}-chart`, specs[kind]);
  return charts[kind];
}

function mount(kind, hasData, data) {
  $(`#${kind}-chart`).hidden = !hasData;
  if (hasData) ensureChart(kind).setData(data);
}

/* ---------- data ---------- */

async function getJSON(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const error = new Error(`${response.status} ${url}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

/* ---------- rendering ---------- */

function renderFacts(ov) {
  const facts = [
    ["capital", money.format(ov.capital_usd)],
    ["universe", `${ov.universe_size} symbols`],
    ["venues", `${ov.venues.primary} + ${ov.venues.secondary}`],
    ["last candle", fmtDay(ov.last_bar_ts)],
  ];
  $("#facts").innerHTML = facts
    .map(([k, v]) => `<div class="fact"><span class="k">${k}</span><span class="v">${v}</span></div>`)
    .join("");
  $("#mode").textContent = ov.mode;
  $("#rules").textContent =
    `entry |z| ≥ ${ov.strategy.entry_z.toFixed(1)} · exit |z| ≤ ${ov.strategy.exit_z.toFixed(1)}` +
    ` · stop |z| ≥ ${ov.strategy.stop_z.toFixed(1)} · time-stop ${ov.strategy.time_stop_days} d` +
    ` · ${ov.strategy.max_pairs} max pairs · kill at ${money.format(ov.strategy.max_drawdown_usd)}`;
}

function renderSymbols(ov) {
  const missing = new Set(ov.series.filter((row) => row.rows === 0).map((row) => row.symbol));
  const failed = new Set(
    ov.series.filter((row) => row.rows > 0 && !row.passed).map((row) => row.symbol),
  );
  const groups = new Map();
  for (const row of ov.series.filter((s) => s.market === "spot")) {
    const list = groups.get(row.group) ?? [];
    list.push(row.symbol);
    groups.set(row.group, list);
  }
  $("#symbols").innerHTML = [...groups.entries()]
    .map(([group, names]) => {
      const items = names
        .map((name) => {
          const flag = missing.has(name) ? "–" : failed.has(name) ? "!" : "";
          const tone = missing.has(name) ? "none" : failed.has(name) ? "bad" : "";
          return (
            `<button class="sym" data-symbol="${name}" aria-current="${name === state.symbol}">` +
            `<span>${name}</span><span class="flag ${tone}">${flag}</span></button>`
          );
        })
        .join("");
      return `<div class="group-label">${group}</div>${items}`;
    })
    .join("");
  const missingCount = missing.size;
  const failedCount = failed.size;
  const notes = [
    missingCount ? `${missingCount} without data` : "",
    failedCount ? `${failedCount} failed` : "",
  ].filter(Boolean).join(" · ");
  $("#rail-foot").textContent = `${ov.universe_size} symbols · ${ov.venues.primary.toUpperCase()}${notes ? ` · ${notes}` : ""}`;
}

function filteredCoverageRows() {
  const query = state.coverageFilter;
  if (!query) return state.coverageRows;
  return state.coverageRows.filter((row) =>
    `${row.symbol} ${row.market}`.toLowerCase().includes(query));
}

function renderCoverageRows() {
  const all = state.coverageRows;
  const rows = filteredCoverageRows();
  // The first .table-scroll on the page belongs to the walk-forward panel;
  // saving that one reset this table to the top on every refresh.
  const scroller = $("#coverage-table-scroll");
  const scroll = scroller.scrollTop;
  $("#coverage tbody").innerHTML = rows.map((row) => row.rowHtml).join("");
  scroller.scrollTop = scroll;

  const noCandles = all.length > 0 && all.every((row) => !row.rows);
  const empty = noCandles || rows.length === 0;
  scroller.hidden = empty;
  const coverageEmpty = $("#coverage-empty");
  coverageEmpty.hidden = !empty;
  coverageEmpty.textContent = noCandles
    ? "No candles in the lake yet. Run pares backfill to load a range."
    : "No series match this filter.";
  $("#coverage-panel").classList.toggle("is-empty", empty);
  $("#coverage-count").textContent = all.length
    ? `${rows.length} of ${all.length} series`
    : "";
  $("#coverage-export").disabled = rows.length === 0;
}

function coverageCsv(rows) {
  const cell = (value) => `"${String(value ?? "").replace(/"/g, '""')}"`;
  const header = ["series", "candles", "coverage_pct", "gaps", "funding", "last_candle", "status"];
  const body = rows.map((row) => [
    `${row.symbol} · ${row.market}`,
    row.rows || 0,
    row.coverage === null ? "" : (row.coverage * 100).toFixed(1),
    row.gaps === null ? "" : row.gaps,
    row.funding,
    row.last,
    row.status,
  ]);
  return [header, ...body].map((line) => line.map(cell).join(",")).join("\n") + "\n";
}

function downloadCoverageCsv() {
  const rows = filteredCoverageRows();
  if (!rows.length) return;
  const blob = new Blob([coverageCsv(rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "pares-lake-coverage.csv";
  link.click();
  // The click reads the blob before this turn ends; revoking in the same tick
  // cancels the download in Chromium.
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

function renderTable(ov) {
  const funding = new Map(ov.funding.map((f) => [f.symbol, f]));
  const newest = ov.series.reduce(
    (max, row) => Math.max(max, Number(row.last_ts) || 0),
    0,
  );
  state.coverageRows = [...ov.series]
    .sort((a, b) => a.symbol.localeCompare(b.symbol) || a.market.localeCompare(b.market))
    .map((row) => {
      const fund = row.market === "perp" ? funding.get(row.symbol) : null;
      // A bare row count hides a funding series with holes. Keep the count and
      // add the share of settlements present when the gate measured it.
      const fundCoverage = fund && Number.isFinite(fund.coverage) ? fund.coverage : null;
      const fundMissing = fund?.missing || 0;
      const fundTag = fundCoverage !== null && fundCoverage < 1
        ? ` · <span class="tag late" title="${int.format(fundMissing)} settlement${fundMissing === 1 ? "" : "s"} missing">${Math.round(fundCoverage * 100)}%</span>`
        : "";
      const fundingCell = fund
        ? `${int.format(fund.rows)} · ${fund.interval_h} h${fundTag}`
        : `<span class="muted">—</span>`;
      // A symbol that stopped updating while the rest moved on is not visible
      // from a lone date. Name how far behind the newest candle it is.
      const behind = row.rows && newest && row.last_ts
        ? Math.round((newest - row.last_ts) / 86_400_000)
        : 0;
      const dateCell = row.rows
        ? fmtDay(row.last_ts) +
          (behind >= 2
            ? ` <span class="tag late" title="Last candle is ${behind} days behind the newest symbol">${behind} d behind</span>`
            : "")
        : "—";
      const behindText = behind >= 2 ? ` · ${behind} d behind` : "";
      let status;
      let statusText;
      if (row.rows === 0) {
        status = '<span class="tag muted">no data</span>';
        statusText = "no data";
      } else if (row.passed) {
        status = '<span class="tag ok">pass</span>';
        statusText = "pass";
      } else {
        status = `<span class="tag bad" title="${(row.failures || []).join("; ")}">fail</span>`;
        statusText = "fail";
      }
      const fundingText = fund
        ? `${int.format(fund.rows)} · ${fund.interval_h} h${fundCoverage !== null && fundCoverage < 1 ? ` · ${Math.round(fundCoverage * 100)}%` : ""}`
        : "";
      return {
        symbol: row.symbol,
        market: row.market,
        rows: row.rows,
        coverage: row.rows ? row.coverage : null,
        gaps: row.rows ? row.max_gap_bars : null,
        funding: fundingText,
        last: row.rows ? fmtDay(row.last_ts) + behindText : "",
        status: statusText,
        rowHtml:
          `<tr><td>${row.symbol} · ${row.market}</td>` +
          `<td class="num">${row.rows ? int.format(row.rows) : "—"}</td>` +
          `<td class="num">${row.rows ? fmtPct(row.coverage) : "—"}</td>` +
          `<td class="num">${row.rows ? row.max_gap_bars : "—"}</td>` +
          `<td class="num">${fundingCell}</td>` +
          `<td>${dateCell}</td>` +
          `<td>${status}</td></tr>`,
      };
    });
  // The table is painted from the row objects so the filter and the CSV use
  // the same rows the screen shows.
  renderCoverageRows();

  const quality = ov.quality;
  const asOf = quality?.generated_at ? quality.generated_at.slice(0, 10) : null;
  const sources = {
    report: asOf ? `from the quality gate on ${asOf}` : "from the quality gate",
    live: "recomputed from the lake",
    mixed: "mixed: report and lake",
  };
  const reportAge = quality?.generated_at ? ageLabel(quality.generated_at) : "";
  $("#coverage-sub").textContent =
    `${ov.series.length} series · 1 h · ${sources[ov.series_source] ?? sources.live}` +
    (reportAge ? ` · report ${reportAge}` : "");

  const chip = $("#quality-chip");
  if (!quality) {
    chip.textContent = "no report";
    chip.className = "chip";
  } else {
    chip.textContent = quality.passed
      ? `quality ok · ${quality.checks} checks`
      : `quality fail · ${quality.failed}`;
    chip.className = `chip ${quality.passed ? "ok" : "bad"}`;
  }
}

let screenRequest = 0;
async function loadScreen(showLoading = false) {
  const request = ++screenRequest;
  if (showLoading) screenView.setLoading();
  try {
    const query = state.screenWindow
      ? `?window=${encodeURIComponent(state.screenWindow)}`
      : "";
    const payload = await getJSON(`/api/screen${query}`);
    if (request !== screenRequest) return;
    state.screenWindow = screenView.render(payload);
    focusView.paint({ symbol: state.symbol, payload });
    $("#focus-chip").textContent = payload.report ? "saved screen" : "no report";
    $("#focus-chip").className = payload.report ? "chip ok" : "chip";
    health.screen = {
      available: Boolean(payload.report),
      shortlist: Number(payload.report?.stages?.passed || 0),
      savedAt: payload.saved_at || null,
    };
    paintHealth();
  } catch (error) {
    if (request !== screenRequest) return;
    // A saved report can disappear between refreshes. Fall back to the latest
    // one instead of leaving the selector stuck on a dead id.
    if (state.screenWindow && error.status === 404) {
      state.screenWindow = null;
      return loadScreen(showLoading);
    }
    console.warn("screen unavailable", error);
    screenView.showError("Could not read the screening report.");
    focusView.showError("The rest of the dashboard still works.");
    $("#focus-chip").textContent = "no data";
    $("#focus-chip").className = "chip bad";
    health.screen = "error";
    paintHealth();
  }
}

/* ---------- saved reports ---------- */

function renderReports(payload) {
  const summary = payload.summary || {};
  const rows = Array.isArray(payload.reports) ? payload.reports : [];
  const available = payload.available !== false;
  const checked = payload.generated_at ? checkedLabel(payload.generated_at) : "";
  if (available) {
    reportsView.chip.textContent =
      `${summary.verified} verified | ${summary.missing} missing | ` +
      `${summary.mismatched} mismatched | ${summary.absent} absent`;
    reportsView.chip.className =
      "chip " + (summary.missing || summary.mismatched ? "bad" : "ok");
    reportsView.sub.textContent =
      `${summary.reports} saved report(s), ${summary.with_provenance} declare provenance` +
      (payload.truncated ? `, showing ${rows.length}` : "") +
      (checked ? ` · ${checked}` : "");
  } else {
    reportsView.chip.textContent = "not available";
    reportsView.chip.className = "chip";
    reportsView.sub.textContent = "Manifest status, from the inventory";
  }
  reportsView.hint.textContent = available ? payload.hint || "" : "";
  reportsView.hint.hidden = !reportsView.hint.textContent;
  reportsView.empty.textContent = available
    ? rows.length
      ? ""
      : "No saved reports yet."
    : (() => {
        const reason = payload.reason || "The reports directory is missing";
        const sentence = reason.charAt(0).toUpperCase() + reason.slice(1);
        return /[.!?]$/.test(sentence) ? sentence : `${sentence}.`;
      })();
  reportsView.empty.hidden = available && rows.length > 0;
  reportsView.scroll.hidden = rows.length === 0;
  $("#reports-panel").classList.toggle("is-empty", rows.length === 0);
  // A refresh must not jump the list to the top while the user reads it.
  const scroll = reportsView.scroll.scrollTop;
  reportsView.rows.replaceChildren();
  for (const row of rows) {
    const tr = document.createElement("tr");
    const report = document.createElement("td");
    report.textContent = row.report;
    const kind = document.createElement("td");
    kind.textContent = row.kind;
    const trials = document.createElement("td");
    trials.className = "num";
    trials.textContent = int.format(row.trials || 0);
    const provenance = document.createElement("td");
    provenance.textContent = row.provenance ? "recorded" : "missing";
    const manifest = document.createElement("td");
    const tag = document.createElement("span");
    tag.className = `tag ${row.tone || "bad"}`;
    tag.textContent = row.label || "manifest mismatch";
    if (row.error) manifest.title = row.error;
    manifest.append(tag);
    const age = document.createElement("td");
    age.className = "num";
    age.textContent = row.age || "unknown";
    tr.title = row.modified_at
      ? `Evidence file last modified ${row.modified_at}`
      : "Evidence file age unknown";
    tr.append(report, kind, trials, provenance, manifest, age);
    reportsView.rows.append(tr);
  }
  reportsView.scroll.scrollTop = scroll;
}

async function loadReports() {
  try {
    renderReports(await getJSON("/api/reports"));
  } catch (error) {
    console.warn("reports unavailable", error);
  }
}

let symbolRequest = 0;
async function loadSymbol() {
  const request = ++symbolRequest;
  const { symbol, market, days } = state;
  $("#chart-title").textContent = `${symbol} · ${market}`;

  let series, funding, basis;
  try {
    [series, funding, basis] = await Promise.all([
      getJSON(`/api/series/${symbol}?market=${market}&days=${days}`),
      getJSON(`/api/funding/${symbol}?days=${Math.min(days, 180)}`),
      getJSON(`/api/basis/${symbol}?days=${days}`),
    ]);
  } catch (error) {
    // A slower reply for the symbol the user already left must not surface
    // as an error on the new chart.
    if (request === symbolRequest) throw error;
    return;
  }
  if (request !== symbolRequest) return;

  const hasPrice = series.t.length > 0;
  mount("price", hasPrice, [series.t, series.c]);
  $("#chart-sub").textContent = hasPrice
    ? `1 h close in UTC · ${fmtPrice(series.c[series.c.length - 1])} USD · ${days} days`
    : "No 1-hour candles in range";
  coverageView.paint({ symbol, market, t: series.t, days, now: Date.now() });

  const hasFunding = funding.t.length > 0;
  mount("funding", hasFunding, [funding.t, funding.rate]);
  $("#funding-sub").textContent = hasFunding
    ? `OKX · latest ${funding.rate[funding.rate.length - 1].toFixed(4)}% · ${funding.t.length} settlements`
    : "OKX · no settlements in range";

  const hasBasis = basis.available && basis.t.length > 0;
  mount("basis", hasBasis, [basis.t, basis.bps]);
  if (hasBasis) {
    const absc = basis.bps.map(Math.abs).sort((a, b) => a - b);
    $("#basis-sub").textContent =
      `|${basis.venue.toUpperCase()}−${basis.reference.toUpperCase()}| ` +
      `median ${quantile(absc, 0.5).toFixed(1)} bp · p95 ${quantile(absc, 0.95).toFixed(1)} bp`;
  } else {
    $("#basis-sub").textContent = `${basis.reference.toUpperCase()} does not cover this symbol`;
  }
}

async function loadWalkforward() {
  try {
    const payload = await getJSON("/api/walkforward");
    window.ParesWalkforward.paint(document, payload, money);
    const windows = Array.isArray(payload.windows) ? payload.windows : [];
    let latestOos = null;
    for (let i = windows.length - 1; i >= 0; i -= 1) {
      if (windows[i]?.oos_end) {
        latestOos = windows[i].oos_end;
        break;
      }
    }
    health.walkforward = { available: Boolean(payload.available), windows: windows.length, latestOos };
    paintHealth();
  } catch (error) {
    $("#walkforward-empty").hidden = false;
    $("#walkforward-empty").textContent = "Walk-forward data is unavailable. The rest of the dashboard still works.";
    $("#walkforward-chip").textContent = "unavailable";
    health.walkforward = "error";
    paintHealth();
  }
}

async function loadGraph(showLoading = false) {
  if (showLoading) $("#graph-chip").textContent = "computing…";
  try {
    const graph = await getJSON(`/api/graph?days=${state.days}`);
    const empty = !graph.edges || graph.edges.length === 0;
    $("#graph-panel").classList.toggle("is-empty", empty);
    graphView.setData(graph);
    if (empty) {
      $("#graph-top").innerHTML = '<li class="empty">No pairs above the correlation threshold in this window.</li>';
      $("#graph-chip").textContent = "no pairs";
    }
  } catch (error) {
    // The graph is informational: a failure must not blank the dashboard.
    console.warn("graph unavailable", error);
    $("#graph-panel").classList.add("is-empty");
    $("#graph-top").innerHTML = '<li class="empty">Correlation data is unavailable. The rest of the dashboard still works.</li>';
    $("#graph-chip").textContent = "unavailable";
  }
}

function applyFilter() {
  const query = $("#filter").value.trim().toUpperCase();
  let group = null;
  const groups = [];
  for (const el of $("#symbols").children) {
    if (el.classList.contains("group-label")) {
      group = { label: el, shown: 0 };
      groups.push(group);
      continue;
    }
    const visible = query.length === 0 || el.dataset.symbol.includes(query);
    el.hidden = !visible;
    if (visible && group) group.shown += 1;
  }
  for (const entry of groups) entry.label.hidden = entry.shown === 0;
}

/* ---------- mesh ---------- */

function drawMesh() {
  const canvas = $("#mesh");
  const ctx = canvas.getContext("2d");
  const nodes = [
    [8, 28], [30, 12], [34, 32], [56, 8], [60, 24], [64, 36],
    [86, 16], [90, 30], [110, 10], [116, 26], [126, 36],
  ];
  const edges = [[0, 1], [0, 2], [1, 3], [1, 4], [2, 4], [2, 5], [3, 6], [4, 6], [4, 7], [5, 7], [6, 8], [6, 9], [7, 9], [7, 10], [8, 9], [9, 10]];
  const flows = [
    { edge: [2, 4], offset: 0.0 },
    { edge: [6, 9], offset: 0.45 },
    { edge: [0, 2], offset: 0.7 },
  ];

  // A static header drawing. The old loop repainted 16 lines and 3 dots at
  // 60 fps while the user was reading a paper-only report.
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.lineWidth = 1;
  for (const [a, b] of edges) {
    const pulse = 0.18 + 0.10 * Math.sin(a);
    ctx.strokeStyle = `rgba(46,91,79,${pulse.toFixed(3)})`;
    ctx.beginPath();
    ctx.moveTo(nodes[a][0], nodes[a][1]);
    ctx.lineTo(nodes[b][0], nodes[b][1]);
    ctx.stroke();
  }
  for (const flow of flows) {
    const [from, to] = flow.edge;
    const phase = flow.offset;
    const x = nodes[from][0] + (nodes[to][0] - nodes[from][0]) * phase;
    const y = nodes[from][1] + (nodes[to][1] - nodes[from][1]) * phase;
    ctx.fillStyle = "rgba(29,27,22,0.65)";
    ctx.beginPath();
    ctx.arc(x, y, 1.2, 0, Math.PI * 2);
    ctx.fill();
  }
  for (let i = 0; i < nodes.length; i += 1) {
    const glow = 0.55 + 0.25 * Math.sin(i * 0.9);
    ctx.fillStyle = `rgba(29,27,22,${glow.toFixed(3)})`;
    ctx.beginPath();
    ctx.arc(nodes[i][0], nodes[i][1], 1.5, 0, Math.PI * 2);
    ctx.fill();
  }
}

/* ---------- clock ---------- */

function tickClock() {
  $("#clock").textContent = new Date().toISOString().slice(0, 16).replace("T", " ") + " UTC";
  if (dataError) return;
  const last = state.overview?.last_bar_ts;
  if (!last) {
    $("#status").className = "status";
    $("#status-text").textContent = "no data";
    return;
  }
  const stale = (Date.now() - last) / 3_600_000 > 3;
  $("#status").className = `status ${stale ? "" : "ok"}`;
  $("#status-text").textContent = stale ? "stale data" : "up to date";
}

/* ---------- events ---------- */

$("#symbols").addEventListener("click", (event) => {
  const button = event.target.closest(".sym");
  if (!button) return;
  state.symbol = button.dataset.symbol;
  for (const el of document.querySelectorAll(".sym")) {
    el.setAttribute("aria-current", String(el === button));
  }
  focusView.setSymbol(state.symbol);
  loadSymbol().catch(reportError);
});

$("#market-seg").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  state.market = button.dataset.market;
  for (const el of $("#market-seg").children) el.classList.toggle("on", el === button);
  loadSymbol().catch(reportError);
});

$("#range-seg").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  state.days = Number(button.dataset.days);
  for (const el of $("#range-seg").children) el.classList.toggle("on", el === button);
  Promise.all([loadSymbol(), loadGraph(true)]).catch(reportError);
});

$("#filter").addEventListener("input", applyFilter);
$("#coverage-filter").addEventListener("input", (event) => {
  state.coverageFilter = event.target.value.trim().toLowerCase();
  renderCoverageRows();
});
$("#coverage-export").addEventListener("click", downloadCoverageCsv);

$("#retry").addEventListener("click", () => {
  $("#error-banner").hidden = true;
  refresh().catch(reportError);
});

let retryTimer = null;
let dataError = false;

function reportError(error, fatal = false) {
  dataError = true;
  console.error(error);
  $("#status").className = "status bad";
  $("#status-text").textContent = "data error";
  $("#error-banner").hidden = false;
  if (fatal) document.body.classList.add("has-error");
  // A restart of the server should not leave the board dead for a full minute.
  clearTimeout(retryTimer);
  retryTimer = setTimeout(() => {
    refresh().catch(() => {});
  }, 15_000);
}

/* ---------- boot ---------- */

let refreshing = false;

async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    const overview = await getJSON("/api/overview");
    state.overview = overview;
    health.loading = false;
    health.quality = overview.quality;
    health.latestBar = overview.last_bar_ts;
    paintHealth();
    renderFacts(overview);
    renderSymbols(overview);
    applyFilter();
    renderTable(overview);
    tickClock();
    // These panels are independent. Load them together so a slow report
    // cannot hold back the chart or the graph.
    await Promise.all([
      loadSymbol(),
      loadScreen(),
      loadReports(),
      loadWalkforward(),
      loadGraph(),
    ]);
    dataError = false;
    $("#error-banner").hidden = true;
    document.body.classList.remove("has-error");
  } finally {
    refreshing = false;
  }
}

function doctorRow(term, value) {
  const dt = document.createElement("dt");
  const dd = document.createElement("dd");
  dt.textContent = term;
  if (value instanceof Node) dd.append(value);
  else dd.textContent = value;
  return [dt, dd];
}

function updateStatus() {
  const panel = $("#update-strip");
  const current = $("#update-current");
  const latest = $("#update-latest");
  const text = $("#update-text");
  const link = $("#update-link");
  const command = $("#update-command");
  const notes = $("#update-notes");
  const notesList = $("#update-notes-list");
  if (!panel || !current || !latest || !text || !link || !command) return null;
  return { panel, current, latest, text, link, command, notes, notesList };
}

// One or two short lines under the status: the release body when it has bullets,
// otherwise the running version's own CHANGELOG entry from the API.
function renderUpdateNotes(view, notes) {
  if (!view.notes || !view.notesList) return;
  const lines = Array.isArray(notes) ? notes.filter((line) => typeof line === "string" && line.trim()) : [];
  view.notesList.replaceChildren(...lines.slice(0, 2).map((line) => {
    const item = document.createElement("li");
    item.textContent = line;
    return item;
  }));
  view.notes.hidden = lines.length === 0;
}

function renderUpdate(status) {
  const view = updateStatus();
  if (!view) return;
  view.panel.hidden = false;
  view.current.textContent = status.current || "unknown";
  view.latest.textContent = status.latest || "not checked";
  renderUpdateNotes(view, status.notes);
  const checked = status.checked_at ? ` Checked ${status.checked_at}.` : "";
  if (status.update_available) {
    view.text.textContent = `${status.latest} is available. Update a source checkout with git pull, or open the release page for the Windows build.${checked}`;
    view.link.hidden = false;
    view.link.href = status.release_url || "https://github.com/ezurinho/pares/releases/latest";
    view.link.textContent = status.notes_url ? "Release notes" : "Open release page";
    view.command.hidden = false;
  } else if (status.latest) {
    view.text.textContent = `This version is current.${checked}`;
    view.link.hidden = true;
    view.command.hidden = true;
  } else {
    view.text.textContent = `Latest release not checked. The feed may be offline.${checked}`;
    view.link.hidden = true;
    view.command.hidden = true;
  }
}

async function loadUpdate(force = false) {
  try {
    renderUpdate(await getJSON(`/api/update${force ? "?force=1" : ""}`));
  } catch {
    // The update check is optional: a failed feed never blocks the dashboard.
  }
}

async function copyUpgradeCommand() {
  const button = $("#update-command");
  if (!button) return;
  try {
    await navigator.clipboard.writeText("git pull");
    button.textContent = "Copied git pull";
    setTimeout(() => { button.textContent = "Copy git pull"; }, 1600);
  } catch {
    button.textContent = "Copy failed";
  }
}

function renderDoctor(report) {
  const rows = $("#doctor-rows");
  rows.replaceChildren();
  const data = report.data || {};
  const paper = report.paper || { ok: true, mode: "paper", live_enabled: false };
  const update = report.update === "newer" ? report.update_text
    : report.update === "unknown" ? report.update_text : `Current. ${report.update_text}`;
  const missing = Array.isArray(report.missing) ? report.missing.join(" ") : "Unknown.";
  const error = report.last_error || {};
  const quality = data.quality === "passed"
    ? `Passed (${data.quality_checks || 0} checks).`
    : data.quality === "failed"
      ? `Failed (${data.quality_failed || 0} of ${data.quality_checks || 0} checks).`
      : "No quality report.";
  rows.append(...doctorRow("Installed", report.version || "Unknown"));
  rows.append(...doctorRow("Latest release", update));
  if (report.update_available && report.release_url) {
    const link = document.createElement("a");
    link.href = report.release_url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = "Open release page";
    rows.append(...doctorRow("Release notes", link));
    rows.append(...doctorRow("Upgrade", "git pull in a source checkout, or run the newer release."));
  }
  rows.append(...doctorRow(
    "Paper mode",
    paper.ok ? `On. live_enabled is ${paper.live_enabled}.` : "Off. Set live_enabled to false.",
  ));
  if (report.setup) {
    rows.append(...doctorRow(
      "Setup score",
      `${report.setup.score}/${report.setup.total}. ${report.setup.text}`,
    ));
  }
  rows.append(...doctorRow("Data quality", quality));
  const windows = Number(data.walkforward_windows || 0);
  const walkforward = data.walkforward
    ? `${windows} window${windows === 1 ? "" : "s"} · latest OOS ${data.latest_oos || "unknown"}`
    : "No saved study.";
  rows.append(...doctorRow("Walk-forward", walkforward));
  if (report.evidence) {
    rows.append(...doctorRow(
      "Evidence",
      `${report.evidence.label}. ${report.evidence.text || ""}`.trim(),
    ));
  }
  const screens = Number(data.screen_reports || 0);
  rows.append(...doctorRow("Saved screen", screens
    ? `${screens} saved · ${data.latest_screen || "latest"}`
    : "No saved screen report."));
  rows.append(...doctorRow("Latest candle", data.latest_bar
    ? data.latest_bar + (data.latest_bar_age ? " · " + data.latest_bar_age : "")
    : "Unknown."));
  rows.append(...doctorRow("Browser", report.browser_text || "Connected."));
  rows.append(...doctorRow("Account", "Not needed. This check reads saved data."));
  rows.append(...doctorRow("Missing data", missing));
  rows.append(...doctorRow("Next step", report.next_step || "Read the first missing item above."));
  rows.append(...doctorRow("Last error", `${error.message || "None."} ${error.cause || ""}`.trim()));
  $("#doctor-sub").textContent = `${data.symbols || 0} symbols · ${data.reports || 0} reports · ` +
    `quality ${data.quality || "missing"} · walk-forward ${data.walkforward ? "ready" : "missing"}` +
    (report.setup ? ` · setup ${report.setup.score}/${report.setup.total}` : "");
}

async function openDoctor(force = false) {
  const panel = $("#doctor-panel");
  const open = $("#doctor-open");
  panel.hidden = false;
  open.setAttribute("aria-expanded", "true");
  $("#doctor-rows").replaceChildren(...doctorRow("Status", "Reading saved data..."));
  $("#doctor-sub").textContent = "Reading saved data. No account needed.";
  $("#doctor-close").focus();
  try {
    renderDoctor(await getJSON(`/api/doctor${force ? "?force=1" : ""}`));
  } catch (error) {
    renderDoctor({
      version: "Unknown", update_text: "Could not read the latest release.", update: "unknown",
      browser_text: "This page is open in a browser.",
      missing: ["The dashboard API did not answer."],
      data: { symbols: 0, reports: 0, walkforward: false, walkforward_windows: 0, latest_oos: null, quality: "missing", latest_bar: null },
      next_step: "Start the local dashboard and press Check my setup again.",
      last_error: { message: "Setup check failed.", cause: error.message },
    });
  }
}

function closeDoctor() {
  $("#doctor-panel").hidden = true;
  $("#doctor-open").setAttribute("aria-expanded", "false");
  $("#doctor-open").focus();
}

const THEME_KEY = "pares:theme";

function storedTheme() {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === "light" || saved === "dark" ? saved : "dark";
  } catch (error) {
    return "dark";
  }
}

function applyTheme(theme, persist) {
  document.documentElement.dataset.theme = theme;
  const button = $("#theme-toggle");
  if (button) {
    button.textContent = theme;
    button.title = theme === "dark" ? "switch to light" : "switch to dark";
    button.setAttribute("aria-pressed", String(theme === "dark"));
  }
  if (!persist) return;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch (error) {
    // Storage is off: the theme still switches for this tab.
  }
}

function initTheme() {
  applyTheme(storedTheme(), false);
  const button = $("#theme-toggle");
  if (!button) return;
  button.addEventListener("click", () => {
    const current = document.documentElement.dataset.theme === "light" ? "light" : "dark";
    applyTheme(current === "dark" ? "light" : "dark", true);
  });
}

async function boot() {
  initTheme();
  drawMesh();
  paintHealth();
  focusView.setLoading(state.symbol);
  setInterval(tickClock, 1000);
  $("#doctor-open").addEventListener("click", openDoctor);
  $("#doctor-close").addEventListener("click", closeDoctor);
  $("#doctor-check").addEventListener("click", () => openDoctor(true));
  $("#update-check").addEventListener("click", () => loadUpdate(true));
  $("#update-command").addEventListener("click", copyUpgradeCommand);
  loadUpdate();
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !$("#doctor-panel").hidden) closeDoctor();
  });
  try {
    await refresh();
  } catch (error) {
    reportError(error, true);
  }
  setInterval(() => {
    if (!document.hidden) refresh().catch(reportError);
  }, REFRESH_MS);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refresh().catch(reportError);
  });
}

boot();
