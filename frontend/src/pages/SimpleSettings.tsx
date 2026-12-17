import { useEffect, useState } from "react";
import { api, type AutoRiskPreset } from "../api";
import { useUiMode } from "../mode";
import { useToast } from "../toast";
import { useStore } from "../store";
import { effectiveRiskNote } from "../effectiveRisk";

interface Fields {
  risk_per_trade_pct: string;
  max_daily_loss_pct: string;
  max_trades_per_day: string;
}

const DEFAULTS: Fields = {
  risk_per_trade_pct: "1",
  max_daily_loss_pct: "3",
  max_trades_per_day: "3",
};

/**
 * Three knobs, in words a beginner can act on.
 *
 * The advanced page has more of the engine's limits and the raw configuration;
 * this one exposes only the three numbers that change what a beginner will
 * actually experience, and explains each in one sentence. Values still go
 * through the same validated PUT /api/config: a bad number is rejected by the
 * server, not by the form.
 */
/**
 * Risk support uses real equity, not a fixed 25,000.
 *
 * The engine measures the current money in the account, regardless of the figure
 * that teaches this phrase must come from that same base: with 25,000 initials and
 * 24,416 now, “1% is 250” is no longer what you risk. Without data, it is explained
 * without inventing a number.
 */
export function riskHelp(pct: number, equity: number | null): string {
  const base = "Percentage of the current money in the account that you can lose if the stop is triggered.";
  if (equity === null || !Number.isFinite(equity) || equity <= 0) return base;
  const amount = ((equity * pct) / 100).toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });
  // The control can land between whole percentages. A range keeps the text
  // whole while the money amount still uses the exact risk.
  let shownPct = `At ${Math.round(pct)}%`;
  if (pct > 0 && pct < 1) shownPct = "Below 1%";
  else if (pct % 1 !== 0) shownPct = `Between ${Math.floor(pct)}% and ${Math.ceil(pct)}%`;
  return `${base} ${shownPct} of ${equity.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })} that is ${amount}.`;
}

/** 0.25 → «0.25» in Spanish: the control value remains on point for the input. */
function shownNumber(raw: string): string {
  const value = Number(raw);
  return Number.isFinite(value)
    ? value.toLocaleString(undefined, { maximumFractionDigits: 2 })
    : raw;
}

export function SimpleSettings() {
  const [autostart, setAutostart] = useState<{ supported: boolean; enabled: boolean } | null>(null);
  const [autoStartBusy, setAutoStartBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.resolve(api.autostart?.())
      .then((next) => {
        if (alive && next) setAutostart({ supported: Boolean(next.supported), enabled: Boolean(next.enabled) });
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  const toggleAutostart = async () => {
    if (!autostart || autoStartBusy) return;
    setAutoStartBusy(true);
    try {
      const next = await api.setAutostart(!autostart.enabled);
      setAutostart({ supported: Boolean(next.supported), enabled: Boolean(next.enabled) });
    } catch {
      /* a restricted registry keeps the switch where it was */
    } finally {
      setAutoStartBusy(false);
    }
  };

  const { setMode } = useUiMode();
  const { push } = useToast();
  const { snapshot } = useStore();
  const equity = snapshot?.risk.equity ?? null;
  const effectiveRisk = snapshot?.risk.limits.risk_per_trade_pct;
  // Without the server configuration the form is not painted: some sliders
  // with example values ​​they are read as the real ones and "Save" would write them.
  const [fields, setFields] = useState<Fields | null>(null);
  const effectiveNote = fields
    ? effectiveRiskNote(fields.risk_per_trade_pct, effectiveRisk)
    : null;
  const [loadError, setLoadError] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [autoPreset, setAutoPreset] = useState<AutoRiskPreset | null>(null);
  const [autoError, setAutoError] = useState<string | null>(null);
  const [autoBusy, setAutoBusy] = useState(false);

  // Preview the auto preset from the closed history. Nothing is saved until the
  // operator presses the button; a failure here never blocks the manual form.
  useEffect(() => {
    let alive = true;
    api
      .riskAutoPreview()
      .then((preset) => {
        if (!alive) return;
        setAutoPreset(preset);
        setAutoError(null);
      })
      .catch((cause: unknown) => {
        if (!alive) return;
        setAutoError((cause as Error).message || "Could not read the closed history.");
      });
    return () => {
      alive = false;
    };
  }, []);

  const applyAuto = async () => {
    setAutoBusy(true);
    setAutoError(null);
    setMessage(null);
    try {
      const result = await api.riskAutoApply();
      const saved = (result?.config?.risk ?? {}) as Record<string, unknown>;
      if (
        typeof saved.risk_per_trade_pct === "number" &&
        typeof saved.max_daily_loss_pct === "number" &&
        typeof saved.max_trades_per_day === "number"
      ) {
        setFields({
          risk_per_trade_pct: String(saved.risk_per_trade_pct),
          max_daily_loss_pct: String(saved.max_daily_loss_pct),
          max_trades_per_day: String(saved.max_trades_per_day),
        });
      }
      if (result?.preset) setAutoPreset(result.preset);
      setMessage("Auto preset applied. It is used in the next operation.");
      push({
        title: "Auto preset applied",
        detail: "It is used in the next operation.",
        tone: "good",
      });
    } catch (cause) {
      const detail = (cause as Error).message || "Could not apply the auto preset.";
      setAutoError(detail);
      push({ title: "Could not apply the auto preset", detail, tone: "bad" });
    } finally {
      setAutoBusy(false);
    }
  };

  useEffect(() => {
    let alive = true;
    api
      .config()
      .then((payload) => {
        if (!alive) return;
        const risk = (payload.risk ?? {}) as Record<string, unknown>;
        setFields({
          risk_per_trade_pct: String(risk.risk_per_trade_pct ?? DEFAULTS.risk_per_trade_pct),
          max_daily_loss_pct: String(risk.max_daily_loss_pct ?? DEFAULTS.max_daily_loss_pct),
          max_trades_per_day: String(risk.max_trades_per_day ?? DEFAULTS.max_trades_per_day),
        });
        setLoadError(false);
      })
      .catch(() => {
        if (alive) setLoadError(true);
      });
    return () => {
      alive = false;
    };
  }, []);

  const save = async () => {
    if (fields === null) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await api.patchConfig({
        risk: {
          risk_per_trade_pct: Number(fields.risk_per_trade_pct),
          max_daily_loss_pct: Number(fields.max_daily_loss_pct),
          max_trades_per_day: Number(fields.max_trades_per_day),
        },
      });
      // The answer is the configuration that was saved: if the server
      // normalizes a figure, the screen shows that and not the one that was written.
      const saved = (updated?.risk ?? {}) as Record<string, unknown>;
      if (
        typeof saved.risk_per_trade_pct === "number" &&
        typeof saved.max_daily_loss_pct === "number" &&
        typeof saved.max_trades_per_day === "number"
      ) {
        setFields({
          risk_per_trade_pct: String(saved.risk_per_trade_pct),
          max_daily_loss_pct: String(saved.max_daily_loss_pct),
          max_trades_per_day: String(saved.max_trades_per_day),
        });
      }
      setMessage("Saved. It is applied in the following operation.");
      push({ title: "Saved Settings", detail: "They are applied in the following operation.", tone: "good" });
    } catch (cause) {
      const detail = (cause as Error).message;
      setError(detail);
      push({ title: "Could not save", detail, tone: "bad" });
    } finally {
      setBusy(false);
    }
  };

  const rows: { key: keyof Fields; label: string; help: string; unit: string; step: string }[] = fields
    ? [
        {
          key: "risk_per_trade_pct",
          label: "How much to risk in each operation",
          help: riskHelp(Number(fields.risk_per_trade_pct), equity),
          unit: "%",
          step: "0.25",
        },
        {
          key: "max_daily_loss_pct",
          label: "How much can you lose in a day",
          // The restart time depends on the session template; say
          // "00:00 UTC" would simply be false outside of the CRYPTO24 template.
          help: "If the day's losses reach this number, the bot stops opening trades until the next session begins.",
          unit:"%",
          // The step has to find the real value of the server: with 0.5 from
          // 0.25 3% of the motor fell outside the grid and the control showed 3.25.
          step:"0.25",
        },
        {
          key:"max_trades_per_day",
          label:"Maximum operations per day",
          help:"A limit to not overoperate. Fewer transactions also means fewer commissions.",
          unit:"ops",
          step:"1",
        },
      ]
    : [];

  return (
    <div className="page simple">
      <h2>Settings</h2>
      <p className="simple-lead">
        Only what's important. If you want more control, upgrade to advanced mode.
      </p>

      <section className="card simple-settings">
        {fields === null ? (
          <p className={loadError ?"tone-bad small":"muted small"}>
            {loadError
              ?"Could not read the current bot configuration. Without that information, save would write numbers that are not yours.":"Reading the current bot configuration…"}
          </p>
        ) : (
          rows.map((row) => {
            const numeric = Number(fields[row.key]) || 0;
            const floor = row.key ==="max_trades_per_day"? 1 : 0.25;
            const ceiling = row.key ==="max_trades_per_day"? 20 : 10;
            return (
              <label key={row.key} className="simple-field">
                <span className="simple-field-head">
                  <b>{row.label}</b>
                  <span className="simple-unit">
                    {shownNumber(fields[row.key])} {row.unit}
                  </span>
                </span>
                <input
                  type="range"name={row.key}
                  // The usual range is 1–20 (or 0.25–10%); if the engine already runs
                  // outside of it, the control stretches to that value instead of
                  // paint the knob at the top with another number written next to it.
                  min={Math.min(floor, numeric)}
                  max={Math.max(ceiling, Math.ceil(numeric))}
                  step={row.step}
                  value={fields[row.key]}
                  onChange={(event) => setFields({ ...fields, [row.key]: event.target.value })}
                  data-simple-input
                />
                <span className="simple-hint">{row.help}</span>
              </label>
            );
          })
        )}

        {effectiveNote ? (
          <p className="simple-hint"data-effective-risk>
            {effectiveNote}
          </p>
        ) : null}

        <div className="button-row">
          <button
            type="button"className="btn btn-start"onClick={save}
            disabled={busy || fields === null}
          >
            {busy ?"Saving…":"Save settings"}
          </button>
          <button type="button"className="btn btn-ghost"onClick={() => setMode("advanced")}>
            Advanced mode
          </button>
        </div>
        {message ? <p className="tone-good small">{message}</p> : null}
        {error ? <p className="tone-bad small">{error}</p> : null}
      </section>

      <section className="card simple-auto" data-autostart>
        <header className="card-header">
          <h3>start with Windows</h3>
          <span className="chip">{autostart ? (autostart.supported ? (autostart.enabled ? "on" : "off") : "not on this system") : "…"}</span>
        </header>
        <p className="simple-hint">
          One entry in the Windows logon list. The app comes back by itself after a crash or a reboot;
          if it is already running, the second copy does nothing.
        </p>
        <button
          type="button"
          className="btn btn-ghost"
          data-autostart-toggle
          disabled={!autostart || !autostart.supported || autoStartBusy}
          onClick={() => void toggleAutostart()}
        >
          {autoStartBusy ? "Saving…" : autostart?.enabled ? "Turn off" : "Turn on"}
        </button>
      </section>

      <section className="card simple-auto" data-auto-preset>
        <header className="card-header">
          <h3>auto preset</h3>
          {autoPreset ? <span className="chip">from history</span> : null}
        </header>
        <p className="simple-hint">
          Reads the closed history: win rate, expectancy, drawdown, losing streak and how spread
          out the results are. It chooses risk per trade, the daily loss limit, the number of trades
          and the loss brake. Nothing is saved until you press the button.
        </p>
        {autoError ? (
          <p className="tone-bad small" data-auto-error>
            {autoError}
          </p>
        ) : null}
        {autoPreset === null && autoError === null ? (
          <p className="muted small">Reading the closed history…</p>
        ) : null}
        {autoPreset ? (
          <>
            <dl className="auto-grid">
              <div className="auto-cell">
                <dt>risk per trade</dt>
                <dd>{shownNumber(String(autoPreset.risk_per_trade_pct))}%</dd>
              </div>
              <div className="auto-cell">
                <dt>daily loss limit</dt>
                <dd>{shownNumber(String(autoPreset.max_daily_loss_pct))}%</dd>
              </div>
              <div className="auto-cell">
                <dt>trades per day</dt>
                <dd>{autoPreset.max_trades_per_day}</dd>
              </div>
              <div className="auto-cell">
                <dt>brake after losses</dt>
                <dd>{autoPreset.no_trade_after_consecutive_losses || "off"}</dd>
              </div>
              <div className="auto-cell">
                <dt>cooldown</dt>
                <dd>{autoPreset.cooldown_minutes ? `${autoPreset.cooldown_minutes} min` : "off"}</dd>
              </div>
            </dl>
            <ul className="auto-reasons">
              {(autoPreset.reasons ?? []).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
            <div className="button-row">
              <button
                type="button"
                className="btn btn-start"
                onClick={applyAuto}
                disabled={autoBusy}
                data-auto-apply
              >
                {autoBusy ? "Applying…" : "use this preset"}
              </button>
            </div>
          </>
        ) : null}
      </section>

      <section className="card">
        <header className="card-header">
          <h3>What this bot doesn't do</h3>
        </header>
        <ul className="simple-facts">
          <li>It does not move real money: it operates on paper, with real market prices.</li>
          <li>Does not guarantee profits. The included strategy is intentionally unvalidated.</li>
          <li>It is not financial advice. If you don't understand an operation, you wouldn't do it.</li>
        </ul>
      </section>
    </div>
  );
}