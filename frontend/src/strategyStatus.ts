/**
 * The «Strategy Status» card is a mirror of `strategy.phases`:
 * one row per published phase, with its label, its detail and its status.
 *
 * It does not create a fixed script or name its own rules, averages or periods: if the
 * profile changes strategy, its phases change and the card changes with
 * them. The session, data, risk and execution steps are left out
 * purpose because they are already in the decision trace (`buildReasoning`);
 * repeating them here would be maintaining two traces that can become desynchronized.
 *
 * The validation chip is the only external read: summarize `promotion` and
 * `risk.edge` to say if the evidence accompanies the strategy. It is not a
 *steps nor duplicates the `PromotionCard` breakdown.
 */

import { plainReason } from "./reasons";
import type { Phase, SnapshotData } from "./types";

export type StrategyStepTone = "done" | "failed" | "active" | "waiting";
export type StrategyBadgeTone = "good" | "warn" | "bad" | "neutral";
export type StrategyValidationTone = "good" | "warn" | "neutral";

export interface StrategyHistoryEvent {
  status: Phase["status"];
  tone: StrategyStepTone;
  ts: string | null;
}

export interface StrategyStatusStep {
  key: string;
  title: string;
  detail: string | null;
  /** Condition published by the strategy; null if nothing is missing. */
  missing: string | null;
  tone: StrategyStepTone;
  since: string | null;
  ageBars: number | null;
  changes: number;
  history: StrategyHistoryEvent[];
}

export interface StrategyValidation {
  tone: StrategyValidationTone;
  text: string;
  /** Anchor to the promotion breakdown when the profile requires it. */
  href: string | null;
}

export interface StrategyStatusModel {
  badge: string;
  badgeTone: StrategyBadgeTone;
  meta: string;
  /** Time of the last evaluated candle, only one for all phases. */
  evaluated: string | null;
  evaluatedIso: string | null;
  steps: StrategyStatusStep[];
  /** Only when the strategy discarded a cue; The rest is told by the trace. */
  notice: string | null;
  validation: StrategyValidation | null;
}

const PHASE_TONE: Record<Phase["status"], StrategyStepTone> = {
  done: "done",
  failed: "failed",
  active: "active",
  pending: "waiting",
  skipped: "waiting",
};

function clock(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return `${date.toLocaleTimeString("es", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  })} UTC`;
}

function latestPhaseIso(phases: Phase[]): string | null {
  let latest: string | null = null;
  let latestMs = Number.NEGATIVE_INFINITY;

  for (const phase of phases) {
    if (!phase.ts) continue;
    const ms = Date.parse(phase.ts);
    if (Number.isNaN(ms) || ms <= latestMs) continue;
    latest = phase.ts;
    latestMs = ms;
  }

  return latest;
}

function validationOf(snapshot: SnapshotData): StrategyValidation | null {
  const promotion = snapshot.promotion ?? null;
  const edge = snapshot.risk?.edge ?? null;
  const required = promotion?.required === true;
  const href = required ? "#promotion" : null;

  // The edge is the most direct cause: if it does not cover the cost, the promotion
  // He can't hold it either. The full breakdown is on PromotionCard.
  if (edge?.passes === false) {
    return { tone: "warn", text: "Edge below cost", href };
  }

  if (required && promotion) {
    const factor = promotion.size_factor;
    const reduced = typeof factor === "number" && factor > 0 && factor < 1;

    if (promotion.passed === false) {
      return {
        tone: "warn",
        text: reduced ? `Promotion rejected · risk ×${factor}` : "Promotion rejected",
        href,
      };
    }

    if (promotion.passed === true) {
      return { tone: "good", text: "Promotion approved", href };
    }
  }

  if (edge?.passes === true) {
    return { tone: "good", text: "Edge medido", href };
  }

  if (edge && edge.passes === null) {
    return { tone: "neutral", text: "Unmeasured edge", href };
  }

  return null;
}

export function buildStrategyStatus(snapshot: SnapshotData): StrategyStatusModel {
  const { strategy, status } = snapshot;

  const steps: StrategyStatusStep[] = strategy.phases.map((phase) => ({
    key: phase.key,
    title: phase.label || phase.key,
    detail: phase.detail?.trim() || null,
    missing: phase.missing?.trim() || null,
    tone: PHASE_TONE[phase.status],
    since: phase.since ?? null,
    ageBars: typeof phase.age_bars === "number" ? phase.age_bars : null,
    changes: typeof phase.changes === "number" ? phase.changes : 0,
    history: (phase.history ?? []).map((event) => ({
      status: event.status,
      tone: PHASE_TONE[event.status],
      ts: event.ts ?? null,
    })),
  }));

  const evaluatedIso = latestPhaseIso(strategy.phases);
  const evaluated = clock(evaluatedIso);

  const badge =
    status === "running"
      ? strategy.state_label || "En marcha"
      : status === "paused"
        ? "En pausa"
        : status === "error"
          ? "Error"
          : "Detenida";

  const hasFailedPhase = steps.some((step) => step.tone === "failed");
  const allDone = steps.length > 0 && steps.every((step) => step.tone === "done");

  // The badge cannot be green while a phase is pending or failed.
  // The motor status commands pause/error; The phases decide the rest.
  const badgeTone: StrategyBadgeTone =
    status === "error"
      ? "bad"
      : status === "paused"
        ? "warn"
        : status !== "running"
          ? "neutral"
          : strategy.state === "disabled"
            ? "neutral"
            : strategy.rejection || hasFailedPhase
              ? "warn"
              : strategy.signal || allDone || strategy.state === "in_position"
                ? "good"
                : "neutral";

  return {
    badge,
    badgeTone,
    meta: `${strategy.name || strategy.id} · v${strategy.version}${
      strategy.timeframe ? ` · ${strategy.timeframe} candles` : ""
    }`,
    evaluated,
    evaluatedIso: evaluated ? evaluatedIso : null,
    steps,
    notice: strategy.rejection
      ? `The strategy rejected a signal: ${plainReason(strategy.rejection.code)}`
      : null,
    validation: validationOf(snapshot),
  };
}