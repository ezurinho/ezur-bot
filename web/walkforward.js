"use strict";

/*
 * The saved walk-forward study as one flat panel.
 *
 * Bars are the OOS net of each window. The line is the running total. The
 * panel never invents a window: an empty directory says how to create one.
 */
(() => {
  const AXIS = {
    stroke: "#a893c4",
    grid: { stroke: "rgba(203,178,232,0.07)", width: 1 },
    ticks: { stroke: "rgba(203,178,232,0.10)", width: 1 },
    font: "11px ui-monospace, monospace",
  };

  // A study painted as current may be months old: name the day it was written.
  function studyDay(iso) {
    const then = Date.parse(iso);
    return Number.isFinite(then) ? new Date(then).toISOString().slice(0, 10) : "";
  }

  function view(payload, limit) {
    const all = payload && payload.available ? payload.windows || [] : [];
    const keep = limit === "5" || limit === "10" ? Number(limit) : all.length;
    const rows = all.slice(Math.max(0, all.length - keep));
    let running = 0;
    let broken = false;
    const cumulative = rows.map((row) => {
      const value = toNumber(row.net_usd);
      // A missing net stops the line: adding it as zero made the running total
      // claim a result the report never measured.
      if (!Number.isFinite(value)) broken = true;
      if (broken) return null;
      running += value;
      return Math.round(running * 100) / 100;
    });
    // The chart must show a gap where the net is missing: Number(null) is 0,
    // and a zero bar claims a result the report never measured.
    const nets = rows.map((row) => {
      const value = toNumber(row.net_usd);
      return Number.isFinite(value) ? value : null;
    });
    const missingNets = nets.filter((value) => value === null).length;
    const net5 = rows.map((row) => {
      const value = toNumber(row.net_5x_usd);
      return Number.isFinite(value) ? value : null;
    });
    const net5Total = net5.every((value) => value !== null)
      ? Math.round(net5.reduce((sum, value) => sum + value, 0) * 100) / 100
      : null;
    return {
      hasData: rows.length > 0,
      rows,
      total: all.length,
      labels: rows.map((row) => Date.parse(`${row.oos_end}T00:00:00Z`) / 1000),
      nets,
      missingNets,
      net5,
      net5Total,
      cumulative,
      costs: Array.isArray(payload.cost_by_symbol) ? payload.cost_by_symbol : [],
      alerts: Array.isArray(payload.worst_window_alerts) ? payload.worst_window_alerts : [],
      kill: payload.kill || null,
      summary: payload.summary || {},
      reason: payload.reason || "No saved walk-forward report",
      source: payload.source || "",
      studyDay: studyDay(payload.generated_at),
    };
  }

  // A missing cell is missing, not zero: Number(null) is 0 and would draw a
  // fake zero and a fake pass.
  function toNumber(value) {
    if (value === null || value === undefined || value === "") return NaN;
    return Number(value);
  }

  function options() {
    const label = (u, splits) => {
      if (!Array.isArray(splits)) return "";
      return splits.map((value) => {
        const date = new Date(value * 1000);
        return `${date.getUTCMonth() + 1}/${String(date.getUTCDate()).padStart(2, "0")}`;
      });
    };
    return {
      height: 150,
      padding: [10, 8, 4, 8],
      legend: { show: true },
      scales: { x: { time: true } },
      axes: [AXIS, { ...AXIS, size: 58, label: "USD" }],
      series: [
        {},
        {
          label: "window net",
          stroke: "#74dcb8",
          fill: "rgba(116,220,184,0.22)",
          paths: () => null,
          points: { show: false },
          // One day in seconds: a 0.62 s bar is invisible at a daily scale.
          bars: { size: [0.62 * 86400, 8] },
        },
        {
          label: "running total",
          stroke: "#b9a2ff",
          width: 1.4,
          points: { show: true, size: 4 },
        },
        {
          label: "5x cost net",
          stroke: "#ffbf69",
          width: 1.2,
          points: { show: true, size: 3 },
        },
      ],
    };
  }

  function cell(value) {
    const raw = value === null || value === undefined ? "" : String(value);
    // A text cell that starts with =, +, -, @, tab or CR can run as a formula
    // in a spreadsheet. Numbers keep their sign; text gets a leading quote.
    const numeric = /^-?\d+(\.\d+)?$/.test(raw);
    const text = !numeric && /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
    return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  }

  function csv(rows) {
    const header = ["window", "IS", "OOS", "net", "net_5x", "PF", "trades"];
    const lines = (rows || []).map((row, i) => {
      const is = [row.is_start, row.is_end].filter(Boolean).join(" -> ");
      const oos = [row.oos_start, row.oos_end].filter(Boolean).join(" -> ");
      const netValue = toNumber(row.net_usd);
      const net = Number.isFinite(netValue) ? netValue.toFixed(2) : "";
      const pfValue = toNumber(row.pf);
      const pf = Number.isFinite(pfValue) ? pfValue.toFixed(3) : "";
      return [
        row.index === null || row.index === undefined ? i + 1 : Number(row.index) + 1,
        is,
        oos,
        net,
        Number.isFinite(toNumber(row.net_5x_usd)) ? toNumber(row.net_5x_usd).toFixed(2) : "",
        pf,
        row.trades === null || row.trades === undefined ? "" : row.trades,
      ].map(cell).join(",");
    });
    return [header.join(","), ...lines].join("\r\n") + "\r\n";
  }

  function download(rows) {
    const text = csv(rows);
    const end = rows && rows.length ? String(rows[rows.length - 1].oos_end || "report") : "empty";
    const count = rows && rows.length ? rows.length : 0;
    const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    // The shown window count keeps a 5-window export apart from a full one.
    link.download = `pares-walkforward-${end.replace(/[^0-9-]/g, "") || "report"}-${count}w.csv`;
    // A detached link and an immediate revoke can cancel the download.
    (document.body || document.documentElement).append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return text;
  }

  function paintTable(doc, data, money) {
    const wrap = doc.querySelector("#walkforward-table-scroll");
    const body = doc.querySelector("#walkforward-rows");
    if (!wrap || !body) return;
    wrap.hidden = !data.hasData;
    body.replaceChildren();
    body.dataset.rows = String(data.hasData ? data.rows.length : 0);
    if (!data.hasData) return;
    const cell = (text, cls) => {
      const td = doc.createElement("td");
      td.textContent = text;
      if (cls) td.className = cls;
      return td;
    };
    let number = 0;
    for (const row of data.rows) {
      number += 1;
      const tr = doc.createElement("tr");
      const label = row.index === null || row.index === undefined ? number : Number(row.index) + 1;
      const oos = [row.oos_start, row.oos_end].filter(Boolean).join(" -> ");
      const net = toNumber(row.net_usd);
      const net5Value = toNumber(row.net_5x_usd);
      const net5 = Number.isFinite(net5Value) ? net5Value : null;
      const pfValue = toNumber(row.pf);
      const pf = Number.isFinite(pfValue) ? pfValue.toFixed(3) : "—";
      // A row with no number is not a pass: an older or half-written report
      // must not claim a result it never measured.
      const result = row.killed
        ? "killed"
        : row.passed === false
          ? "fail"
          : Number.isFinite(net)
            ? (net < 0 ? "fail" : "pass")
            : "unknown";
      const netClass = Number.isFinite(net) ? (net < 0 ? "num neg" : "num pos") : "num";
      const net5Class = net5 === null ? "num" : net5 < 0 ? "num neg" : "num pos";
      tr.append(
        cell(String(label)),
        cell(oos || "—"),
        cell(Number.isFinite(net) ? money.format(net) : "—", netClass),
        cell(net5 === null ? "—" : money.format(net5), net5Class),
        cell(pf, "num"),
        cell(row.trades === null || row.trades === undefined ? "—" : String(row.trades), "num"),
        cell(result, result === "pass" ? "tag ok" : result === "fail" ? "tag bad" : "tag"),
      );
      body.append(tr);
    }
  }

  function paintCostTable(doc, data, money) {
    const wrap = doc.querySelector("#walkforward-cost-scroll");
    const body = doc.querySelector("#walkforward-cost-rows");
    if (!wrap || !body) return;
    const rows = data.costs || [];
    wrap.hidden = rows.length === 0;
    body.replaceChildren();
    body.dataset.rows = String(rows.length);
    const perLegRows = rows.map((row) => {
      const net = toNumber(row.net_usd);
      const legs = Number(row.legs);
      return { symbol: String(row.symbol || "—"), value: legs > 0 && Number.isFinite(net) ? net / legs : null };
    }).filter((row) => row.value !== null).sort((a, b) => b.value - a.value || a.symbol.localeCompare(b.symbol));
    const bestNode = doc.querySelector("#walkforward-cost-best");
    if (bestNode) {
      const best = perLegRows[0];
      bestNode.hidden = !best;
      bestNode.dataset.netLegBest = best ? best.value.toFixed(2) : "";
      bestNode.textContent = best ? `Best net/leg: ${best.symbol} ${money.format(best.value)}` : "";
    }
    const maxDd = Math.max(0, ...rows.map((row) => Number(row.drawdown_usd) || 0));
    const cell = (text, cls) => {
      const td = doc.createElement("td");
      td.textContent = text;
      if (cls) td.className = cls;
      return td;
    };
    for (const row of rows) {
      const tr = doc.createElement("tr");
      const cost = Number(row.cost_usd);
      const share = row.share === null || row.share === undefined ? null : Number(row.share);
      const shareCell = doc.createElement("td");
      shareCell.className = "share";
      const bar = doc.createElement("i");
      bar.className = "cost-share";
      const fill = doc.createElement("span");
      fill.style.width = share === null ? "0%" : `${Math.max(0, Math.min(100, share * 100)).toFixed(1)}%`;
      bar.append(fill);
      shareCell.append(bar, doc.createTextNode(share === null ? "—" : `${(share * 100).toFixed(1)}%`));
      const net = toNumber(row.net_usd);
      // A missing net is missing, not a pass: Number(null) is 0 and painted
      // green. The window table made this fix first; this table kept the lie.
      const netClass = Number.isFinite(net) ? (net < 0 ? "num neg" : "num pos") : "num";
      const legs = Number(row.legs);
      const perLeg = legs > 0 && Number.isFinite(net) ? net / legs : null;
      const streak = row.losing_streak === null || row.losing_streak === undefined
        ? null
        : Number(row.losing_streak);
      const streakCell = doc.createElement("td");
      streakCell.className = "num";
      streakCell.dataset.streak = streak === null || !Number.isFinite(streak) ? "" : String(streak);
      streakCell.textContent = streak === null || !Number.isFinite(streak) ? "—" : String(streak);
      const dd = Number(row.drawdown_usd);
      const ddPerLeg = legs > 0 && Number.isFinite(dd) ? dd / legs : null;
      const perLegCell = doc.createElement("td");
      perLegCell.className = "num";
      perLegCell.dataset.netLeg = perLeg === null ? "" : perLeg.toFixed(2);
      perLegCell.textContent = perLeg === null ? "—" : money.format(perLeg);
      const ddCell = doc.createElement("td");
      ddCell.className = "share";
      const ddBar = doc.createElement("i");
      ddBar.className = "cost-share dd-share";
      const ddFill = doc.createElement("span");
      ddFill.style.width = maxDd > 0 && Number.isFinite(dd)
        ? `${Math.max(0, Math.min(100, (dd / maxDd) * 100)).toFixed(1)}%`
        : "0%";
      ddBar.append(ddFill);
      ddCell.append(ddBar, doc.createTextNode(Number.isFinite(dd) ? money.format(dd) : "—"));
      const ddLegCell = doc.createElement("td");
      ddLegCell.className = "num";
      ddLegCell.dataset.ddLeg = ddPerLeg === null ? "" : ddPerLeg.toFixed(2);
      ddLegCell.textContent = ddPerLeg === null ? "—" : money.format(ddPerLeg);
              tr.append(
        cell(String(row.symbol || "—")),
        cell(String(row.legs === null || row.legs === undefined ? "—" : row.legs), "num"),
        streakCell,
        cell(money.format(Number(row.fees_usd) || 0), "num"),
        cell(money.format(Number(row.slippage_usd) || 0), "num"),
        cell(money.format(Number(row.funding_usd) || 0), "num"),
        cell(Number.isFinite(cost) ? money.format(cost) : "—", cost < 0 ? "num neg" : "num"),
        cell(Number.isFinite(net) ? money.format(net) : "—", netClass),
        perLegCell,
        ddCell,
        ddLegCell,
        shareCell,
      );
      body.append(tr);
    }
  }

  function paintEdgeTable(doc, data, money) {
    const wrap = doc.querySelector("#walkforward-edge-scroll");
    const body = doc.querySelector("#walkforward-edge-rows");
    if (!wrap || !body) return;
    const costs = data.costs || [];
    // Number(null) and Number("") are 0: a missing result used to rank as a
    // real break-even and could be named best or worst. Keep only measured.
    const ranked = costs
      .filter((row) => Number.isFinite(toNumber(row.net_usd)))
      .slice()
      .sort((a, b) => Number(b.net_usd) - Number(a.net_usd)
        || String(a.symbol || "").localeCompare(String(b.symbol || "")));
    const skipped = costs.length - ranked.length;
    const note = doc.querySelector("#walkforward-edge-note");
    if (note) {
      note.textContent = skipped
        ? `${skipped} symbol${skipped === 1 ? "" : "s"} not ranked: no net.`
        : "";
      note.hidden = skipped === 0;
    }
    const bestCount = Math.min(3, Math.ceil(ranked.length / 2));
    const worstCount = Math.min(3, ranked.length - bestCount);
    const picked = ranked.slice(0, bestCount).map((row) => ({ row, group: "Best" }))
      .concat(ranked.slice(ranked.length - worstCount).reverse()
        .map((row) => ({ row, group: "Worst" })));
    wrap.hidden = picked.length === 0;
    body.replaceChildren();
    body.dataset.rows = String(picked.length);
    const cell = (text, cls) => {
      const td = doc.createElement("td");
      td.textContent = text;
      if (cls) td.className = cls;
      return td;
    };
    for (const { row, group } of picked) {
      const tr = doc.createElement("tr");
      const net = Number(row.net_usd);
      const netClass = Number.isFinite(net) ? (net < 0 ? "num neg" : "num pos") : "num";
      const rate = row.win_rate === null || row.win_rate === undefined ? null : Number(row.win_rate);
      const worst = row.worst_trade_usd === null || row.worst_trade_usd === undefined
        ? null
        : Number(row.worst_trade_usd);
      tr.append(
        cell(group, `tag ${group.toLowerCase()}`),
        cell(String(row.symbol || "—")),
        cell(Number.isFinite(net) ? money.format(net) : "—", netClass),
        cell(rate === null || !Number.isFinite(rate) ? "—" : `${(rate * 100).toFixed(0)}%`, "num"),
        cell(String(row.legs === null || row.legs === undefined ? "—" : row.legs), "num"),
        cell(worst === null || !Number.isFinite(worst) ? "—" : money.format(worst), "num"),
      );
      body.append(tr);
    }
  }

  function paintWorstWindowAlerts(doc, data, money) {
    const box = doc.querySelector("#walkforward-alert");
    const body = doc.querySelector("#walkforward-alert-rows");
    const empty = doc.querySelector("#walkforward-alert-empty");
    const count = doc.querySelector("#walkforward-alert-count");
    if (!box || !body || !empty || !count) return;
    const alerts = data.alerts;
    box.hidden = !data.hasData;
    body.replaceChildren();
    box.dataset.alerts = String(alerts.length);
    empty.hidden = alerts.length > 0;
    const unknown = alerts.filter((alert) =>
      !Number.isFinite(toNumber(alert.net_usd)) ||
      !Number.isFinite(toNumber(alert.prior_worst_usd))).length;
    count.textContent = alerts.length
      ? `${alerts.length} symbol${alerts.length === 1 ? "" : "s"}` +
        (unknown ? ` · ${unknown} without figures` : "")
      : "none";
    for (const alert of alerts) {
      const li = doc.createElement("li");
      const symbol = String(alert.symbol || "—");
      const net = toNumber(alert.net_usd);
      const prior = toNumber(alert.prior_worst_usd);
      li.dataset.symbol = symbol;
      li.dataset.net = Number.isFinite(net) ? String(net) : "";
      li.dataset.prior = Number.isFinite(prior) ? String(prior) : "";
      // $0 is a measured break-even. A missing alert figure is unknown, the
      // same rule the window and cost tables already follow.
      li.textContent = `${symbol}: ${Number.isFinite(net) ? money.format(net) : "net unknown"} ` +
        `in window ${alert.window}, worse than ` +
        `${Number.isFinite(prior) ? money.format(prior) : "unknown"}.`;
      body.append(li);
    }
  }

  function paint(doc, payload, money) {
    const query = (selector) => doc.querySelector(selector);
    const panel = query("#walkforward-panel");
    const chip = query("#walkforward-chip");
    const sub = query("#walkforward-sub");
    const empty = query("#walkforward-empty");
    const target = query("#walkforward-chart");
    const limit = query("#walkforward-limit");
    const data = view(payload, limit ? limit.value : "all");
    if (limit) limit.onchange = () => paint(doc, payload, money);
    paintTable(doc, data, money);
    paintEdgeTable(doc, data, money);
    paintWorstWindowAlerts(doc, data, money);
    paintCostTable(doc, data, money);
    const exportBtn = query("#walkforward-export");
    if (exportBtn) {
      exportBtn.disabled = !data.hasData;
      exportBtn.onclick = data.hasData ? () => download(data.rows) : null;
      exportBtn.title = data.hasData
        ? `Download the ${data.rows.length} shown window${data.rows.length === 1 ? "" : "s"} as CSV`
        : "No windows to export";
    }

    empty.hidden = data.hasData;
    target.hidden = !data.hasData;
    panel.classList.toggle("is-empty", !data.hasData);
    if (!data.hasData) {
      chip.textContent = "no study";
      sub.textContent = data.reason;
      return data;
    }

    const spec = options();
    // uPlot expects the bar path helper on each bar series.
    spec.series[1].paths = window.uPlot.paths.bars({ size: [0.62 * 86400, 8] });
    const values = [data.labels, data.nets, data.cumulative, data.net5];
    if (!target._walkforwardChart) {
      target._walkforwardChart = new window.uPlot(spec, values, target);
    } else {
      target._walkforwardChart.setData(values);
    }
    if (target.clientWidth) {
      target._walkforwardChart.setSize({ width: target.clientWidth, height: 150 });
    }
    target.dataset.windows = String(data.rows.length);
    const lastTotal = data.cumulative[data.cumulative.length - 1];
    target.dataset.cumulative = lastTotal === null ? "" : String(lastTotal);
    target.dataset.net5 = data.net5Total === null ? "" : String(data.net5Total);
    target.dataset.series = String(spec.series.length);
    chip.textContent = `${data.summary.passed_windows || 0}/${data.summary.windows || data.rows.length} pass`
      + (data.total > data.rows.length ? ` · ${data.rows.length}/${data.total}` : "");
    const gate = data.kill && data.kill.passed === false
      ? ` · sample gate fail: ${(data.kill.reasons || []).join(", ") || "unknown"}`
      : "";
    sub.textContent =
      `OOS net ${money.format(data.summary.net_usd || 0)} · ` +
      (data.net5Total === null ? "5x cost: no bill · " : `5x cost ${money.format(data.net5Total)} · `) +
      `cost ${money.format(data.summary.cost_usd || 0)} · ` +
      `${data.summary.killed_windows || 0} killed · ${data.source}${gate}` +
      (data.studyDay ? ` · study ${data.studyDay}` : "") +
      (data.missingNets ? ` · ${data.missingNets} without net` : "");
    return data;
  }

  window.ParesWalkforward = { view, options, csv, download, paintTable, paintEdgeTable, paintWorstWindowAlerts, paintCostTable, paint };
})();
