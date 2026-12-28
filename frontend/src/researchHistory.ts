import type { ResearchHistoryFamily, ResearchHistoryRound } from "./types";

export function roundMatches(round: ResearchHistoryRound, query: string): boolean {
  const needle = query.trim().toLowerCase();
  if (!needle) return true;
  if (round.round.toLowerCase().includes(needle)) return true;
  if (round.decision.toLowerCase().includes(needle)) return true;
  if (round.reason.toLowerCase().includes(needle)) return true;
  return round.families.some(
    (item) =>
      item.family.toLowerCase().includes(needle) ||
      item.name.toLowerCase().includes(needle) ||
      item.source.toLowerCase().includes(needle),
  );
}

export function filterRounds(rounds: ResearchHistoryRound[], query: string): ResearchHistoryRound[] {
  return rounds.filter((item) => roundMatches(item, query));
}

export function uniqueFamilies(rounds: ResearchHistoryRound[]): string[] {
  const seen = new Set<string>();
  for (const round of rounds) {
    for (const item of round.families) {
      if (item.family) seen.add(item.family);
    }
  }
  return [...seen].sort();
}

export function familyStatus(item: ResearchHistoryFamily): string {
  return item.passes ? "Passed" : "Failed";
}

export function familyCagr(item: ResearchHistoryFamily): string {
  return `${item.cagr7.toFixed(2)}%`;
}

export function roundDetailLine(round: ResearchHistoryRound): string {
  const parts = [`${round.tested} tested`, `${round.passed} passed`];
  if (round.prior_trials > 0) parts.push(`${round.prior_trials} prior trials`);
  if (round.seeded > 0) parts.push(`${round.seeded} ideas in memory`);
  return parts.join(" · ");
}
