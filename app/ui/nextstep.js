/* The one action the saved registry asks for next. It reads saved data only. */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.NextStep = factory();
}(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var GATE = {
    pf_net: "net profit factor",
    pf_ci_low: "profit factor confidence",
    t_stat: "t statistic",
    trades: "trade count",
    cost_stress_2x: "2x cost stress",
    mdd_budget: "drawdown budget",
    funding: "funding",
    pbo: "PBO",
    dsr: "deflated Sharpe",
    minbtl: "minimum backtest length",
    wfa: "walk-forward",
    benchmark_alpha: "benchmark alpha",
  };

  function labelOf(key) {
    return GATE[key] || String(key || "gate").replace(/_/g, " ");
  }

  function forRegistry(data) {
    var d = data && typeof data === "object" ? data : {};
    var runs = Array.isArray(d.runs) ? d.runs : [];
    var cycle = Array.isArray(d.cycles) && d.cycles.length ? d.cycles[0] : {};
    var gates = cycle && cycle.gates && typeof cycle.gates === "object" ? cycle.gates : {};
    var failed = Object.keys(gates).filter(function (key) {
      return gates[key] && gates[key].pass === false;
    });
    if (failed.length) {
      return {
        state: "bad",
        label: "Review " + labelOf(failed[0]) + ".",
        detail: failed.length + " saved cycle gate" + (failed.length === 1 ? " fails" : "s fail") + ". Fix one before a new run.",
      };
    }
    if (!runs.length) {
      return {
        state: "info",
        label: "Add the first saved run.",
        detail: "The registry has no saved run yet. No order path is open.",
      };
    }
    return {
      state: "ok",
      label: "All saved cycle gates pass.",
      detail: runs.length + " saved run" + (runs.length === 1 ? "" : "s") + " · keep paper mode.",
    };
  }

  return { labelOf: labelOf, forRegistry: forRegistry };
}));
