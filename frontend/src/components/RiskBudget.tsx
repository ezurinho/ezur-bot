import { budgetMoney, riskBudget, type BudgetMeter, type RiskBudgetInput } from "../riskBudget";

const STATE_WORD = {
  ok: "Room left",
  blocked: "Blocked",
  unknown: "Not set",
} as const;

function Meter({ label, meter, tone }: { label: string; meter: BudgetMeter; tone: string }) {
  const hasLimit = meter.limit !== null;
  const left = meter.left ?? 0;
  return (
    <div className="budget-meter" data-budget-meter={label.toLowerCase()}>
      <div className="budget-meter-head">
        <span>{label}</span>
        <b>{hasLimit ? `${budgetMoney(left)} left` : "No limit"}</b>
      </div>
      {hasLimit ? (
        <div
          className="budget-track"
          role="progressbar"
          aria-label={`${label} budget used`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(meter.usedPct)}
          aria-valuetext={`${Math.round(meter.usedPct)} percent used. ${budgetMoney(left)} left.`}
        >
          <span
            className={`budget-fill budget-fill-${tone}`}
            style={{ width: `${meter.usedPct}%` }}
            aria-hidden="true"
          />
        </div>
      ) : null}
      <span className="budget-meter-foot">
        {hasLimit
          ? `${budgetMoney(meter.used)} of ${budgetMoney(meter.limit ?? 0)} used`
          : "Set a limit in Settings."}
      </span>
    </div>
  );
}

/** The Start page answers whether the paper engine can take more risk today. */
export function RiskBudgetCard(props: RiskBudgetInput) {
  const budget = riskBudget(props);
  return (
    <section
      className={`risk-budget risk-budget-${budget.state}`}
      data-risk-budget
      data-budget-state={budget.state}
      aria-labelledby="risk-budget-title"
    >
      <div className="risk-budget-head">
        <div>
          <span className="simple-label">Risk budget</span>
          <h3 id="risk-budget-title">{budget.headline}</h3>
        </div>
        <span className={`badge risk-budget-word risk-budget-word-${budget.state}`}>
          {STATE_WORD[budget.state]}
        </span>
      </div>
      {budget.runway ? (
        <div className="risk-runway" data-risk-runway>
          <b>{budget.runway.count}</b>
          <span>
            {budget.runway.count === 1 ? "full-risk loss fits today" : "full-risk losses fit today"}
          </span>
          <em>
            Each loss risks {budgetMoney(budget.runway.riskMoney)} at {budget.runway.pct}% of equity.
          </em>
        </div>
      ) : null}
      {budget.ladder.length ? (
        <ol className="risk-ladder" data-risk-ladder aria-label={`Room after full-risk losses: ${budget.ladderLabel}`}>
          {budget.ladder.map((step) => (
            <li key={step.step} className={`risk-step${step.blocked ? " is-blocked" : ""}`}>
              <span>{step.step === 1 ? "1 loss" : `${step.step} losses`}</span>
              <b>{step.blocked ? "blocked" : `${budgetMoney(step.left)} left`}</b>
            </li>
          ))}
        </ol>
      ) : null}
      <div className="risk-budget-meters">
        <Meter label="Loss" meter={budget.loss} tone="loss" />
        <Meter label="Trades" meter={budget.trades} tone="trades" />
      </div>
      <p className="risk-budget-note">{budget.detail}</p>
    </section>
  );
}
