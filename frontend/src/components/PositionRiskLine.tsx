import { positionRiskView } from "../position-risk";
import { formatValue } from "../utils";

const COMPARISON_LABEL = {
  below: "far below",
  aligned: "aligned",
  above: "above",
} as const;

export interface PositionRiskLineProps {
  openRisk: number | null | undefined;
  equity: number | null | undefined;
  configuredPct: number | null | undefined;
  className?: string;
}

/**
 * A reading line, not a control: it tells how much the company really risks.
 * open position and how much the profile says you should risk.
 */
export function PositionRiskLine({
  openRisk,
  equity,
  configuredPct,
  className = "",
}: PositionRiskLineProps) {
  const view = positionRiskView(openRisk, equity, configuredPct);
  if (view.pct === null) return null;

  const classes = [className, `tone-${view.tone}`].filter(Boolean).join("");
  return (
    <span className={classes}>
      Actual risk {formatValue(view.pct, "pct")} of equity
      {view.configuredPct !== null
        ? ` · configured ${formatValue(view.configuredPct, "pct")}`
        : ""}
      {view.comparison !== null ? ` · ${COMPARISON_LABEL[view.comparison]}` : ""}
    </span>
  );
}