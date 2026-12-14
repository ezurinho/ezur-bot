"use strict";

/**
 * Saved-data health band.
 *
 * The band is a first read, not a live feed. It receives the overview,
 * walk-forward and screen payloads that app.js already fetched. A missing
 * value stays missing. Colour is never the only signal: every cell also has a
 * word and a link to the panel that owns the detail.
 */
(() => {
  const DAY_MS = 3_600_000;

  function day(value) {
    if (!value) return null;
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return null;
    return date.toISOString().slice(0, 10);
  }

  function qualityCell(quality, loading) {
    if (loading) return ["missing", "reading", "saved data"];
    if (quality === "error") return ["bad", "unavailable", "the API did not answer"];
    if (!quality) return ["missing", "no report", "run verify-data"];
    const checks = Array.isArray(quality.checks)
      ? quality.checks.length
      : Number(quality.checks) || 0;
    const failed = Array.isArray(quality.checks)
      ? quality.checks.filter((check) => check && !check.passed).length
      : Number(quality.failed) || 0;
    if (quality.passed) return ["ok", `${checks} checks`, "pass"];
    if (failed) return ["bad", `${failed} failed`, "fail"];
    return ["missing", "no checks", "run verify-data"];
  }

  function latestCell(latestBar, now, loading) {
    if (loading) return ["missing", "reading", "saved data"];
    if (!latestBar) return ["missing", "none", "run backfill"];
    const label = day(latestBar) || "unknown";
    const age = Math.max(0, Number(now) - Number(latestBar));
    if (!Number.isFinite(age)) return ["missing", label, "age unknown"];
    return age > 3 * DAY_MS
      ? ["warn", label, "stale"]
      : ["ok", label, "fresh"];
  }

  function ageText(latestBar, now) {
    const age = Math.max(0, Number(now) - Number(latestBar));
    if (!Number.isFinite(age)) return null;
    const minutes = Math.round(age / 60_000);
    if (minutes < 60) return minutes + "m old";
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    return hours + "h" + (rest ? " " + rest + "m" : "") + " old";
  }

  function walkCell(walkforward, loading) {
    if (loading) return ["missing", "reading", "saved data"];
    if (walkforward === "error") return ["bad", "unavailable", "the API did not answer"];
    if (!walkforward || !walkforward.available) return ["missing", "no saved study", "run walkforward --save"];
    const windows = Number(walkforward.windows) || 0;
    const oos = walkforward.latestOos ? day(walkforward.latestOos) : null;
    return ["ok", `${windows} window${windows === 1 ? "" : "s"}`, oos ? `latest OOS ${oos}` : "saved study"];
  }

  function screenCell(screen, loading) {
    if (loading) return ["missing", "reading", "saved data"];
    if (screen === "error") return ["bad", "unavailable", "the API did not answer"];
    if (!screen || !screen.available) return ["missing", "no saved screen", "run screen --save"];
    const shortlist = Number(screen.shortlist) || 0;
    const saved = day(screen.savedAt);
    return ["ok", `${shortlist} in shortlist`, saved ? `saved ${saved}` : "saved report"];
  }

  function cell(kind, label, value, note, href, tone, extra) {
    return (
      `<a class="health-cell" href="${href}" data-kind="${kind}" data-tone="${tone}" ` +
      `aria-label="${label}: ${value}. ${note}. Open the ${kind} panel.">` +
      `<span class="health-k">${label}</span>` +
      `<span class="health-v">${value}</span>` +
      `<span class="health-sub">${note}</span>` +
      (extra ? `<span class="health-age">${extra}</span>` : "") +
      `<span class="health-open" aria-hidden="true">open</span>` +
      `</a>`
    );
  }

  function paintScore(score, cells, loading) {
    if (!score) return;
    const facts = [
      ["quality report", cells[0][0]],
      ["fresh candle", cells[1][0]],
      ["walk-forward study", cells[2][0]],
      ["saved screen", cells[3][0]],
      ["paper lock", "ok"],
    ];
    const passed = loading ? 0 : facts.filter(([, tone]) => tone === "ok").length;
    const miss = facts.find(([, tone]) => tone !== "ok");
    score.dataset.state = loading ? "loading" : miss ? (passed <= 2 ? "bad" : "warn") : "ok";
    score.innerHTML =
      `<b>${loading ? "—" : passed + "/5"}</b>` +
      `<span>${loading ? "reading setup" : miss ? "setup issues" : "setup ready"}</span>` +
      `<em>${loading ? "saved data" : miss ? "first gap: " + miss[0] : "all saved facts pass"}</em>`;
  }

  function create({ root, score }) {
    function paint(data = {}) {
      const loading = Boolean(data.loading);
      const now = Number(data.now) || Date.now();
      const quality = qualityCell(data.quality, loading);
      const latest = latestCell(data.latestBar, now, loading);
      const age = data.latestBar ? ageText(data.latestBar, now) : null;
      const walk = walkCell(data.walkforward, loading);
      const screen = screenCell(data.screen, loading);
      const cells = [
        cell("quality", "Data quality", quality[1], quality[2], "#coverage-panel", quality[0]),
        cell("candle", "Latest candle", latest[1], latest[2], "#calendar-panel", latest[0],
          loading ? "" : age ? age + (latest[0] === "warn" ? " · stale at 3h" : " · fresh under 3h") : ""),
        cell("walkforward", "Walk-forward", walk[1], walk[2], "#walkforward-panel", walk[0]),
        cell("screen", "Saved screen", screen[1], screen[2], "#screen-panel", screen[0]),
      ];
      root.innerHTML = cells.join("");
      root.dataset.state = loading ? "loading" : "ready";
      paintScore(score, [quality, latest, walk, screen], loading);
    }

    return { paint };
  }

  window.ParesHealth = { create };
})();
