"use strict";

/*
 * Coverage calendar for the saved 1 h bars.
 *
 * One cell is one UTC day for the selected symbol and market. The small bar in
 * the cell is the share of the 24 hourly bars that exist. A missing day stays
 * missing: this module never fills a price and never draws a bar for a day
 * with no saved row.
 */
(() => {
  const DAY_MS = 86_400_000;
  const WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
  ];
  const WEEKDAY_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
  ];

  function utcDay(ms) {
    return new Date(ms).toISOString().slice(0, 10);
  }

  function mondayOf(ms) {
    const weekday = new Date(ms).getUTCDay();
    const offset = (weekday + 6) % 7;
    return ms - offset * DAY_MS;
  }

  function build(times, days, nowMs, expected = 24) {
    const span = Math.max(1, Math.min(400, Math.trunc(Number(days)) || 1));
    const endMs = Math.floor(Number(nowMs) / DAY_MS) * DAY_MS;
    const startMs = endMs - (span - 1) * DAY_MS;
    const counts = new Map();
    let total = 0;

    if (Array.isArray(times)) {
      for (const raw of times) {
        const ms = Number(raw) * 1000;
        if (!Number.isFinite(ms)) continue;
        const day = Math.floor(ms / DAY_MS) * DAY_MS;
        if (day < startMs || day > endMs) continue;
        counts.set(day, (counts.get(day) || 0) + 1);
        total += 1;
      }
    }

    const gridStart = mondayOf(startMs);
    const weekCount = Math.ceil((endMs - gridStart + DAY_MS) / (7 * DAY_MS));
    const weeks = [];
    let complete = 0;
    let partial = 0;
    let missing = 0;
    let lastMonth = "";

    for (let week = 0; week < weekCount; week += 1) {
      const cells = [];
      let month = "";
      for (let row = 0; row < 7; row += 1) {
        const ms = gridStart + (week * 7 + row) * DAY_MS;
        if (ms < startMs || ms > endMs) {
          cells.push(null);
          continue;
        }
        const date = new Date(ms);
        const bars = counts.get(ms) || 0;
        const state = bars >= expected ? "complete" : bars > 0 ? "partial" : "missing";
        if (state === "complete") complete += 1;
        else if (state === "partial") partial += 1;
        else missing += 1;
        month = month || MONTHS[date.getUTCMonth()].slice(0, 3);
        cells.push({
          ms,
          date: utcDay(ms),
          day: date.getUTCDate(),
          bars,
          state,
          fill: Math.max(0, Math.min(100, Math.round((bars / expected) * 100))),
          label: `${WEEKDAYS[row]} ${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ` +
            `${date.getUTCFullYear()}, ${bars} of ${expected} hourly bars`,
        });
      }
      const monthLabel = month && month !== lastMonth ? month : "";
      if (month) lastMonth = month;
      weeks.push({
        cells,
        month: monthLabel,
        label: `Week of ${utcDay(gridStart + week * 7 * DAY_MS)}`,
      });
    }

    return {
      start: utcDay(startMs),
      end: utcDay(endMs),
      days: span,
      expected,
      weeks,
      empty: total === 0,
      summary: { complete, partial, missing, total },
    };
  }

  function create({ root, sub, chip }) {
    let key = "";
    let renders = 0;

    function paint(payload) {
      const symbol = payload.symbol || "";
      const market = payload.market || "";
      const times = Array.isArray(payload.t) ? payload.t : [];
      const days = Number(payload.days) || 90;
      const now = Number.isFinite(Number(payload.now)) ? Number(payload.now) : Date.now();
      const first = times.length ? times[0] : "";
      const last = times.length ? times[times.length - 1] : "";
      // The bars only add up per day, so the same timestamps produce the same
      // drawing. A minute refresh must not replace hundreds of cells.
      const nextKey = `${symbol}|${market}|${days}|${utcDay(now)}|${times.length}|${first}|${last}`;
      if (nextKey === key && root.firstChild) return false;

      key = nextKey;
      renders += 1;
      root.dataset.renders = String(renders);
      const model = build(times, days, now);
      root.replaceChildren();
      root.dataset.days = String(model.days);
      root.dataset.start = model.start;
      root.dataset.end = model.end;
      root.dataset.complete = String(model.summary.complete);
      root.dataset.partial = String(model.summary.partial);
      root.dataset.missing = String(model.summary.missing);
      root.dataset.empty = model.empty ? "1" : "0";

      if (sub) {
        sub.textContent = `${symbol} · ${market} · ${model.days} UTC days · 1 h bars`;
      }

      if (model.empty) {
        if (chip) {
          chip.textContent = "no bars";
          chip.className = "chip";
        }
        const empty = document.createElement("p");
        empty.className = "screen-empty";
        empty.textContent = `No 1-hour candles for ${symbol} ${market} in this range. Run pares backfill.`;
        root.append(empty);
        return true;
      }

      if (chip) {
        chip.textContent = model.summary.missing
          ? `${model.summary.missing} missing`
          : model.summary.partial
            ? `${model.summary.partial} partial`
            : "complete";
        chip.className = `chip ${model.summary.missing ? "bad" : model.summary.partial ? "" : "ok"}`;
      }

      const summary = document.createElement("p");
      summary.className = "cal-summary";
      summary.id = "calendar-summary";
      summary.textContent =
        `${model.start} to ${model.end}: ${model.summary.complete} complete, ` +
        `${model.summary.partial} partial, ${model.summary.missing} missing.`;

      const legend = document.createElement("p");
      legend.className = "cal-legend";
      legend.innerHTML =
        '<span><i class="sw complete"></i>24 bars</span>' +
        '<span><i class="sw partial"></i>1 to 23 bars</span>' +
        '<span><i class="sw missing"></i>no bars</span>';

      const scroll = document.createElement("div");
      scroll.className = "cal-scroll";
      scroll.tabIndex = 0;
      scroll.setAttribute("role", "region");
      scroll.setAttribute("aria-label", `Coverage calendar for ${symbol} ${market}; scrolls sideways`);

      const table = document.createElement("table");
      table.className = "cal-table";
      table.setAttribute("aria-describedby", "calendar-summary");
      table.setAttribute(
        "aria-label",
        `Hourly bar coverage for ${symbol} ${market}, ${model.start} to ${model.end}. ` +
          `${model.expected} bars per UTC day.`,
      );

      const thead = document.createElement("thead");
      const headRow = document.createElement("tr");
      const corner = document.createElement("th");
      corner.className = "cal-corner";
      corner.setAttribute("aria-hidden", "true");
      headRow.append(corner);
      for (const week of model.weeks) {
        const th = document.createElement("th");
        th.scope = "col";
        th.className = "cal-month";
        th.textContent = week.month;
        th.setAttribute("aria-label", week.label);
        headRow.append(th);
      }
      thead.append(headRow);
      table.append(thead);

      const tbody = document.createElement("tbody");
      for (let row = 0; row < 7; row += 1) {
        const tr = document.createElement("tr");
        const th = document.createElement("th");
        th.scope = "row";
        th.className = "cal-weekday";
        th.textContent = WEEKDAY_SHORT[row];
        tr.append(th);
        for (const week of model.weeks) {
          const cell = week.cells[row];
          if (!cell) {
            const out = document.createElement("td");
            out.className = "cal-out";
            out.setAttribute("aria-hidden", "true");
            tr.append(out);
            continue;
          }
          const td = document.createElement("td");
          td.className = `cal-cell ${cell.state}`;
          td.dataset.date = cell.date;
          td.dataset.bars = String(cell.bars);
          td.dataset.state = cell.state;
          td.setAttribute("aria-label", cell.label);
          const num = document.createElement("span");
          num.className = "cal-daynum";
          num.textContent = String(cell.day);
          const bar = document.createElement("i");
          bar.className = "cal-bar";
          // A fixed pixel width keeps the table compact. A percentage width
          // inside a shrink-to-fit table can make the cells stretch.
          bar.style.width = `${Math.round((cell.fill / 100) * 14)}px`;
          td.append(num, bar);
          tr.append(td);
        }
        tbody.append(tr);
      }
      table.append(tbody);
      scroll.append(table);

      const note = document.createElement("p");
      note.className = "cal-note";
      note.textContent = "A missing day stays missing. No price is filled.";

      root.append(summary, legend, scroll, note);
      return true;
    }

    return { paint };
  }

  window.ParesCoverage = { build, create };
})();
