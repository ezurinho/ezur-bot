import type { ResearchIdea, ResearchInfo } from "./types";

function pct(value: number | undefined, digits = 2): string {
  const safe = Number.isFinite(value) ? (value as number) : 0;
  return `${safe.toFixed(digits)}%`;
}

function pf(value: number | undefined): string {
  const safe = Number.isFinite(value) ? (value as number) : 0;
  return safe.toFixed(2);
}

function trim(value: number | undefined): string {
  const safe = Number.isFinite(value) ? (value as number) : 0;
  return String(Math.round(safe * 100) / 100);
}

/** What the round tested, in one line. */
export function researchIdeasLine(info?: ResearchInfo | null): string {
  if (info?.tested_line) return info.tested_line;
  return "What was tested: more coins (40), other timeframes (1d, 12h, 8h), funding filters (0 to 10 bps) and momentum filters (30 and 90 days).";
}

const HYPOTHESIS_KEYS = ["rules", "strategy", "proposals", "ensemble", "crowd", "overlay", "day", "hour", "breadth", "ethbtc", "regime", "month", "vol", "sentiment", "onchain", "timeframe", "combo"] as const;

const HYPOTHESIS_FALLBACK: Record<(typeof HYPOTHESIS_KEYS)[number], string> = {
  rules: "coin rules",
  strategy: "strategy variants",
  proposals: "agent proposals",
  ensemble: "channel ensemble variants",
  crowd: "funding crowding filters",
  overlay: "market de-risk overlays",
  day: "day-of-week entry filters",
  hour: "hour-of-day entry filters",
  breadth: "market breadth filters",
  ethbtc: "ETH/BTC regime filters",
  regime: "regime risk scaling variants",
  month: "month-of-year entry filters",
  vol: "Bitcoin volatility regime filters",
  sentiment: "Fear & Greed filters",
  onchain: "on-chain filters",
  timeframe: "timeframe variants",
  combo: "combinations",
};

/** One line with the count and the decision. */
export function researchHeadline(info: ResearchInfo): string {
  const parts: string[] = [];
  let total = 0;
  for (const key of HYPOTHESIS_KEYS) {
    const count = info.hypotheses?.[key] ?? 0;
    total += count;
    if (count <= 0) continue;
    const label = info.labels?.[key] ?? HYPOTHESIS_FALLBACK[key];
    parts.push(`${count} ${label}`);
  }
  const tested = info.tested ?? total;
  const passed = info.passed ?? 0;
  const list =
    parts.length === 0
      ? `${tested} ideas`
      : parts.length === 1
        ? parts[0]
        : `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
  const head = `Tested ${tested} ideas: ${list}.`;
  if (info.decision?.ship) {
    return `${head} ${passed} passed every bar; ${info.decision.name} ships.`;
  }
  if (passed > 0) {
    return `${head} ${passed} passed the replay bars but did not ship: ${info.decision?.reason ?? "the engine check failed"}.`;
  }
  return `${head} None passed every bar, so the rules stay the same.`;
}

/** Short chip for the decision. */
export function researchVerdict(info: ResearchInfo): { tone: "ok" | "wait"; label: string } {
  if (info.decision?.ship) return { tone: "ok", label: "new rules ship" };
  return { tone: "wait", label: "no change" };
}

/** Baseline and chosen in one line. */
export function researchCompare(info: ResearchInfo): string {
  const base = info.baseline;
  if (!base) return "";
  const baseLine = `Baseline: ${base.trades} trades, profit factor ${pf(base.profit_factor)}, 7-year CAGR ${pct(base.cagr7)}, max drawdown ${pct(base.max_drawdown_pct)} closed / ${pct(base.marked_max_drawdown_pct)} marked.`;
  const chosen = info.chosen;
  if (!info.decision?.ship || !chosen) return `${baseLine} The rules stay the same.`;
  return `${baseLine} Chosen ${chosen.name}: ${chosen.trades} trades, profit factor ${pf(chosen.profit_factor)}, 7-year CAGR ${pct(chosen.cagr7)}, max drawdown ${pct(chosen.max_drawdown_pct)} closed / ${pct(chosen.marked_max_drawdown_pct)} marked.`;
}

/** The closest ideas that did not pass, by 7-year CAGR. */
export function researchClosest(info: ResearchInfo, limit = 3): { name: string; text: string }[] {
  const all: ResearchIdea[] = [
    ...(info.rules ?? []),
    ...(info.strategy ?? []),
    ...(info.proposals ?? []),
    ...(info.crowd ?? []),
    ...(info.overlay ?? []),
    ...(info.day ?? []),
    ...(info.hour ?? []),
    ...(info.breadth ?? []),
    ...(info.ethbtc ?? []),
    ...(info.regime ?? []),
    ...(info.month ?? []),
    ...(info.vol ?? []),
    ...(info.sentiment ?? []),
    ...(info.onchain ?? []),
    ...(info.timeframe ?? []),
    ...(info.combo ?? []),
  ];
  return all
    .filter((item) => !item.passes)
    .sort((a, b) => b.cagr7 - a.cagr7 || a.name.localeCompare(b.name))
    .slice(0, limit)
    .map((item) => ({ name: item.name, text: `CAGR ${pct(item.cagr7)} — ${item.why}` }));
}

/** The families the latest round tested, one row each, with the pass mark. */
export function researchFamilies(info: ResearchInfo): { family: string; label: string; passes: boolean; name: string; why: string }[] {
  const out: { family: string; label: string; passes: boolean; name: string; why: string }[] = [];
  const seen = new Set<string>();
  for (const item of info.proposals ?? []) {
    const family = (item.family ?? "").trim();
    if (!family || seen.has(family)) continue;
    seen.add(family);
    out.push({
      family,
      label: family.replace(/_/g, " "),
      passes: Boolean(item.passes),
      name: item.name,
      why: (item.why ?? "").trim(),
    });
  }
  return out;
}

/** The real engine check in one line. */
export function researchEngineLine(info: ResearchInfo): string {
  if (info.engine_match) {
    return "Real engine check: the engine matched the replay on 2024-2026 and on 2026 only.";
  }
  return "Real engine check: the engine did not match the replay within 5%.";
}

/** The Monte Carlo block in one line. */
export function researchMonteCarloLine(info: ResearchInfo): string {
  const mc = info.monte_carlo;
  if (!mc) return "";
  return `Monte Carlo (${mc.runs.toLocaleString("en-US")} draws of one year): median return ${pct(mc.median_return_pct)}, median max drawdown ${pct(mc.median_max_drawdown_pct)}, chance of a losing year ${pct(mc.chance_losing_year * 100, 1)}, chance of ruin ${pct(mc.chance_ruin * 100, 1)}.`;
}

/** The risk settings that ship, in plain words. */
export function researchRiskLine(info: ResearchInfo): string {
  const risk = info.risk;
  if (!risk) return "";
  const parts: string[] = [];
  parts.push(`Each trade risks ${trim(risk.risk_pct)}% of the paper equity.`);
  parts.push(`Up to ${risk.max_concurrent} trades open at once, ${trim(risk.max_open_risk_pct)}% open risk in total.`);
  parts.push(risk.max_correlation > 0 ? `Correlation cap ${trim(risk.max_correlation)}.` : "Correlation cap off.");
  parts.push(risk.vol_target != null ? `Vol target ${Math.round(risk.vol_target * 100)}%.` : "Vol target off.");
  parts.push(`Shorts at ${trim(risk.short_weight)} weight.`);
  const half = risk.brake_limit / 2;
  const halt = risk.brake_limit * risk.brake_halt;
  if (risk.brake_floor < 1) {
    parts.push(
      `Soft brake: size cut from ${trim(half)}% to ${trim(risk.brake_limit)}% drawdown down to ${Math.round(risk.brake_floor * 100)}%, no new trades past ${trim(halt)}%.`,
    );
  } else {
    parts.push(`Soft brake: no new trades past ${trim(halt)}% drawdown from the peak.`);
  }
  return parts.join(" ");
}

/** The risk settings as small cells. */
export function researchRiskCells(info: ResearchInfo): { label: string; value: string }[] {
  const risk = info.risk;
  if (!risk) return [];
  return [
    { label: "risk per trade", value: `${trim(risk.risk_pct)}%` },
    { label: "slots", value: String(risk.max_concurrent) },
    { label: "max open risk", value: `${trim(risk.max_open_risk_pct)}%` },
    { label: "correlation cap", value: risk.max_correlation > 0 ? trim(risk.max_correlation) : "off" },
    { label: "vol target", value: risk.vol_target != null ? `${Math.round(risk.vol_target * 100)}%` : "off" },
    { label: "short weight", value: trim(risk.short_weight) },
    { label: "brake halt", value: `${trim(risk.brake_limit * risk.brake_halt)}%` },
  ];
}
