import { riskGuardView } from "../riskGuard";

const TONE = {
  flat: "neutral",
  below: "warn",
  aligned: "good",
  above: "bad",
  set: "neutral",
  unknown: "neutral",
} as const;

function money(value: number): string {
  return Math.round(value).toLocaleString("en-US");
}

/**
 * The risk in the open position, in money and as a share of the budget.
 * The words carry the state; the flat meter only supports them.
 */
export function RiskGuard(props: {
  openRisk: number | null | undefined;
  equity: number | null | undefined;
  configuredPct: number | null | undefined;
  dailyLossLimit: number | null | undefined;
}) {
  const view = riskGuardView(props);
  const tone = TONE[view.state];
  return (
    <div
      className={`risk-guard risk-guard-${view.state}`}
      data-risk-guard
      data-risk-state={view.state}
    >
      <div className="risk-guard-head">
        <span className="simple-label">Open risk</span>
        <span className={`risk-guard-word tone-${tone}`}>{view.headline}</span>
      </div>
      {view.state === "flat" || view.state === "unknown" ? (
        <p className="risk-guard-note">{view.detail}</p>
      ) : (
        <>
          <div className="risk-guard-line">
            <strong className="risk-guard-big">{money(view.amount ?? 0)}</strong>
            <span className="risk-guard-note">{view.detail}</span>
          </div>
          {view.pctBudget !== null ? (
            <div
              className="risk-guard-track"
              role="progressbar"
              aria-label="Open risk against today's loss budget"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(view.pctBudget)}
              aria-valuetext={`${Math.round(view.pctBudget)} percent of today's loss budget at risk.`}
            >
              <span
                className={`risk-guard-fill risk-guard-fill-${tone}`}
                style={{ width: `${Math.min(100, Math.max(0, view.pctBudget))}%` }}
                aria-hidden="true"
              />
            </div>
          ) : null}
          <p className="risk-guard-profile">
            {view.configuredPct !== null && view.configuredPct > 0
              ? `The profile allows ${view.configuredPct}% per trade.`
              : "The profile does not set a risk per trade."}
          </p>
        </>
      )}
    </div>
  );
}
