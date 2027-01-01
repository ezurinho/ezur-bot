import type { GateInfo } from "../gate";
import {
  coinLine,
  gateChip,
  gateLine,
  holdoutCoins,
  holdoutFunding,
  holdoutHeadline,
  holdoutLine,
  holdoutNote,
  nestedHeadline,
  nestedLine,
  nestedNote,
} from "../gate";

/** The real-money gate, the unseen-coin holdout and the nested walk-forward in one card. */
export function GateCard({ gate }: { gate: GateInfo | null }) {
  if (!gate) return null;
  const holdout = gate.holdout ?? null;
  const confirmed = holdout?.verdict === "confirmed";
  const coins = holdout ? holdoutCoins(holdout) : [];
  const nested = gate.nested ?? null;
  const nestedAccepted = nested?.verdict === "accepted";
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
          <p className="simple-hint" data-gate-holdout-funding>
            {holdoutFunding(holdout)}
          </p>
          {coins.length > 0 ? (
            <ul className="home-gate-coins" data-gate-holdout-coins>
              {coins.map((coin) => (
                <li key={coin.symbol} data-gate-holdout-coin={coin.symbol}>
                  {coinLine(coin)}
                </li>
              ))}
            </ul>
          ) : null}
          <p className="simple-hint" data-gate-holdout-note>
            {holdoutNote(holdout)}
          </p>
        </div>
      ) : (
        <p className="simple-hint" data-gate-holdout-missing>
          No unseen-coin holdout saved yet. Run python -m server.oos holdout.
        </p>
      )}
      {nested ? (
        <div
          className="home-gate-nested"
          data-gate-nested
          data-gate-nested-verdict={nested.verdict ?? "unknown"}
        >
          <span
            className={`home-gate-holdout-chip ${
              nestedAccepted ? "home-gate-holdout-chip-ok" : "home-gate-holdout-chip-weak"
            }`}
            data-gate-nested-chip
          >
            {nestedHeadline(nested)}
          </span>
          <p data-gate-nested-line>{nestedLine(nested)}</p>
          <p className="simple-hint" data-gate-nested-note>
            {nestedNote(nested)}
          </p>
        </div>
      ) : null}
      <p className="simple-hint" data-gate-hint>
        Paper only. The gate is a bar, not a promise. Real money stays off until you turn it on.
      </p>
    </section>
  );
}
