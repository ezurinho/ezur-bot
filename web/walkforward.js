"use strict";

/*
 * The saved walk-forward study as one flat panel.
 *
 * Bars are the OOS net of each window. The line is the running total. The
 * panel never invents a window: an empty directory says how to create one.
 */
(() => {
  const AXIS = {
    stroke: "#6b6353",
    grid: { stroke: "rgba(29,27,22,0.09)", width: 1 },
    ticks: { stroke: "rgba(29,27,22,0.14)", width: 1 },
    font: "11px ui-monospace, monospace",
  };

  // A study painted as current may be months old: name the day it was written.
  function studyDay(iso) {
    const then = Date.parse(iso);
    return Number.isFinite(then) ? new Date(then).toISOString().slice(0, 10) : "";
  }

  function dayMs(value) {
    if (typeof value !== "string" || !value) return null;
    const ms = Date.parse(`${value.slice(0, 10)}T00:00:00Z`);
    return Number.isFinite(ms) ? ms : null;
  }

  function isoDay(ms) {
    return new Date(ms).toISOString().slice(0, 10);
  }

  function windowLabel(row, index) {
    return row.index === null || row.index === undefined ? index + 1 : Number(row.index) + 1;
  }

  function pct(value) {
    return Math.max(0, Math.min(100, value));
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
      // toNumber maps null, undefined and "" to NaN; a missing 5x figure must
      // stay missing instead of becoming a zero total.
      const value = toNumber(row.net_5x_usd);
      return Number.isFinite(value) ? value : null;
    });
    const net5Total = net5.every((value) => value !== null)
      ? Math.round(net5.reduce((sum, value) => sum + value, 0) * 100) / 100
      : null;
    const positive = rows.filter((row) => (Number(row.net_usd) || 0) > 0).length;
    const positivePct = rows.length ? Math.round((positive / rows.length) * 100) : 0;
    let losing = 0;
    let longestLoss = 0;
    let worst = null;
    rows.forEach((row, index) => {
      const net = Number(row.net_usd);
      if (Number.isFinite(net) && net < 0) {
        losing += 1;
        longestLoss = Math.max(longestLoss, losing);
      } else {
        losing = 0;
      }
      if (Number.isFinite(net) && (worst === null || net < worst.net)) {
        worst = {
          net,
          label: windowLabel(row, index),
          oosEnd: row.oos_end || "",
        };
      }
    });
    // The timeline uses the saved in-sample and out-of-sample dates. A window
    // with a missing or reversed date stays out of the drawing; it is counted
    // in the note instead of being placed on a guessed day.
    const timeline = [];
    let timelineStart = null;
    let timelineEnd = null;
    rows.forEach((row, index) => {
      const isStart = dayMs(row.is_start);
      const isEnd = dayMs(row.is_end);
      const oosStart = dayMs(row.oos_start);
      const oosEnd = dayMs(row.oos_end);
      if (isStart === null || isEnd === null || oosStart === null || oosEnd === null) return;
      if (isEnd < isStart || oosEnd < oosStart) return;
      const start = Math.min(isStart, oosStart);
      const end = Math.max(isEnd, oosEnd);
      timelineStart = timelineStart === null ? start : Math.min(timelineStart, start);
      timelineEnd = timelineEnd === null ? end : Math.max(timelineEnd, end);
      const net = Number(row.net_usd) || 0;
      timeline.push({
        label: windowLabel(row, index),
        isStart,
        isEnd,
        oosStart,
        oosEnd,
        net,
        tone: net > 0 ? "ok" : net < 0 ? "bad" : "flat",
      });
    });
    if (timeline.length && !(timelineEnd > timelineStart)) timeline.length = 0;
    if (timeline.length && timelineEnd > timelineStart) {
      const span = timelineEnd - timelineStart;
      for (const row of timeline) {
        row.isLeft = pct(((row.isStart - timelineStart) / span) * 100);
        row.isWidth = pct(((row.isEnd - row.isStart) / span) * 100);
        row.oosLeft = pct(((row.oosStart - timelineStart) / span) * 100);
        row.oosWidth = pct(((row.oosEnd - row.oosStart) / span) * 100);
        row.isText = `${isoDay(row.isStart)} to ${isoDay(row.isEnd)}`;
        row.oosText = `${isoDay(row.oosStart)} to ${isoDay(row.oosEnd)}`;
      }
    }
    // The stitched out-of-sample curve starts at zero. Its peak-to-trough
    // drop is the drawdown of the saved window sequence, not a new backtest.
    let peak = 0;
    let equity = 0;
    let drawdown = 0;
    let drawdownWindow = null;
    rows.forEach((row, index) => {
      equity += Number(row.net_usd) || 0;
      if (equity > peak) peak = equity;
      const drop = peak - equity;
      if (drop > drawdown + 1e-9) {
        drawdown = drop;
        drawdownWindow = windowLabel(row, index);
      }
    });
    drawdown = Math.round(drawdown * 100) / 100;
    const gross = rows.map((row) => {
      const raw = row.gross_usd;
      if (raw === null || raw === undefined || raw === "") return null;
      const value = Number(raw);
      return Number.isFinite(value) ? value : null;
    });
    const cost = rows.map((row) => {
      const raw = row.cost_usd;
      if (raw === null || raw === undefined || raw === "") return null;
      const value = Number(raw);
      return Number.isFinite(value) ? value : null;
    });
    const hurdleRows = [];
    rows.forEach((row, index) => {
      const grossValue = gross[index];
      const costValue = cost[index];
      if (grossValue === null || costValue === null) return;
      const positive = grossValue > 0;
      const netValue = Number(row.net_usd) || 0;
      hurdleRows.push({
        label: row.index === null || row.index === undefined ? index + 1 : Number(row.index) + 1,
        gross: grossValue,
        cost: costValue,
        net: netValue,
        positive,
        noEdge: !positive,
        cleared: positive && netValue > 0,
        costPct: positive ? costValue / grossValue : null,
      });
    });
    const hurdlePositive = hurdleRows.filter((row) => row.positive);
    const hurdleGross = hurdlePositive.reduce((sum, row) => sum + row.gross, 0);
    const hurdleCost = hurdlePositive.reduce((sum, row) => sum + row.cost, 0);
    const cost5Rows = [];
    rows.forEach((row, index) => {
      const raw = row.net_5x_usd;
      if (raw === null || raw === undefined || raw === "") return;
      const value = Number(raw);
      if (!Number.isFinite(value)) return;
      cost5Rows.push({
        net: value,
        label: row.index === null || row.index === undefined ? index + 1 : Number(row.index) + 1,
      });
    });
    return {
      hasData: rows.length > 0,
      rows,
      total: all.length,
      labels: rows.map((row) => Date.parse(`${row.oos_end}T00:00:00Z`) / 1000),
      nets,
      missingNets,
      net5,
      net5Total,
      gross,
      cost,
      hurdleRows,
      hurdleKnown: hurdleRows.length,
      hurdlePositive: hurdlePositive.length,
      hurdleCleared: hurdleRows.filter((row) => row.cleared).length,
      hurdleHurdle: hurdleRows.filter((row) => row.positive && !row.cleared).length,
      hurdleNoEdge: hurdleRows.filter((row) => row.noEdge).length,
      hurdleCostPct: hurdleGross > 0 ? hurdleCost / hurdleGross : null,
      positive,
      positivePct,
      longestLoss,
      worst,
      cost5Rows,
      cost5Known: cost5Rows.length,
      cost5Pass: cost5Rows.filter((row) => row.net > 0).length,
      cost5Worst: cost5Rows.length
        ? cost5Rows.reduce((low, row) => (row.net < low.net ? row : low), cost5Rows[0])
        : null,
      cumulative,
      timeline,
      timelineSkipped: rows.length - timeline.length,
      timelineStart: timelineStart === null ? null : isoDay(timelineStart),
      timelineEnd: timelineEnd === null ? null : isoDay(timelineEnd),
      drawdown,
      drawdownWindow,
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
      // The static legend above the chart is labelled text, not a hover table.
      legend: { show: false },
      scales: { x: { time: true } },
      axes: [AXIS, { ...AXIS, size: 58, label: "USD" }],
      series: [
        {},
        {
          label: "window net",
          stroke: "#2f6b4f",
          fill: "rgba(47,107,79,0.20)",
          paths: () => null,
          points: { show: false },
          // One day in seconds: a 0.62 s bar is invisible at a daily scale.
          bars: { size: [0.62 * 86400, 8] },
        },
        {
          label: "running total",
          stroke: "#1d1b16",
          width: 1.4,
          points: { show: true, size: 4 },
        },
        {
          label: "5x cost net",
          stroke: "#8a5f1a",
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

  // One first read above the charts. The rule is a plain majority: more than
  // half of the saved windows must end positive at 1× cost, and more than half
  // of the windows with a 5× bill must survive it. Fewer than five windows is
  // named as a thin sample, not scored.
  function verdict(data) {
    const n = data.rows.length;
    const positive = data.positive;
    const known = data.cost5Known;
    const pass = data.cost5Pass;
    if (!data.hasData) {
      return {
        state: "none", label: "no study", count: "—", facts: "No saved windows.",
        note: "Run pares walkforward --save to read the saved windows.",
      };
    }
    const facts = `${positive} of ${n} positive` +
      (known ? ` · ${pass} of ${known} clear 5× cost` : " · no 5× cost bill");
    if (n < 5) {
      return {
        state: "thin", label: "thin sample", count: `${positive}/${n}`, facts,
        note: `Only ${n} saved window${n === 1 ? "" : "s"}. Read the table before you trust the sign.`,
      };
    }
    if (positive * 2 <= n) {
      return {
        state: "no-edge", label: "no edge", count: `${positive}/${n}`, facts,
        note: `${n - positive} of ${n} windows end at or below zero at 1× cost.`,
      };
    }
    if (!known) {
      return {
        state: "unknown", label: "cost unknown", count: `${positive}/${n}`, facts,
        note: "Most windows win at 1× cost. No saved window carries a 5× cost bill.",
      };
    }
    if (pass * 2 <= known) {
      return {
        state: "fragile", label: "cost fragile", count: `${positive}/${n}`, facts,
        note: `Most windows win at 1× cost, but ${known - pass} of ${known} fail at 5× cost.`,
      };
    }
    return {
      state: "holds", label: "evidence holds", count: `${positive}/${n}`, facts,
      note: "Most windows stay positive at 1× and 5× cost.",
    };
  }

  function paintVerdict(doc, data) {
    const box = doc.querySelector("#walkforward-verdict");
    const count = doc.querySelector("#walkforward-verdict-count");
    const state = doc.querySelector("#walkforward-verdict-state");
    const facts = doc.querySelector("#walkforward-verdict-facts");
    const note = doc.querySelector("#walkforward-verdict-note");
    if (!box || !count || !state || !facts || !note) return;
    const view = verdict(data);
    box.dataset.state = view.state;
    box.dataset.positive = String(data.positive);
    box.dataset.windows = String(data.rows.length);
    count.textContent = view.count;
    state.textContent = view.label;
    facts.textContent = view.facts;
    note.textContent = view.note;
    box.setAttribute("aria-label", `Evidence: ${view.label}. ${view.facts}. ${view.note}`);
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

  function paintTimeline(doc, data, money) {
    const box = doc.querySelector("#walkforward-timeline");
    const label = doc.querySelector("#walkforward-timeline-label");
    const rowsBox = doc.querySelector("#walkforward-timeline-rows");
    const note = doc.querySelector("#walkforward-timeline-note");
    if (!box || !label || !rowsBox || !note) return;
    const rows = data.timeline || [];
    box.hidden = !data.hasData || rows.length === 0;
    box.dataset.rows = String(rows.length);
    box.dataset.skipped = String(data.timelineSkipped || 0);
    box.dataset.start = data.timelineStart || "";
    box.dataset.end = data.timelineEnd || "";
    rowsBox.replaceChildren();
    if (!rows.length) {
      label.textContent = "—";
      note.textContent = data.hasData
        ? "No window has a complete in-sample and out-of-sample date pair."
        : "";
      return;
    }
    label.textContent = `${rows.length} window${rows.length === 1 ? "" : "s"} · ` +
      `${data.timelineStart} → ${data.timelineEnd}`;
    for (const row of rows) {
      const li = doc.createElement("li");
      li.className = "wf-timeline-row";
      li.dataset.window = String(row.label);
      li.dataset.isStart = isoDay(row.isStart);
      li.dataset.oosEnd = isoDay(row.oosEnd);
      li.dataset.net = String(row.net);
      li.dataset.tone = row.tone;
      li.setAttribute(
        "aria-label",
        `Window ${row.label}. In sample ${row.isText}. Out of sample ${row.oosText}. ` +
        `Net ${money.format(row.net)}, ${row.tone === "ok" ? "positive" : row.tone === "bad" ? "negative" : "flat"}.`,
      );
      const name = doc.createElement("b");
      name.textContent = `w${row.label}`;
      const track = doc.createElement("span");
      track.className = "wf-timeline-track";
      track.setAttribute("aria-hidden", "true");
      const isBar = doc.createElement("i");
      isBar.className = "wf-timeline-is";
      isBar.style.left = `${row.isLeft.toFixed(3)}%`;
      isBar.style.width = `${Math.max(0.6, row.isWidth).toFixed(3)}%`;
      const oosBar = doc.createElement("i");
      oosBar.className = `wf-timeline-oos ${row.tone}`;
      oosBar.style.left = `${row.oosLeft.toFixed(3)}%`;
      oosBar.style.width = `${Math.max(0.6, row.oosWidth).toFixed(3)}%`;
      track.append(isBar, oosBar);
      const value = doc.createElement("span");
      value.className = "wf-timeline-value";
      value.textContent = money.format(row.net);
      li.append(name, track, value);
      rowsBox.append(li);
    }
    note.textContent = data.timelineSkipped
      ? `${data.timelineSkipped} window${data.timelineSkipped === 1 ? "" : "s"} ` +
        `without a complete date pair ${data.timelineSkipped === 1 ? "stays" : "stay"} out of the timeline.`
      : "Each row is a saved window. The muted span is in-sample; the solid span is out-of-sample.";
  }

  function paintSummary(doc, data, money) {
    const node = doc.querySelector("#walkforward-summary");
    if (!node) return;
    node.dataset.windows = String(data.rows.length);
    node.dataset.drawdown = String(data.drawdown);
    if (!data.hasData) {
      node.textContent = "No saved walk-forward study. Run pares walkforward --save to chart the out-of-sample windows.";
      return;
    }
    const first = data.rows[0];
    const last = data.rows[data.rows.length - 1];
    const start = first.oos_start || data.timelineStart || "unknown";
    const end = last.oos_end || data.timelineEnd || "unknown";
    const total = data.cumulative[data.cumulative.length - 1];
    const cost5 = data.net5Total === null
      ? ""
      : `, ${money.format(data.net5Total)} at 5× cost`;
    const drop = data.drawdownWindow
      ? `Max OOS drawdown ${money.format(data.drawdown)} after window ${data.drawdownWindow}.`
      : "No out-of-sample drawdown in this sequence.";
    node.textContent = `${data.rows.length} out-of-sample windows from ${start} to ${end}. ` +
      `Net ${money.format(total)} at 1× cost${cost5}. ` +
      `${data.positive} of ${data.rows.length} windows positive. ${drop} ` +
      "Chart bars sit at each window's out-of-sample end.";
  }

  function paintWindowStreak(doc, data, money) {
    const box = doc.querySelector("#walkforward-streak");
    const run = doc.querySelector("#walkforward-streak-label");
    const worst = doc.querySelector("#walkforward-worst-label");
    const draw = doc.querySelector("#walkforward-drawdown-label");
    if (!box || !run || !worst) return;
    box.hidden = !data.hasData;
    box.dataset.longest = String(data.longestLoss);
    box.dataset.worst = data.worst ? String(data.worst.net) : "";
    box.dataset.drawdown = String(data.drawdown);
    if (!data.hasData) {
      run.textContent = "—";
      worst.textContent = "—";
      if (draw) draw.textContent = "—";
      return;
    }
    run.textContent = `${data.longestLoss} window${data.longestLoss === 1 ? "" : "s"}`;
    worst.textContent = data.worst
      ? `${money.format(data.worst.net)} · w${data.worst.label}`
      : "—";
    if (draw) {
      draw.textContent = data.drawdownWindow
        ? `${money.format(data.drawdown)} · w${data.drawdownWindow}`
        : money.format(0);
    }
  }

  function paintHurdle(doc, data, money) {
    const box = doc.querySelector("#walkforward-hurdle");
    const label = doc.querySelector("#walkforward-hurdle-label");
    const note = doc.querySelector("#walkforward-hurdle-note");
    const chart = doc.querySelector("#walkforward-hurdle-chart");
    if (!box || !label || !note || !chart) return;
    const rows = data.hurdleRows;
    box.hidden = !data.hasData || data.hurdleKnown === 0;
    box.dataset.known = String(data.hurdleKnown);
    box.dataset.rows = String(rows.length);
    box.dataset.cleared = String(data.hurdleCleared);
    box.dataset.hurdle = String(data.hurdleHurdle);
    box.dataset.noEdge = String(data.hurdleNoEdge);
    chart.replaceChildren();
    if (!rows.length) {
      label.textContent = "No cost bill.";
      note.textContent = "No window has a saved gross result and cost bill.";
      return;
    }
    const max = Math.max(1, ...rows.map((row) => Math.max(Math.abs(row.gross), Math.max(0, row.cost))));
    chart.dataset.max = String(+max.toFixed(2));
    label.textContent = data.hurdlePositive
      ? `${data.hurdleCleared}/${data.hurdlePositive} clear cost` +
        (data.hurdleCostPct === null ? "" : ` · cost ${(data.hurdleCostPct * 100).toFixed(1)}% of gross`)
      : "No positive gross window.";
    if (!data.hurdlePositive) {
      note.textContent = `${data.hurdleKnown} window${data.hurdleKnown === 1 ? "" : "s"} with a cost bill ` +
        `${data.hurdleKnown === 1 ? "has" : "have"} no positive gross. There is no edge to protect.`;
    } else {
      note.textContent = data.hurdleHurdle
        ? `${data.hurdleHurdle} positive-gross window${data.hurdleHurdle === 1 ? "" : "s"} end below zero after cost.`
        : "Every positive-gross window stays positive after cost.";
    }
    for (const row of rows) {
      const line = doc.createElement("div");
      line.className = "wf-hurdle-row";
      line.setAttribute("role", "listitem");
      line.dataset.window = String(row.label);
      line.dataset.gross = String(row.gross);
      line.dataset.cost = String(row.cost);
      line.dataset.net = String(row.net);
      line.dataset.cleared = row.cleared ? "1" : "0";
      line.dataset.noEdge = row.noEdge ? "1" : "0";
      line.setAttribute(
        "aria-label",
        `Window ${row.label}: gross ${money.format(row.gross)}, cost ${money.format(row.cost)}, net ${money.format(row.net)}. ${row.noEdge ? "No edge before cost." : row.cleared ? "Clears cost." : "Cost hurdle."}`,
      );
      const name = doc.createElement("b");
      name.textContent = `w${row.label}`;
      const track = doc.createElement("div");
      track.className = "wf-hurdle-track";
      track.setAttribute("aria-hidden", "true");
      const grossBar = doc.createElement("i");
      grossBar.className = `wf-hurdle-gross${row.gross < 0 ? " negative" : ""}`;
      grossBar.style.width = `${Math.max(1, (Math.abs(row.gross) / max) * 100).toFixed(1)}%`;
      const costBar = doc.createElement("i");
      costBar.className = "wf-hurdle-cost";
      costBar.style.width = `${Math.max(1, (Math.max(0, row.cost) / max) * 100).toFixed(1)}%`;
      track.append(grossBar, costBar);
      const values = doc.createElement("span");
      values.className = "wf-hurdle-values";
      values.textContent = `${money.format(row.gross)} gross · ${money.format(row.cost)} cost · ${money.format(row.net)} net`;
      const tag = doc.createElement("span");
      tag.className = `tag ${row.noEdge ? "muted" : row.cleared ? "ok" : "bad"}`;
      tag.textContent = row.noEdge ? "no edge" : row.cleared ? "clears" : "hurdle";
      line.append(name, track, values, tag);
      chart.append(line);
    }
  }

  function paintSurvival(doc, data, money) {
    const box = doc.querySelector("#walkforward-survival");
    const strip = doc.querySelector("#walkforward-survival-strip");
    const label = doc.querySelector("#walkforward-survival-label");
    const note = doc.querySelector("#walkforward-survival-note");
    if (!box || !strip || !label || !note) return;
    const known = data.cost5Known;
    box.hidden = !data.hasData || !known;
    box.dataset.known = String(known);
    box.dataset.pass = String(data.cost5Pass);
    box.dataset.worst = data.cost5Worst ? String(data.cost5Worst.net) : "";
    if (!known) {
      strip.replaceChildren();
      label.textContent = "—";
      note.textContent = "No window carries a 5× cost bill.";
      return;
    }
    label.textContent = `${data.cost5Pass}/${known} survive 5×`;
    strip.replaceChildren();
    for (const row of data.cost5Rows) {
      const cell = doc.createElement("span");
      const positive = row.net > 0;
      cell.className = `wf-survival-cell ${positive ? "ok" : "bad"}`;
      cell.setAttribute("role", "listitem");
      cell.title = `Window ${row.label}: ${money.format(row.net)} at 5× cost`;
      cell.setAttribute(
        "aria-label",
        `Window ${row.label}: ${positive ? "survives" : "fails"} 5× cost, ${money.format(row.net)}`,
      );
      const name = doc.createElement("b");
      name.textContent = `w${row.label}`;
      const value = doc.createElement("i");
      value.textContent = money.format(row.net);
      cell.append(name, value);
      strip.append(cell);
    }
    const worst = data.cost5Worst;
    note.textContent = worst
      ? `Worst ${money.format(worst.net)} in window ${worst.label} · ${known} of ${data.rows.length} windows carry a 5× bill.`
      : "No window carries a 5× cost bill.";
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
    paintVerdict(doc, data, money);
    paintTimeline(doc, data, money);
    paintSummary(doc, data, money);
    paintTable(doc, data, money);
    paintEdgeTable(doc, data, money);
    paintWindowStreak(doc, data, money);
    paintHurdle(doc, data, money);
    paintSurvival(doc, data, money);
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

    // The summary carries the empty message; this older paragraph would
    // repeat it when the panel has no study.
    empty.hidden = true;
    target.hidden = !data.hasData;
    panel.classList.toggle("is-empty", !data.hasData);
    if (!data.hasData) {
      chip.textContent = "no study";
      sub.textContent = data.reason;
      const positive = query("#walkforward-positive");
      if (positive) positive.hidden = true;
      const survival = query("#walkforward-survival");
      if (survival) survival.hidden = true;
      return data;
    }

    const spec = options();
    // uPlot expects the bar path helper on each bar series.
    spec.series[1].paths = window.uPlot.paths.bars({ size: [0.62 * 86400, 8] });
    const values = [data.labels, data.nets, data.cumulative, data.net5];
    if (!target._walkforwardChart) {
      target._walkforwardChart = new window.uPlot(spec, values, target);
      // The page can rotate or the panel can change width without a repaint.
      // Follow the container so the canvas never keeps a desktop width.
      target._walkforwardResize = new ResizeObserver(() => {
        if (target.hidden || !target._walkforwardChart) return;
        target._walkforwardChart.setSize({ width: target.clientWidth, height: 150 });
      });
      target._walkforwardResize.observe(target);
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
    target.setAttribute(
      "aria-label",
      `Walk-forward chart. ${data.rows.length} windows, running total ${money.format(data.cumulative[data.cumulative.length - 1])}, ${data.positive} positive at 1× cost.`,
    );
    const positive = query("#walkforward-positive");
    if (positive) {
      positive.hidden = false;
      positive.dataset.positive = String(data.positive);
      positive.dataset.pct = String(data.positivePct);
      query("#walkforward-positive-label").textContent =
        `${data.positive}/${data.rows.length} positive windows · ${data.positivePct}%`;
      query("#walkforward-positive-fill").style.width = `${data.positivePct}%`;
    }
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

  window.ParesWalkforward = { view, verdict, paintVerdict, options, csv, download, paintTable, paintEdgeTable, paintTimeline, paintSummary, paintWindowStreak, paintHurdle, paintSurvival, paintWorstWindowAlerts, paintCostTable, paint };
})();
