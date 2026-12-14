/* Pick the best run by net profit factor.
 *
 * A run without a finite PF has no result. It must rank last. Reading the
 * missing value as 0 made such a run beat every run with a real loss.
 */
(function (root) {
  function pfValue(run) {
    const raw = run && run.metrics ? run.metrics.pf_net : null;
    const value = Number(raw);
    if (raw === null || raw === undefined || raw === "" || Number.isNaN(value)) return -Infinity;
    return value;
  }

  function bestRunOf(runs) {
    const list = Array.isArray(runs) ? runs.slice() : [];
    return list.sort((a, b) => pfValue(b) - pfValue(a))[0];
  }

  /* One pass over the run list. The views call runsOf() many times per paint;
   * filtering the full list each time is O(strategies * runs). */
  function groupRuns(runs) {
    const out = Object.create(null);
    (Array.isArray(runs) ? runs : []).forEach((run) => {
      const key = run && run.strategy_id;
      if (!key) return;
      if (!out[key]) out[key] = [];
      out[key].push(run);
    });
    return out;
  }

  function gateFailures(runs) {
    const counts = new Map();
    (Array.isArray(runs) ? runs : []).forEach((run) => {
      const gates = run && run.gates;
      if (!gates || typeof gates !== "object") return;
      Object.entries(gates).forEach(([key, gate]) => {
        if (gate && gate.pass === false) counts.set(key, (counts.get(key) || 0) + 1);
      });
    });
    return [...counts.entries()]
      .map(([key, count]) => ({ key, count }))
      .sort((a, b) => b.count - a.count || a.key.localeCompare(b.key));
  }

  const api = { pfValue: pfValue, bestRunOf: bestRunOf, gateFailures: gateFailures, groupRuns: groupRuns };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.Picks = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
