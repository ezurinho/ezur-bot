import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { AutoModeResponse } from "../api";
import { useStore } from "../store";
import { useToast } from "../toast";

/** Local mirror of the saved mode, so the first paint never flickers. */
export const AUTO_MODE_KEY = "ezur.autoMode";

export function readAutoMode(): "auto" | "manual" {
  try {
    return window.localStorage.getItem(AUTO_MODE_KEY) === "manual" ? "manual" : "auto";
  } catch {
    return "auto";
  }
}

function writeAutoMode(mode: "auto" | "manual"): void {
  try {
    window.localStorage.setItem(AUTO_MODE_KEY, mode);
  } catch {
    /* storage is optional */
  }
}

function shortNumber(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return String(Math.round(value * 100) / 100);
}

/**
 * Manual | Auto risk mode on Start.
 *
 * The choice is saved in the server store, so it survives restarts and
 * updates: Auto stays Auto and re-tunes risk per trade, daily loss limit,
 * trades per day, brake and cooldown from the live closed history. There is
 * no "use this preset" button: in Auto the bot applies the values itself.
 */
export function AutoPresetStrip() {
  const { refresh } = useStore();
  const { push } = useToast();
  const [data, setData] = useState<AutoModeResponse | null>(null);
  const [mode, setMode] = useState<"auto" | "manual">(readAutoMode);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    Promise.resolve(api.autoMode?.())
      .then((next) => {
        if (!next) return;
        setData(next);
        setMode(next.mode);
        writeAutoMode(next.mode);
        setError(null);
      })
      .catch((cause: unknown) => {
        setError(cause instanceof Error && cause.message ? cause.message : "could not read the risk mode");
      });
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const choose = async (next: "auto" | "manual") => {
    if (busy || next === mode) return;
    setBusy(true);
    setError(null);
    const before = mode;
    setMode(next);
    try {
      const result = await api.setAutoMode(next);
      setData(result);
      writeAutoMode(result.mode);
      push({
        title: result.mode === "auto" ? "Auto mode on" : "Manual mode on",
        detail:
          result.mode === "auto"
            ? "The bot tunes risk, daily loss, trades per day, brake and cooldown from live results."
            : "Risk stays at the values you saved until you switch back to Auto.",
        tone: "good",
      });
      refresh();
    } catch (cause) {
      setMode(before);
      const detail = cause instanceof Error && cause.message ? cause.message : "could not save the risk mode";
      setError(detail);
      push({ title: "Could not change the risk mode", detail, tone: "bad" });
    } finally {
      setBusy(false);
    }
  };

  const risk = data?.risk_now;
  const changes = data?.changes ?? [];

  return (
    <section className="card start-auto" data-start-auto data-mode={mode} aria-label="risk mode">
      <div className="start-auto-body">
        <header className="start-auto-head">
          <h3>risk mode</h3>
          <div className="auto-mode-switch" role="group" aria-label="risk mode">
            <button
              type="button"
              className={mode === "manual" ? "on" : ""}
              aria-pressed={mode === "manual"}
              data-auto-mode-btn="manual"
              onClick={() => void choose("manual")}
              disabled={busy}
            >
              Manual
            </button>
            <button
              type="button"
              className={mode === "auto" ? "on" : ""}
              aria-pressed={mode === "auto"}
              data-auto-mode-btn="auto"
              onClick={() => void choose("auto")}
              disabled={busy}
            >
              Auto
            </button>
          </div>
        </header>

        {error ? (
          <p className="muted small" data-start-auto-error>
            risk mode unavailable · {error}
          </p>
        ) : null}

        {risk ? (
          <p className="start-auto-values" data-start-auto-values>
            <span>
              risk <b>{shortNumber(risk.risk_per_trade_pct)}%</b>
            </span>
            <span>
              daily loss <b>{shortNumber(risk.max_daily_loss_pct)}%</b>
            </span>
            <span>
              trades <b>{risk.max_trades_per_day}</b>/day
            </span>
          </p>
        ) : null}

        <p className="auto-mode-note" data-start-auto-state>
          {mode === "auto"
            ? "Auto is on: the bot re-tunes risk per trade, daily loss limit, trades per day, brake and cooldown from live results. Saved and remembered at open."
            : "Manual: you set the risk values. Auto changes nothing until you switch back."}
        </p>

        {mode === "auto" && changes.length > 0 ? (
          <ul className="auto-mode-last" data-start-auto-why>
            {changes.slice(0, 2).map((change) => (
              <li key={change.ts}>
                <span className="auto-mode-time">{change.ts.slice(11, 16)}</span>
                <span>{change.line}</span>
                <span className="muted small">{change.reasons[0]}</span>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </section>
  );
}
