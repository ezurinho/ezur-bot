import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { AutoRiskPreset } from "../api";
import { useStore } from "../store";
import { useToast } from "../toast";

/** Auto settings: the suggested preset is applied by itself when the app opens. */
export const AUTO_PRESET_KEY = "ezur.autoPreset";

export function readAutoPresetOn(): boolean {
  try {
    return window.localStorage.getItem(AUTO_PRESET_KEY) !== "off";
  } catch {
    return true;
  }
}

export function writeAutoPresetOn(on: boolean): void {
  try {
    window.localStorage.setItem(AUTO_PRESET_KEY, on ? "on" : "off");
  } catch {
    /* storage is optional */
  }
}

function shortNumber(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return String(Math.round(value * 100) / 100);
}

/**
 * The auto risk preset, on Start where the operator actually looks.
 *
 * The Settings card shows the reasons and the full grid before saving; this
 * strip repeats the proposal in one line so it is visible without a detour,
 * and saves it with the same POST the Settings card uses. Nothing is saved
 * until the button is pressed. A failed preview never hides or breaks the rest
 * of Start: the strip says why it is unavailable and stays out of the way.
 */
export function AutoPresetStrip() {
  const { refresh } = useStore();
  const { push } = useToast();
  const [preset, setPreset] = useState<AutoRiskPreset | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [applied, setApplied] = useState(false);
  const [autoOn, setAutoOn] = useState(readAutoPresetOn);
  const autoTried = useRef(false);

  const apply = useCallback(
    async (automatic = false) => {
      setBusy(true);
      setError(null);
      try {
        const result = await api.riskAutoApply();
        if (result?.preset) setPreset(result.preset);
        setApplied(true);
        push({
          title: automatic ? "Auto settings applied" : "Auto preset applied",
          detail: automatic
            ? "The suggested risk was applied automatically when the app opened."
            : "It is used in the next operation.",
          tone: "good",
        });
        refresh();
      } catch (cause) {
        const detail =
          cause instanceof Error && cause.message ? cause.message : "could not apply the auto preset";
        setError(detail);
        if (!automatic) push({ title: "Could not apply the auto preset", detail, tone: "bad" });
      } finally {
        setBusy(false);
      }
    },
    [push, refresh],
  );

  useEffect(() => {
    let alive = true;
    api
      .riskAutoPreview()
      .then((next) => {
        if (!alive) return;
        setPreset(next ?? null);
        setError(null);
        setLoaded(true);
        // Auto settings: apply the suggestion once, on open, when enabled.
        if (next && autoOn && !autoTried.current) {
          autoTried.current = true;
          void apply(true);
        }
      })
      .catch((cause: unknown) => {
        if (!alive) return;
        setError(cause instanceof Error && cause.message ? cause.message : "could not read the closed history");
        setLoaded(true);
      });
    return () => {
      alive = false;
    };
    // The preview runs once on mount; `apply` and `autoOn` are read at that moment.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleAuto = () => {
    const next = !autoOn;
    setAutoOn(next);
    writeAutoPresetOn(next);
  };

  if (!loaded) return null;
  if (!preset && error) {
    return (
      <section className="card start-auto start-auto-off" data-start-auto-off aria-label="auto preset">
        <p className="muted small" data-start-auto-error>
          auto preset unavailable · {error}
        </p>
      </section>
    );
  }
  if (!preset) return null;

  const firstReason = preset.reasons?.[0] ?? "";

  return (
    <section className="card start-auto" data-start-auto aria-label="auto preset">
      <div className="start-auto-body">
        <header className="start-auto-head">
          <h3>auto preset</h3>
          <span className="chip">from history</span>
        </header>
        <p className="start-auto-values" data-start-auto-values>
          <span>
            risk <b>{shortNumber(preset.risk_per_trade_pct)}%</b>
          </span>
          <span>
            daily loss <b>{shortNumber(preset.max_daily_loss_pct)}%</b>
          </span>
          <span>
            trades <b>{preset.max_trades_per_day}</b>/day
          </span>
          {preset.no_trade_after_consecutive_losses ? (
            <span>
              brake <b>{preset.no_trade_after_consecutive_losses}</b> losses
            </span>
          ) : null}
          {preset.cooldown_minutes ? (
            <span>
              cooldown <b>{preset.cooldown_minutes}</b> min
            </span>
          ) : null}
        </p>
        {firstReason ? (
          <p className="start-auto-why" data-start-auto-why>
            {firstReason}
          </p>
        ) : null}
        {error ? (
          <p className="tone-bad small" data-start-auto-error>
            {error}
          </p>
        ) : null}
      </div>
      <div className="start-auto-actions">
        <button
          type="button"
          className="btn btn-start"
          onClick={() => void apply(false)}
          disabled={busy}
          data-start-auto-apply
        >
          {busy ? "applying…" : applied ? "apply again" : "use this preset"}
        </button>
        {applied ? (
          <span className="muted small" data-start-auto-state>
            saved · used in the next operation
          </span>
        ) : (
          <span className="muted small">nothing is saved until you press it</span>
        )}
        <label className="start-auto-toggle muted small" title="Apply the suggested risk automatically when the app opens">
          <input type="checkbox" checked={autoOn} onChange={toggleAuto} data-start-auto-toggle />
          auto-apply on open
        </label>
      </div>
    </section>
  );
}
