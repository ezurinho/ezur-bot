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

  const api = { pfValue: pfValue, bestRunOf: bestRunOf };
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    root.Picks = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
