import { useState } from "react";
import { moneyText, positionSize, ratioText, unitsText } from "../positionSize";

/**
 * Position size calculator on Start.
 *
 * Nothing is saved and no order is placed: it answers how many units fit the
 * configured risk budget for a given entry and stop. The equity and the risk
 * per trade come from the snapshot; entry, stop and target are the operator's.
 * A blank entry falls back to the live price when there is one.
 */
function parse(value: string): number | null {
  const trimmed = value.trim();
  if (trimmed === "") return null;
  const number = Number(trimmed.replace(",", "."));
  return Number.isFinite(number) ? number : null;
}

export function PositionSizer({
  equity,
  riskPct,
  price = null,
  symbol = null,
}: {
  equity: number | null;
  riskPct: number | null;
  price?: number | null;
  symbol?: string | null;
}) {
  const [entry, setEntry] = useState("");
  const [stop, setStop] = useState("");
  const [target, setTarget] = useState("");

  const entryValue = parse(entry) ?? (typeof price === "number" && price > 0 ? price : null);
  const result = positionSize({
    equity,
    riskPct,
    entry: entryValue,
    stop: parse(stop),
    target: parse(target),
  });
  const ready = result.valid;

  return (
    <section className="card position-sizer" data-position-sizer>
      <header className="card-header">
        <h3>Position size</h3>
        <span className="badge" data-position-sizer-budget>
          risk {typeof riskPct === "number" ? `${riskPct}%` : "—"} of{" "}
          {typeof equity === "number" ? moneyText(equity) : "—"}
        </span>
      </header>
      <div className="sizer-inputs">
        <label className="sizer-field">
          <span className="sizer-label">Entry{symbol ? ` · ${symbol}` : ""}</span>
          <input
            type="text"
            inputMode="decimal"
            value={entry}
            placeholder={typeof price === "number" && price > 0 ? String(price) : "0.00"}
            onChange={(event) => setEntry(event.target.value)}
            data-sizer-entry
          />
        </label>
        <label className="sizer-field">
          <span className="sizer-label">Stop</span>
          <input
            type="text"
            inputMode="decimal"
            value={stop}
            placeholder="stop price"
            onChange={(event) => setStop(event.target.value)}
            data-sizer-stop
          />
        </label>
        <label className="sizer-field">
          <span className="sizer-label">Target · optional</span>
          <input
            type="text"
            inputMode="decimal"
            value={target}
            placeholder="target price"
            onChange={(event) => setTarget(event.target.value)}
            data-sizer-target
          />
        </label>
      </div>
      {ready ? (
        <div className="sizer-grid" data-sizer-grid>
          <div className="sizer-cell" data-sizer-cell="units">
            <span className="sizer-label">Size</span>
            <strong className="sizer-value">{unitsText(result.units)} u</strong>
          </div>
          <div className="sizer-cell" data-sizer-cell="risk">
            <span className="sizer-label">Money at risk</span>
            <strong className="sizer-value">{moneyText(result.riskMoney)}</strong>
          </div>
          <div className="sizer-cell" data-sizer-cell="notional">
            <span className="sizer-label">Notional</span>
            <strong className="sizer-value">{moneyText(result.notional)}</strong>
          </div>
          <div className="sizer-cell" data-sizer-cell="distance">
            <span className="sizer-label">Stop distance</span>
            <strong className="sizer-value">
              {moneyText(result.stopDistance)} · {result.stopPct?.toFixed(2)}%
            </strong>
          </div>
          {result.rewardRisk !== null ? (
            <div className="sizer-cell" data-sizer-cell="reward">
              <span className="sizer-label">Reward at target</span>
              <strong className="sizer-value">
                {moneyText(result.rewardMoney)} · {ratioText(result.rewardRisk)}
              </strong>
            </div>
          ) : null}
        </div>
      ) : (
        <p className="muted small" data-position-sizer-note>
          {stop.trim() === ""
            ? "Enter a stop price to size the position."
            : result.reason}
        </p>
      )}
      <p className="muted small sizer-note">
        Size = risk budget / stop distance. Nothing is saved and no order is placed.
      </p>
    </section>
  );
}
