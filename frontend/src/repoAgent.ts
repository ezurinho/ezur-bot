import type { RepoAgentInfo } from "./types";

function num(value: unknown, fallback = 0): number {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

/**
 * One line for the repo agent row:
 * `agent: <last decision> · hit rate NN% (wins/tries) · N blocked`.
 */
export function repoAgentLine(info?: RepoAgentInfo | null): string {
  if (!info) return "agent: nothing to do · hit rate 0% (0/0) · 0 blocked";
  const report = typeof info.report_line === "string" ? info.report_line.trim() : "";
  if (report) return report;
  const last = info.last;
  const title = String(last?.title || last?.kind || "nothing to do");
  const wins = num(info.wins);
  const tries = num(info.tries);
  const pct = Math.round(num(info.hit_rate) * 100);
  const blocked = Array.isArray(info.blocked) ? info.blocked.length : 0;
  return `agent: ${title} · hit rate ${pct}% (${wins}/${tries}) · ${blocked} blocked`;
}

/** The blocked entries as short lines for the tooltip. */
export function repoAgentBlockedLines(info?: RepoAgentInfo | null): string[] {
  return (info?.blocked ?? []).map((item) => {
    const base = `${item.kind} (${item.context}) after ${num(item.failures)} failures`;
    const retry = num(item.retry_in_s);
    if (item.cooling || retry > 0) {
      const minutes = Math.max(1, Math.round(retry / 60));
      return `${base}, retry in ${minutes}m`;
    }
    if (item.until) return `${base}, retry now`;
    return base;
  });
}

/** The kinds ordered by tries, so the tooltip shows what the agent learned most. */
export function repoAgentKindLines(info?: RepoAgentInfo | null): string[] {
  const rows = Object.entries(info?.per_kind ?? {})
    .map(([kind, row]) => ({
      kind,
      tries: num(row.tries),
      wins: num(row.wins),
      rate: Math.round(num(row.rate) * 100),
      confidence: typeof row.confidence === "number" ? Math.round(row.confidence * 100) : null,
      streak: num(row.streak),
      winStreak: num(row.win_streak),
    }))
    .sort((a, b) => b.tries - a.tries || a.kind.localeCompare(b.kind));
  return rows.map((row) => {
    let line = `${row.kind}: ${row.wins}/${row.tries} wins, rate ${row.rate}%`;
    if (row.confidence !== null) line += `, confidence ${row.confidence}%`;
    if (row.streak > 0) line += `, streak ${row.streak}`;
    if (row.winStreak > 0) line += `, win streak ${row.winStreak}`;
    return line;
  });
}

/** The scope lines for the tooltip: what the agent learned in each scope. */
export function repoAgentContextLines(info?: RepoAgentInfo | null): string[] {
  const lines: string[] = [];
  for (const [kind, row] of Object.entries(info?.per_kind ?? {})) {
    for (const [context, entry] of Object.entries(row.contexts ?? {})) {
      let line = `  ${kind} · ${context}: ${num(entry.wins)}/${num(entry.tries)} wins, rate ${Math.round(num(entry.rate) * 100)}%`;
      if (typeof entry.confidence === "number") line += `, confidence ${Math.round(entry.confidence * 100)}%`;
      const streak = num(entry.streak);
      if (streak > 0) line += `, streak ${streak}`;
      const winStreak = num(entry.win_streak);
      if (winStreak > 0) line += `, win streak ${winStreak}`;
      lines.push(line);
    }
  }
  return lines;
}

/** The tooltip title: memory path, learned rates, scopes and blocked actions. */
export function repoAgentTitle(info?: RepoAgentInfo | null): string {
  if (!info) return "";
  const lines: string[] = [];
  if (info.memory_path) lines.push(`Memory: ${info.memory_path}`);
  lines.push(...repoAgentKindLines(info));
  lines.push(...repoAgentContextLines(info));
  if (info.last?.explore) lines.push("Last action: exploration pick");
  lines.push(...repoAgentBlockedLines(info));
  return lines.join("\n");
}
