"use strict";

/**
 * Focus pair panel.
 *
 * Reads the saved screening payload that the dashboard already fetched and
 * finds the best pair for the selected symbol. It never runs a screen and
 * never writes a report. The pair table keeps the full list.
 */
(() => {
  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ESCAPES[char]);
  }

  function fmtNum(value, digits = 2) {
    if (!Number.isFinite(value)) return "—";
    return value.toFixed(digits);
  }

  function fmtP(value) {
    if (!Number.isFinite(value)) return "—";
    if (value < 0.001) return "<0.001";
    return value.toFixed(3);
  }

  function create({ root, onShow }) {
    let symbol = "BTC";
    let payload = null;
    let mode = "loading";
    let message = "";

    function resetData() {
      delete root.dataset.pair;
      delete root.dataset.state;
      delete root.dataset.beta;
      delete root.dataset.halfLife;
      delete root.dataset.q;
      delete root.dataset.symbol;
    }

    function paintState(html) {
      resetData();
      root.dataset.state = mode;
      root.innerHTML = `<p class="focus-state">${html}</p>`;
    }

    function render() {
      if (mode === "loading") {
        paintState(`Reading saved pairs for <b>${esc(symbol)}</b>…`);
        return;
      }
      if (mode === "error") {
        paintState(`<b>The screening report did not answer.</b> ${esc(message || "The rest of the dashboard still works.")}`);
        return;
      }
      const report = payload && payload.report;
      if (!report) {
        paintState(
          `<b>No saved screening run.</b> Run <code>pares screen --from 2023-01-01 --save</code> to select a focus pair.`,
        );
        return;
      }
      const pairs = Array.isArray(report.pairs)
        ? report.pairs.filter((pair) => pair && typeof pair === "object")
        : [];
      const mine = pairs
        .filter((pair) => pair.a === symbol || pair.b === symbol)
        .sort(
          (a, b) =>
            Number(Boolean(b.passed)) - Number(Boolean(a.passed)) ||
            (a.q ?? Infinity) - (b.q ?? Infinity) ||
            (b.corr ?? -Infinity) - (a.corr ?? -Infinity),
        );
      if (mine.length === 0) {
        paintState(
          `<b>No screen pair for ${esc(symbol)} in this window.</b> ` +
            `The saved screen tested ${pairs.length} pair${pairs.length === 1 ? "" : "s"}. ` +
            "Pick another symbol or run a new screen.",
        );
        return;
      }
      const pair = mine[0];
      const other = pair.a === symbol ? pair.b : pair.a;
      const name = `${pair.a}–${pair.b}`;
      const state = pair.passed ? "shortlist" : "watch";
      const note = pair.passed
        ? "Shortlist pair. It passed every saved stage."
        : "Watch pair. It did not pass every saved stage.";
      resetData();
      root.dataset.state = "ready";
      root.dataset.pair = name;
      root.dataset.symbol = symbol;
      root.dataset.beta = fmtNum(pair.beta, 3);
      root.dataset.halfLife = fmtNum(pair.half_life_days, 2);
      root.dataset.q = fmtNum(pair.q, 4);
      root.innerHTML =
        `<div class="focus-main">` +
        `<div class="focus-id"><span class="focus-kicker">Selected ${esc(symbol)} · other leg ${esc(other)}</span>` +
        `<strong class="focus-pair">${esc(name)}</strong></div>` +
        `<span class="tag ${pair.passed ? "ok" : "muted"}">${state}</span>` +
        `</div>` +
        `<dl class="focus-stats">` +
        `<div><dt>β OLS</dt><dd>${fmtNum(pair.beta, 3)}</dd></div>` +
        `<div><dt>Half-life</dt><dd>${fmtNum(pair.half_life_days, 2)} d</dd></div>` +
        `<div><dt>BH q</dt><dd>${fmtNum(pair.q, 4)}</dd></div>` +
        `<div><dt>EG p</dt><dd>${fmtP(pair.eg_p)}</dd></div>` +
        `</dl>` +
        `<p class="focus-note">${esc(note)} Half-life ${fmtNum(pair.half_life_days, 2)} days · ` +
        `q ${fmtNum(pair.q, 4)}. Saved screen only. This is not an order.</p>` +
        `<button class="focus-open" type="button" data-a="${esc(pair.a)}" data-b="${esc(pair.b)}" ` +
        `aria-label="Show ${esc(name)} in the pair table">Show in table</button>`;
    }

    root.addEventListener("click", (event) => {
      const button = event.target.closest(".focus-open");
      if (!button || !onShow) return;
      onShow(button.dataset.a, button.dataset.b);
    });

    function setLoading(nextSymbol = symbol) {
      symbol = nextSymbol;
      payload = null;
      mode = "loading";
      render();
    }

    function paint(next) {
      symbol = next.symbol || symbol;
      payload = next.payload || null;
      mode = "ready";
      render();
    }

    function setSymbol(nextSymbol) {
      symbol = nextSymbol;
      render();
    }

    function showError(text) {
      mode = "error";
      message = text || "";
      render();
    }

    return { setLoading, paint, setSymbol, showError };
  }

  window.ParesFocus = { create };
})();
