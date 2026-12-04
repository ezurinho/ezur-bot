/**
 * Riesgo real de la posición abierta, solo para mostrarlo.
 *
 * No decide nada ni toca el motor: convierte `open_risk` (dinero hasta el
 * stop) en porcentaje del equity y lo compara con el riesgo configurado. Una
 * diferencia grande suele significar que la posición se abrió con otro perfil
 * o que el tope de unidades la recortó; verla es la única forma de no leer el
 * P&L como si fuera el del perfil actual.
 */

export type RiskComparison = "below" | "aligned" | "above";

export interface PositionRiskView {
  pct: number | null;
  configuredPct: number | null;
  comparison: RiskComparison | null;
  tone: "neutral" | "warn" | "bad" | "good";
}

// Por debajo de la mitad del riesgo configurado no es una diferencia de
// redondeo: la posición lleva mucho menos de lo que el perfil dice arriesgar.
const BELOW_RATIO = 0.5;
// Por encima del 110 % sí es una desviación; el margen cubre el redondeo de
// lotes y comisiones sin marcar como alarma cada operación normal.
const ABOVE_RATIO = 1.1;

export function positionRiskView(
  openRisk: number | null | undefined,
  equity: number | null | undefined,
  configuredPct: number | null | undefined,
): PositionRiskView {
  if (openRisk === null || openRisk === undefined || equity === null || equity === undefined) {
    return { pct: null, configuredPct: null, comparison: null, tone: "neutral" };
  }
  const risk = Number(openRisk);
  const capital = Number(equity);
  if (!Number.isFinite(risk) || risk < 0 || !Number.isFinite(capital) || capital <= 0) {
    return { pct: null, configuredPct: null, comparison: null, tone: "neutral" };
  }

  const pct = (risk / capital) * 100;
  const configured = Number(configuredPct);
  if (!Number.isFinite(configured) || configured <= 0) {
    return { pct, configuredPct: null, comparison: null, tone: "neutral" };
  }

  const ratio = pct / configured;
  const comparison: RiskComparison =
    ratio < BELOW_RATIO ? "below" : ratio > ABOVE_RATIO ? "above" : "aligned";
  const tone = comparison === "below" ? "warn" : comparison === "above" ? "bad" : "good";
  return { pct, configuredPct: configured, comparison, tone };
}
