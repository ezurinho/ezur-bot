import { useEffect, useState, type CSSProperties } from "react";
import { api } from "../api";
import { useUiMode } from "../mode";
import { useToast } from "../toast";
import { useStore } from "../store";
import { effectiveRiskNote } from "../effectiveRisk";
import { useTheme } from "../theme";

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

/** 0.25 → "0.25": the control value stays exact for the input. */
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
  const { theme, setTheme } = useTheme();
  const rgbOn = theme === "rgb";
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
      setMessage("Saved. It applies from the next trade.");
      push({ title: "Settings saved", detail: "They apply from the next trade.", tone: "good" });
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
          label: "How much to risk on each trade",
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
          label:"Maximum trades per day",
          help:"A cap so the bot does not trade too much. Fewer trades also means fewer fees.",
          unit:"ops",
          step:"1",
        },
      ]
    : [];

  return (
    <div className="page simple home-settings">
      <span className="simple-label">Essential</span>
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
            const min = Math.min(floor, numeric);
            const max = Math.max(ceiling, Math.ceil(numeric));
            const fill = max > min ? Math.min(100, Math.max(0, ((numeric - min) / (max - min)) * 100)) : 0;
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
                  min={min}
                  max={max}
                  step={row.step}
                  value={fields[row.key]}
                  style={{ "--fill": `${fill}%` } as CSSProperties}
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

      <section className="card simple-rgb" data-rgb-card>
        <header className="card-header">
          <h3>RGB accent</h3>
          <span className="chip">{rgbOn ? "cycling" : "off"}</span>
        </header>
        <p className="simple-hint">
          The accent hue cycles through the whole spectrum across the screen. It freezes when Windows asks for
          reduced motion.
        </p>
        <button
          type="button"
          role="switch"
          aria-checked={rgbOn}
          aria-label="RGB accent"
          className="home-switch"
          data-rgb-toggle
          onClick={() => setTheme(rgbOn ? "wraith" : "rgb")}
        >
          <span className="home-switch-thumb" aria-hidden="true" />
        </button>
      </section>

      <section className="card">
        <header className="card-header">
          <h3>What this bot doesn't do</h3>
        </header>
        <ul className="simple-facts">
          <li>It does not use real money. It trades on paper with real market prices.</li>
          <li>
            Does not guarantee profits. The default 4h channel trend preset was positive on seven years of BTC 4h paper
            backtests after fees, but most trades are small losses and past results never promise future ones.
          </li>
          <li>It is not financial advice. If you do not understand a trade, do not take it.</li>
        </ul>
      </section>
    </div>
  );
}