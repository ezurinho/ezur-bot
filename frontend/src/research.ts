import type { ResearchIdea, ResearchInfo } from "./types";

function pct(value: number | undefined, digits = 2): string {
  const safe = Number.isFinite(value) ? (value as number) : 0;
  return `${safe.toFixed(digits)}%`;
}

function pf(value: number | undefined): string {
  const safe = Number.isFinite(value) ? (value as number) : 0;
  return safe.toFixed(2);
}

/** What the round tested, in one line. */
export function researchIdeasLine(): string {
  return "What was tested: more coins (40), other timeframes (1d, 12h, 8h), funding filters (0 to 10 bps) and momentum filters (30 and 90 days).";
}

/** One line with the count and the decision. */
export function researchHeadline(info: ResearchInfo): string {
  const rules = info.hypotheses?.rules ?? 0;
  const strategy = info.hypotheses?.strategy ?? 0;
  const tested = info.tested ?? rules + strategy;
  const passed = info.passed ?? 0;
  const head = `Tested ${tested} ideas: ${rules} coin rules and ${strategy} strategy variants.`;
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
  const all: ResearchIdea[] = [...(info.rules ?? []), ...(info.strategy ?? [])];
  return all
    .filter((item) => !item.passes)
    .sort((a, b) => b.cagr7 - a.cagr7 || a.name.localeCompare(b.name))
    .slice(0, limit)
    .map((item) => ({ name: item.name, text: `CAGR ${pct(item.cagr7)} — ${item.why}` }));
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
