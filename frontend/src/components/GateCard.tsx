import type { GateInfo } from "../gate";
import { gateChip, gateLine, holdoutHeadline, holdoutLine, holdoutNote } from "../gate";

/** The real-money gate and the unseen-coin holdout: what the bar needs and how the rules did on other coins. */
export function GateCard({ gate }: { gate: GateInfo | null }) {
  if (!gate) return null;
  const holdout = gate.holdout ?? null;
  const confirmed = holdout?.verdict === "confirmed";
  return (
    <section
      className={`card home-gate ${gate.reached ? "home-gate-passed" : ""}`}
      data-gate-card
      data-gate-reached={gate.reached ? "yes" : "no"}
    >
      <header className="home-gate-head">
        <div>
          <h3>The real-money gate</h3>
        </div>
        <span
          className={`home-gate-chip ${gate.reached ? "home-gate-chip-passed" : ""}`}
          data-gate-chip
        >
          {gateChip(gate)}
        </span>
      </header>
      <p className="home-gate-line" data-gate-line>
        {gateLine(gate)}
      </p>
      {holdout ? (
        <div
          className="home-gate-holdout"
          data-gate-holdout
          data-gate-holdout-verdict={holdout.verdict ?? "unknown"}
        >
          <span
            className={`home-gate-holdout-chip ${
              confirmed ? "home-gate-holdout-chip-ok" : "home-gate-holdout-chip-weak"
            }`}
            data-gate-holdout-chip
          >
            {holdoutHeadline(holdout)}
          </span>
          <p data-gate-holdout-line>{holdoutLine(holdout)}</p>
          <p className="simple-hint" data-gate-holdout-note>
            {holdoutNote(holdout)}
          </p>
        </div>
      ) : (
        <p className="simple-hint" data-gate-holdout-missing>
          No unseen-coin holdout saved yet. Run python -m server.oos holdout.
        </p>
      )}
      <p className="simple-hint" data-gate-hint>
        Paper only. The gate is a bar, not a promise. Real money stays off until you turn it on.
      </p>
    </section>
  );
}
