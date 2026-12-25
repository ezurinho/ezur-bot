import type { AgentBucket, AgentInfo, AgentProposal, AgentVersion } from "./types";

function num(value: unknown, fallback = 0): number {
  const n = Number(value);
  return Number.isFinite(n) ? n : fallback;
}

function money(value: unknown): string {
  const n = num(value);
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function r(value: unknown): string {
  const n = num(value);
  return `${n >= 0 ? "+" : ""}${n.toFixed(2)} R`;
}

/** One line: what the last round decided. */
export function agentHeadline(info?: AgentInfo | null): string {
  if (!info?.available) return "The research agent is not on this server yet.";
  if (info.running) {
    const stage = info.progress?.stage ? ` (${info.progress.stage})` : "";
    return `A round is running${stage}. The gate is testing the ideas on the 7-year candles.`;
  }
  const round = info.round as { decision?: string } | null | undefined;
  if (!round) return "No round yet. The agent reads the journal and proposes one change at a time.";
  return `Last round: ${String(round.decision ?? "no decision")}.`;
}

/** One line: how many trades the journal has and how many signals were skipped. */
export function agentJournalLine(info?: AgentInfo | null): string {
  const trades = num(info?.attribution?.trades);
  const skipped = num(info?.attribution?.skipped);
  if (trades === 0 && skipped === 0) return "The journal has no closed trades yet.";
  return `The journal has ${trades} closed ${trades === 1 ? "trade" : "trades"} and ${skipped} skipped ${skipped === 1 ? "signal" : "signals"}.`;
}

/** One line: the memory of ideas already tried. */
export function agentMemoryLine(info?: AgentInfo | null): string {
  const memory = info?.memory;
  if (!memory) return "";
  const total = num(memory.total);
  const failed = num(memory.failed);
  const passed = num(memory.passed);
  const families = Object.keys(memory.families ?? {}).length;
  return `Memory: ${total} ${total === 1 ? "idea" : "ideas"} tried, ${failed} failed, ${passed} passed, ${families} ${families === 1 ? "family" : "families"}.`;
}

/** One line: the families the agent leaves alone after two failures. */
export function agentBlockedLine(info?: AgentInfo | null): string {
  const blocked = info?.memory?.blocked_families ?? [];
  if (blocked.length === 0) return "";
  return `Blocked families: ${blocked.join(", ")}.`;
}

/** One line: the failed idea closest to passing, so the memory teaches something. */
export function agentClosestLine(info?: AgentInfo | null): string {
  const closest = info?.memory?.closest;
  if (!closest || !closest.name) return "";
  const why = closest.why ? ` — ${closest.why}` : "";
  return `Closest idea: ${closest.name}${why}.`;
}

/** One line: when the next round runs. */
export function agentScheduleLine(info?: AgentInfo | null): string {
  const schedule = info?.schedule;
  if (!schedule) return "";
  const mode = String(schedule.mode ?? "weekly");
  if (mode === "off") return "Schedule: off. Run a round by hand when you want.";
  const due = schedule.next_due ? new Date(schedule.next_due) : null;
  const when =
    due && !Number.isNaN(due.getTime())
      ? `${due.toISOString().slice(0, 16).replace("T", " ")} UTC`
      : "soon";
  return `Schedule: ${mode}. Next round: ${when}.`;
}

/** One line: the proposal and what the gate said. */
export function agentProposalLine(proposal: AgentProposal): string {
  const result = proposal.result ?? {};
  const verdict = result.passes
    ? "passed every bar"
    : `failed: ${String(result.why ?? "the gate said no")}`;
  return `${proposal.name} — ${verdict}.`;
}

/** The gate verdict in plain words. */
export function agentProposalVerdict(proposal: AgentProposal): string {
  const result = proposal.result ?? {};
  if (result.passes) return "Passed every bar. It is now the active strategy.";
  return String(result.why ?? "The gate said no.");
}

/** The plain rule of the proposal. */
export function agentProposalRule(proposal: AgentProposal): string {
  return proposal.rule || "";
}

/** The expected effect written before the gate ran. */
export function agentProposalExpected(proposal: AgentProposal): string {
  const expected = proposal.expected as { statement?: string } | undefined;
  return expected?.statement ?? "";
}

/** The reason the agent gave for the proposal. */
export function agentProposalWhy(proposal: AgentProposal): string {
  return proposal.why || "";
}

/** The status chip of a proposal. */
export function agentProposalTone(proposal: AgentProposal): "ok" | "wait" {
  return proposal.status === "passed" ? "ok" : "wait";
}

/** The top wins or mistakes as short lines. */
export function agentBucketLines(buckets?: AgentBucket[] | null): string[] {
  return (buckets ?? []).map(
    (bucket) =>
      bucket.line ??
      `${bucket.label}: ${bucket.trades ?? 0} trades, ${r(bucket.expectancy_r)}, net ${money(bucket.net)}`,
  );
}

/** The active version, in one line. */
export function agentVersionLine(version?: AgentVersion | null): string {
  if (!version) return "No strategy version saved yet.";
  return `Active version: ${version.version} (${version.status}).`;
}

/** The rollback candidates: every version that is not active. */
export function agentRollbackRows(info?: AgentInfo | null): AgentVersion[] {
  return (info?.versions ?? []).filter((version) => version.status !== "active");
}
