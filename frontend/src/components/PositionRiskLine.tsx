import { positionRiskView } from "../position-risk";
import { formatValue } from "../utils";

const COMPARISON_LABEL = {
  below: "muy por debajo",
  aligned: "en línea",
  above: "por encima",
} as const;

export interface PositionRiskLineProps {
  openRisk: number | null | undefined;
  equity: number | null | undefined;
  configuredPct: number | null | undefined;
  className?: string;
}

/**
 * Una línea de lectura, no un control: dice cuánto arriesga de verdad la
 * posición abierta y cuánto dice el perfil que debería arriesgar.
 */
export function PositionRiskLine({
  openRisk,
  equity,
  configuredPct,
  className = "",
}: PositionRiskLineProps) {
  const view = positionRiskView(openRisk, equity, configuredPct);
  if (view.pct === null) return null;

  const classes = [className, `tone-${view.tone}`].filter(Boolean).join(" ");
  return (
    <span className={classes}>
      Riesgo real {formatValue(view.pct, "pct")} del equity
      {view.configuredPct !== null
        ? ` · configurado ${formatValue(view.configuredPct, "pct")}`
        : ""}
      {view.comparison !== null ? ` · ${COMPARISON_LABEL[view.comparison]}` : ""}
    </span>
  );
}
