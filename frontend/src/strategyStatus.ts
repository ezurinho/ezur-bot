/**
 * La tarjeta «Estado de la estrategia» es un espejo de `strategy.phases`:
 * una fila por fase publicada, con su etiqueta, su detalle y su estado.
 *
 * No arma un guion fijo ni nombra reglas, medias o periodos propios: si el
 * perfil cambia de estrategia, cambian sus fases y la tarjeta cambia con
 * ellas. Los pasos de sesión, datos, riesgo y ejecución se dejan fuera a
 * propósito porque ya están en la traza de decisión (`buildReasoning`);
 * repetirlos aquí sería mantener dos trazas que pueden desincronizarse.
 *
 * El chip de validación es la única lectura externa: resume `promotion` y
 * `risk.edge` para decir si la evidencia acompaña a la estrategia. No es un
 * paso ni duplica el desglose de `PromotionCard`.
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
  /** Condición publicada por la estrategia; null si no falta nada. */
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
  /** Ancla al desglose de promoción cuando el perfil la exige. */
  href: string | null;
}

export interface StrategyStatusModel {
  badge: string;
  badgeTone: StrategyBadgeTone;
  meta: string;
  /** Hora de la última vela evaluada, una sola para todas las fases. */
  evaluated: string | null;
  evaluatedIso: string | null;
  steps: StrategyStatusStep[];
  /** Solo cuando la estrategia descartó una señal; el resto lo dice la traza. */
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

  // El edge es la causa más directa: si no cubre el coste, la promoción
  // tampoco puede sostenerlo. El desglose completo queda en PromotionCard.
  if (edge?.passes === false) {
    return { tone: "warn", text: "Edge por debajo del coste", href };
  }

  if (required && promotion) {
    const factor = promotion.size_factor;
    const reduced = typeof factor === "number" && factor > 0 && factor < 1;

    if (promotion.passed === false) {
      return {
        tone: "warn",
        text: reduced ? `Promoción rechazada · riesgo ×${factor}` : "Promoción rechazada",
        href,
      };
    }

    if (promotion.passed === true) {
      return { tone: "good", text: "Promoción aprobada", href };
    }
  }

  if (edge?.passes === true) {
    return { tone: "good", text: "Edge medido", href };
  }

  if (edge && edge.passes === null) {
    return { tone: "neutral", text: "Edge sin medir", href };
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

  // El badge no puede estar verde mientras una fase sigue pendiente o falló.
  // El estado del motor manda para pausa/error; las fases deciden el resto.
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
      strategy.timeframe ? ` · velas de ${strategy.timeframe}` : ""
    }`,
    evaluated,
    evaluatedIso: evaluated ? evaluatedIso : null,
    steps,
    notice: strategy.rejection
      ? `La estrategia descartó una señal: ${plainReason(strategy.rejection.code)}`
      : null,
    validation: validationOf(snapshot),
  };
}
