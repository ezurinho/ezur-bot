/**
 * La tarjeta «Estado de la estrategia» es un espejo de `strategy.phases`:
 * una fila por fase publicada, con su etiqueta, su detalle y su estado.
 *
 * No arma un guion fijo ni nombra reglas, medias o periodos propios: si el
 * perfil cambia de estrategia, cambian sus fases y la tarjeta cambia con
 * ellas. Sesión, datos, riesgo y ejecución se dejan fuera a propósito porque
 * ya están en la traza de decisión (`buildReasoning`); repetirlos aquí sería
 * mantener dos trazas que pueden desincronizarse.
 */

import { plainReason } from "./reasons";
import type { Phase, SnapshotData } from "./types";

export type StrategyStepTone = "done" | "failed" | "active" | "waiting";
export type StrategyBadgeTone = "good" | "warn" | "bad" | "neutral";

export interface StrategyStatusStep {
  key: string;
  title: string;
  detail: string | null;
  tone: StrategyStepTone;
  /** Hora del evento, ya formateada; null si la fase no publica una. */
  time: string | null;
  timeIso: string | null;
}

export interface StrategyStatusModel {
  badge: string;
  badgeTone: StrategyBadgeTone;
  meta: string;
  steps: StrategyStatusStep[];
  /** Solo cuando la estrategia descartó una señal; el resto lo dice la traza. */
  notice: string | null;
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
  return `${date.toLocaleTimeString("es-ES", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "UTC",
  })} UTC`;
}

export function buildStrategyStatus(snapshot: SnapshotData): StrategyStatusModel {
  const { strategy, status } = snapshot;

  const steps: StrategyStatusStep[] = strategy.phases.map((phase) => {
    const time = clock(phase.ts);
    return {
      key: phase.key,
      title: phase.label || phase.key,
      detail: phase.detail?.trim() || null,
      tone: PHASE_TONE[phase.status],
      time,
      timeIso: time ? phase.ts : null,
    };
  });

  const badge =
    status === "running"
      ? strategy.state_label || "En marcha"
      : status === "paused"
        ? "En pausa"
        : status === "error"
          ? "Error"
          : "Detenida";

  const badgeTone: StrategyBadgeTone =
    status === "running"
      ? strategy.state === "disabled"
        ? "neutral"
        : strategy.rejection
          ? "warn"
          : "good"
      : status === "paused"
        ? "warn"
        : status === "error"
          ? "bad"
          : "neutral";

  return {
    badge,
    badgeTone,
    meta: `${strategy.name || strategy.id} · v${strategy.version}${
      strategy.timeframe ? ` · velas de ${strategy.timeframe}` : ""
    }`,
    steps,
    notice: strategy.rejection
      ? `La estrategia descartó una señal: ${plainReason(strategy.rejection.code)}`
      : null,
  };
}
