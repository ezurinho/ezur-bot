import { useEffect, useState } from "react";
import { api } from "../api";
import { useToast } from "../toast";
import { useStore } from "../store";
import { KvPanel } from "../components/KvPanel";
import { effectiveRiskNote } from "../effectiveRisk";

function kv(
  label: string,
  value: number | string | boolean | null,
  tone: "neutral" | "good" | "bad" | "warn" = "neutral",
  format: "text" | "number" = "text",
) {
  return { label, value, format, unit: null, tone, group: null } as const;
}

const TABS = ["instruments", "strategy", "risk", "schedule", "live", "advanced"] as const;
type Tab = (typeof TABS)[number];

const TAB_LABELS: Record<Tab, string> = {
  instruments: "Instruments",
  strategy: "Strategy",
  risk: "Risk",
  schedule: "Schedule",
  live: "Live",
  advanced: "Advanced",
};

type ParamDef = {
  type?: string;
  title?: string;
  description?: string;
  default?: unknown;
};

/**
 * The form starts with the values that the engine uses now, not with the
 * scheme defaults: show the default when the engine runs with something else
 * turns the screen into a lie about what is happening.
 */
export function paramsForm(
  properties: Record<string, ParamDef> | undefined,
  current: Record<string, unknown> | undefined,
): Record<string, string> {
  const form: Record<string, string> = {};
  for (const [name, def] of Object.entries(properties ?? {})) {
    const value = current?.[name] ?? def.default;
    form[name] = value === undefined || value === null ? "" : String(value);
  }
  return form;
}

/**
 * The payload that the engine understands. An empty field retains the current value:
 * omitting it would let Pydantic set the default schema and operator
 * you would see another number than the one you left written. The decimal point is accepted because the
 *form is from here.
 */
export function paramsPayload(
  properties: Record<string, ParamDef> | undefined,
  form: Record<string, string>,
  current: Record<string, unknown> | undefined,
): Record<string, number | string> {
  const payload: Record<string, number | string> = {};
  for (const [name, def] of Object.entries(properties ?? {})) {
    const raw = (form[name] ?? "").trim();
    const source = raw !== "" ? raw.replace(",", ".") : current?.[name];
    if (source === undefined || source === null || source === "") continue;
    payload[name] =
      def.type === "integer" || def.type === "number" ? Number(source) : String(source);
  }
  return payload;
}

function strategyParams(config: Record<string, unknown> | null): Record<string, unknown> | undefined {
  const strategy = config?.strategy as Record<string, unknown> | undefined;
  const params = strategy?.params;
  return params && typeof params === "object" ? (params as Record<string, unknown>) : undefined;
}

/**
 * The complete record of an instrument as saved by the server.
 *
 * `snapshot.instruments` does not include the square or the session template, alas
 * the table is painted from the configuration: it is what will actually be saved.
 */
export interface InstrumentDraft {
  symbol: string;
  role: "primary" | "context";
  venue_symbol: string | null;
  enabled: boolean;
  tick_size: number;
  tick_value: number;
  point_value: number | null;
  currency: string;
  decimals: number;
  session_template: string;
}

export function instrumentsFromConfig(
  config: Record<string, unknown> | null,
): InstrumentDraft[] | null {
  const group = config?.instruments as { items?: unknown } | undefined;
  return Array.isArray(group?.items) ? (group.items as InstrumentDraft[]) : null;
}

/**
 * New instrument from the primary one.
 *
 * The contract (tick, tick value, decimals, currency and template) is copied
 * from the primary because there is no other source: only the primary executes orders, and
 * that as long as this remains in context, those numbers do not move money.
 * Returns the reason in text when the symbol does not work, so as not to save anything.
 */
export function withContextInstrument(
  items: InstrumentDraft[],
  symbol: string,
  venue: string,
): { items: InstrumentDraft[] } | { error: string } {
  const clean = symbol.trim();
  if (clean === "") return { error: "Write the symbol of the instrument." };
  if (items.some((item) => item.symbol.toUpperCase() === clean.toUpperCase())) {
    return { error: `An instrument with symbol ${clean} already exists.` };
  }
  const primary = items.find((item) => item.role === "primary");
  if (!primary) return { error: "There is no primary instrument to copy the contract to." };
  const item: InstrumentDraft = {
    ...primary,
    symbol: clean,
    role: "context",
    venue_symbol: venue.trim() === "" ? null : venue.trim(),
    enabled: true,
  };
  return { items: [...items, item] };
}

interface RiskFields {
  risk_per_trade_pct: string;
  max_daily_loss_pct: string;
  max_trades_per_day: string;
  max_units_per_trade: string;
  cooldown_minutes: string;
  no_trade_after_consecutive_losses: string;
  loss_streak_cooldown_min: string;
}

interface ScheduleFields {
  trade_window_start: string;
  trade_window_end: string;
  session_close_time: string;
}

const RISK_LABELS: Record<keyof RiskFields, string> = {
  risk_per_trade_pct: "Risk per operation (%)",
  max_daily_loss_pct: "Maximum daily loss (%)",
  max_trades_per_day: "Maximum operations per day",
  max_units_per_trade: "Maximum units per operation",
  cooldown_minutes: "Cooldown after exit (min)",
  no_trade_after_consecutive_losses: "Brake after N consecutive stalls (0 = no brake)",
  loss_streak_cooldown_min: "Streak brake duration (0 = until next session)",
};

const SCHEDULE_LABELS: Record<keyof ScheduleFields, string> = {
  trade_window_start: "Start of input window",
  trade_window_end: "End of ticket window",
  session_close_time: "Logout",
};

export interface SizingFields {
  sizing: string;
  target_vol_annual: string;
  kelly_fraction: string;
  short_risk_factor: string;
  max_gross_leverage: string;
}

export const SIZING_MODES = ["fixed_fractional", "vol_target", "kelly"] as const;

/** The sizing form opens with the values the engine uses now. */
export function sizingForm(riskGroup: Record<string, unknown> | undefined): SizingFields {
  const group = riskGroup ?? {};
  const target = group.target_vol_annual;
  const leverage = group.max_gross_leverage;
  return {
    sizing: String(group.sizing ?? "fixed_fractional"),
    target_vol_annual:
      target === null || target === undefined ? "" : String(Number(target) * 100),
    kelly_fraction: String(group.kelly_fraction ?? 0.5),
    short_risk_factor: String(group.short_risk_factor ?? 1),
    max_gross_leverage:
      leverage === null || leverage === undefined ? "" : String(leverage),
  };
}

/**
 * The sizing patch. Target volatility is written in percent on the screen and
 * stored as a fraction; an empty target or leverage is null (off), not zero.
 */
export function sizingPayload(form: SizingFields): {
  error: string | null;
  patch: Record<string, unknown>;
} {
  if (!(SIZING_MODES as readonly string[]).includes(form.sizing)) {
    return { error: "Pick a sizing mode.", patch: {} };
  }
  const number = (
    raw: string,
    label: string,
    min: number,
    max: number,
    allowEmpty = false,
  ): number | null | string => {
    const text = raw.trim().replace(",", ".");
    if (text === "") return allowEmpty ? null : `${label} is empty.`;
    const value = Number(text);
    if (!Number.isFinite(value)) return `${label} is not a number.`;
    if (value < min || value > max) return `${label} must be between ${min} and ${max}.`;
    return value;
  };
  const vol = number(form.target_vol_annual, "Target volatility (%)", 0.1, 300, true);
  if (typeof vol === "string") return { error: vol, patch: {} };
  const kelly = number(form.kelly_fraction, "Kelly fraction", 0, 1);
  if (typeof kelly === "string") return { error: kelly, patch: {} };
  const short = number(form.short_risk_factor, "Short risk factor", 0.01, 2);
  if (typeof short === "string") return { error: short, patch: {} };
  const leverage = number(form.max_gross_leverage, "Max gross leverage", 0.01, 100, true);
  if (typeof leverage === "string") return { error: leverage, patch: {} };
  if (form.sizing === "vol_target" && vol === null) {
    return { error: "Vol target needs a target volatility (%).", patch: {} };
  }
  return {
    error: null,
    patch: {
      sizing: form.sizing,
      target_vol_annual: vol === null ? null : vol / 100,
      kelly_fraction: kelly,
      short_risk_factor: short,
      max_gross_leverage: leverage,
    },
  };
}

/**
 * An empty field is not a zero.
 *
 * `Number("")` is 0, and saving 0 there is not a no-op: leave the bot without
 * operations or without loss margin. The missing field is named instead of
 * write a number that the operator did not write.
 */
export function numericError(
  fields: object,
  labels: Record<string, string>,
): string | null {
  for (const [key, raw] of Object.entries(fields) as [string, string][]) {
    const label = labels[key] ?? key;
    const value = raw.trim().replace(",", ".");
    if (value === "") return `"${label}" is empty: enter a value before saving.`;
    const number = Number(value);
    if (!Number.isFinite(number)) return `"${label}" is not a number.`;
    if (number < 0) return `"${label}" cannot be negative.`;
  }
  return null;
}

/** The engine starts these hours with ":" when deciding: a poorly written time stops it. */
export function scheduleError(
  fields: object,
  labels: Record<string, string>,
): string | null {
  for (const [key, raw] of Object.entries(fields) as [string, string][]) {
    const label = labels[key] ?? key;
    const match = /^(\d{1,2}):(\d{2})$/.exec(raw.trim());
    if (!match) return `"${label}" must be HH:MM (for example 09:30).`;
    const hours = Number(match[1]);
    const minutes = Number(match[2]);
    if (hours > 23 || minutes > 59) return `"${label}" is not a valid time (00:00–23:59).`;
  }
  return null;
}

export function ConfigPage() {
  const { push } = useToast();
  const { snapshot } = useStore();
  const [testing, setTesting] = useState(false);
  const [alertForm, setAlertForm] = useState({
    enabled: false,
    url: "",
    min_level: "warn",
    telegram_token: "",
    telegram_chat: "",
    discord_url: "",
  });
  const [alertDirty, setAlertDirty] = useState(false);
  const [live, setLive] = useState<Awaited<ReturnType<typeof api.liveStatus>> | null>(null);
  const [liveBusy, setLiveBusy] = useState(false);
  const [tab, setTab] = useState<Tab>("instruments");
  const [config, setConfig] = useState<Record<string, unknown> | null>(null);
  const [schema, setSchema] = useState<Awaited<ReturnType<typeof api.strategySchema>> | null>(
    null,
  );
  const [paramForm, setParamForm] = useState<Record<string, string> | null>(null);
  const [paramDirty, setParamDirty] = useState(false);
  const [risk, setRisk] = useState<RiskFields | null>(null);
  const [sizing, setSizing] = useState<SizingFields>(sizingForm(undefined));
  const [schedule, setSchedule] = useState<ScheduleFields | null>(null);
  const [newSymbol, setNewSymbol] = useState("");
  const [newVenue, setNewVenue] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<Awaited<ReturnType<typeof api.alerts>> | null>(
    null,
  );

  const sendTestAlert = async () => {
    setTesting(true);
    try {
      const result = await api.alertsTest();
      const partial = result.sent && Boolean(result.reason);
      push({
        title: result.sent
          ? partial
            ? "Alert partially delivered"
            : "Test alert delivered"
          : "The alert did not arrive",
        detail:
          result.reason ??
          (result.sent ? "The alert was delivered to all active channels." : "without reason"),
        tone: result.sent ? (partial ? "warn" : "good") : "bad",
      });
      const refreshed = await api.alerts();
      setAlerts(refreshed);
    } catch (cause) {
      push({ title: "Could not test alert", detail: (cause as Error).message, tone: "bad" });
    } finally {
      setTesting(false);
    }
  };

  useEffect(() => {
    let alive = true;
    api
      .alerts()
      .then((payload) => {
        if (alive) setAlerts(payload);
      })
      .catch(() => {
        /* the alert panel is informative: if it fails, it doesn't break the page */
      });
    return () => {
      alive = false;
    };
  }, [tab]);

  useEffect(() => {
    api
      .config()
      .then((payload) => {
        setConfig(payload);
        const riskGroup = payload.risk as Record<string, unknown> | undefined;
        if (riskGroup) {
          setRisk({
            risk_per_trade_pct: String(riskGroup.risk_per_trade_pct ?? ""),
            max_daily_loss_pct: String(riskGroup.max_daily_loss_pct ?? ""),
            max_trades_per_day: String(riskGroup.max_trades_per_day ?? ""),
            max_units_per_trade: String(riskGroup.max_units_per_trade ?? ""),
            cooldown_minutes: String(riskGroup.cooldown_minutes ?? ""),
            no_trade_after_consecutive_losses: String(
              riskGroup.no_trade_after_consecutive_losses ?? "",
            ),
            loss_streak_cooldown_min: String(riskGroup.loss_streak_cooldown_min ?? ""),
          });
          setSizing(sizingForm(riskGroup));
          setSchedule({
            trade_window_start: String(riskGroup.trade_window_start ?? ""),
            trade_window_end: String(riskGroup.trade_window_end ?? ""),
            session_close_time: String(riskGroup.session_close_time ?? ""),
          });
        }
      })
      .catch((cause: Error) => setError(cause.message));
    api
      .strategySchema()
      .then((payload) => setSchema(payload))
      .catch(() => undefined);
  }, []);

  const save = async (patch: Record<string, unknown>, done: string) => {
    setError(null);
    setMessage(null);
    try {
      const updated = await api.patchConfig(patch);
      setConfig(updated);
      setMessage(done);
      return updated;
    } catch (cause) {
      setError((cause as Error).message);
      return null;
    }
  };

  const strategyProperties = (schema?.params_schema?.properties ?? undefined) as
    | Record<string, ParamDef>
    | undefined;

  useEffect(() => {
    if (!schema || !config || paramDirty) return;
    setParamForm(paramsForm(strategyProperties, strategyParams(config)));
  }, [schema, config, paramDirty, strategyProperties]);

  const saveParams = async () => {
    const payload = paramsPayload(strategyProperties, paramForm ?? {}, strategyParams(config));
    const updated = await save({ strategy: { params: payload } }, "Parameters saved and applied");
    if (updated) {
      setParamDirty(false);
      setParamForm(paramsForm(strategyProperties, strategyParams(updated)));
    }
  };

  useEffect(() => {
    if (tab !== "live") return;
    let alive = true;
    api
      .liveStatus()
      .then((payload) => {
        if (alive) setLive(payload);
      })
      .catch(() => {
        if (alive) setLive(null);
      });
    return () => {
      alive = false;
    };
  }, [tab]);

  const toggleKill = async (on: boolean) => {
    setLiveBusy(true);
    try {
      if (on) await api.liveKill();
      else await api.liveKillOff();
      setLive(await api.liveStatus());
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setLiveBusy(false);
    }
  };

  useEffect(() => {
    if (!config || alertDirty) return;
    const alerts = (config.alerts ?? {}) as Record<string, unknown>;
    setAlertForm({
      enabled: Boolean(alerts.enabled),
      url: String(alerts.webhook_url ?? ""),
      min_level: String(alerts.min_level ?? "warn"),
      telegram_token: String(alerts.telegram_bot_token ?? ""),
      telegram_chat: String(alerts.telegram_chat_id ?? ""),
      discord_url: String(alerts.discord_webhook_url ?? ""),
    });
  }, [config, alertDirty]);

  const saveAlerts = async () => {
    await save(
      {
        alerts: {
          enabled: alertForm.enabled,
          webhook_url: alertForm.url.trim(),
          min_level: alertForm.min_level,
          telegram_bot_token: alertForm.telegram_token.trim(),
          telegram_chat_id: alertForm.telegram_chat.trim(),
          discord_webhook_url: alertForm.discord_url.trim(),
        },
      },
      "Alerts saved and applied",
    );
    setAlertDirty(false);
    try {
      setAlerts(await api.alerts());
    } catch {
      /* the panel will be refreshed on the next visit */
    }
  };

  const instrumentItems = instrumentsFromConfig(config);
  const riskNote = risk
    ? effectiveRiskNote(risk.risk_per_trade_pct, snapshot?.risk.limits.risk_per_trade_pct)
    : null;

  const saveRisk = () => {
    if (!risk) return;
    const problem = numericError(risk, RISK_LABELS);
    if (problem) {
      setMessage(null);
      setError(problem);
      return;
    }
    const patch = Object.fromEntries(
      Object.entries(risk).map(([key, value]) => [key, Number(value.trim().replace(",", "."))]),
    );
    void save({ risk: patch }, "Saved and applied risk");
  };

  const saveSizing = () => {
    const result = sizingPayload(sizing);
    if (result.error) {
      setMessage(null);
      setError(result.error);
      return;
    }
    void save({ risk: result.patch }, "Sizing saved and applied");
  };

  const saveSchedule = () => {
    if (!schedule) return;
    const problem = scheduleError(schedule, SCHEDULE_LABELS);
    if (problem) {
      setMessage(null);
      setError(problem);
      return;
    }
    const patch = Object.fromEntries(
      Object.entries(schedule).map(([key, value]) => [key, value.trim()]),
    );
    void save({ risk: patch }, "Schedule saved and applied");
  };

  const addInstrument = async () => {
    if (!instrumentItems) return;
    const result = withContextInstrument(instrumentItems, newSymbol, newVenue);
    if ("error" in result) {
      setMessage(null);
      setError(result.error);
      return;
    }
    const symbol = newSymbol.trim();
    const updated = await save(
      { instruments: { items: result.items } },
      `${symbol} added as context. The feed restarts with the new list.`,
    );
    if (updated) {
      setNewSymbol("");
      setNewVenue("");
    }
  };

  const removeInstrument = async (symbol: string) => {
    if (!instrumentItems) return;
    const target = instrumentItems.find((item) => item.symbol === symbol);
    if (!target || target.role === "primary") return;
    await save(
      { instruments: { items: instrumentItems.filter((item) => item.symbol !== symbol) } },
      `${symbol} removed. The feed restarts with the new list.`,
    );
  };

  return (
    <div className="page">
      <h2 className="page-title">Configuration</h2>
      <div className="button-row">
        {TABS.map((value) => (
          <button
            key={value}
            type="button"
            className={value === tab ? "btn active" : "btn"}
            onClick={() => setTab(value)}
          >
            {TAB_LABELS[value]}
          </button>
        ))}
      </div>
      {error ? <p className="tone-bad">{error}</p> : null}
      {message ? <p className="tone-good">{message}</p> : null}

      {tab === "instruments" ? (
        <section className="card">
          <header className="card-header">
            <h3>Instruments</h3>
            <span className="muted small">
              {instrumentItems ? instrumentItems.length : "—"}
            </span>
          </header>
          {instrumentItems === null ? (
            <p className="muted small">
              {error
                ? "Could not read instrument settings."
                : "Reading the instrument configuration…"}
            </p>
          ) : (
            <>
              <table className="symbols-table">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Exchange</th>
                    <th>Role</th>
                    <th>Template</th>
                    <th>Tick</th>
                    <th>Tick value</th>
                    <th>Decimals</th>
                    <th>Currency</th>
                    <th aria-label="Remove" />
                  </tr>
                </thead>
                <tbody>
                  {instrumentItems.map((instrument) => (
                    <tr key={instrument.symbol}>
                      <td>{instrument.symbol}</td>
                      <td>{instrument.venue_symbol ?? instrument.symbol}</td>
                      <td>{instrument.role}</td>
                      <td>{instrument.session_template}</td>
                      <td>{instrument.tick_size}</td>
                      <td>{instrument.tick_value}</td>
                      <td>{instrument.decimals}</td>
                      <td>{instrument.currency}</td>
                      <td>
                        {instrument.role === "context" ? (
                          <button
                            type="button"
                            className="btn btn-ghost"
                            onClick={() => removeInstrument(instrument.symbol)}
                            data-remove-instrument={instrument.symbol}
                          >
                            Remove
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="instrument-add">
                <label className="lab-field">
                  <span>New symbol</span>
                  <input
                    name="instrument_symbol"
                    placeholder="ETH-USDT"
                    value={newSymbol}
                    onChange={(event) => setNewSymbol(event.target.value)}
                  />
                </label>
                <label className="lab-field">
                  <span>Exchange (optional)</span>
                  <input
                    name="instrument_venue"
                    placeholder="same as symbol"
                    value={newVenue}
                    onChange={(event) => setNewVenue(event.target.value)}
                  />
                </label>
                <button
                  type="button"
                  className="btn"
                  onClick={addInstrument}
                  disabled={newSymbol.trim() === ""}
                  data-add-instrument
                >
                  Add as context
                </button>
              </div>
              <p className="muted small">
                The new instrument copies the tick size, tick value, decimals, currency
                and primary template. Only the primary symbol places orders; extra
                symbols show their price on the panel. When you save, the feed restarts
                and cached candles are dropped, so the bot warms up again before it
                decides. If the exchange does not carry that symbol, candles for the
                other symbols may stop arriving until you remove it. The primary symbol
                cannot be removed here.
              </p>
            </>
          )}
        </section>
      ) : null}

      {tab === "strategy" ? (
        <section className="card">
          <header className="card-header">
            <h3>Strategy parameters</h3>
            <span className="muted small" data-strategy-active>
              {schema ? `active: ${schema.active}` : ""}
            </span>
          </header>
          <p className="muted small">
            Form generated from the schema declared by the active plugin. It opens with
            what the engine uses now; out-of-range values are rejected by the server.
            {schema && schema.available.length > 1 ? (
              <>
                {""}
                Installed: {schema.available.join(", ")}. Only the
                active one is used.
              </>
            ) : null}
          </p>
          {schema?.params_schema?.properties ? (
            paramForm === null ? (
              <p className="muted small">
                {error
                  ? "Could not read current settings: Form does not open with example numbers."
                  : "Reading the parameters the engine uses now…"}
              </p>
            ) : (
              <>
              <div className="form-grid">
                {Object.entries(schema.params_schema.properties as Record<string, ParamDef>).map(
                  ([name, definition]) => {
                    const numeric =
                      definition.type === "integer" || definition.type === "number";
                    return (
                      <label key={name}>
                        <span>{definition.title ?? name}</span>
                        <input
                          name={name}
                          type="text"
                          inputMode={numeric ? "decimal" : "text"}
                          value={paramForm?.[name] ?? ""}
                          placeholder={
                            definition.default === undefined
                              ? ""
                              : String(definition.default)
                          }
                          onChange={(event) => {
                            setParamDirty(true);
                            setParamForm({ ...(paramForm ?? {}), [name]: event.target.value });
                          }}
                        />
                        {definition.description ? (
                          <small className="muted">{definition.description}</small>
                        ) : null}
                      </label>
                    );
                  },
                )}
              </div>
              <div className="button-row" style={{ marginTop: 12 }}>
                <button type="button" className="btn" onClick={saveParams} disabled={!paramDirty}>
                  Save parameters
                </button>
              </div>
              <p className="muted small">
                When saving, the engine applies the values hot and discards the cue in
                course: the next evaluation already uses these numbers. An empty field retains
                the current value.
              </p>
              </>
            )
          ) : (
            <p className="empty">The active strategy does not declare parameters</p>
          )}
        </section>
      ) : null}

      {tab === "risk" ? (
        risk ? (
          <>
          <section className="card">
            <header className="card-header">
              <h3>Risk limits</h3>
            </header>
            <div className="form-grid">
              {(Object.keys(RISK_LABELS) as (keyof RiskFields)[]).map((field) => (
                <label key={field}>
                  <span>{RISK_LABELS[field]}</span>
                  <input
                    name={field}
                    value={risk[field]}
                    onChange={(event) =>
                      setRisk({ ...risk, [field]: event.target.value })
                    }
                  />
                </label>
              ))}
            </div>
            <div className="button-row" style={{ marginTop: 12 }}>
              <button type="button" className="btn" onClick={saveRisk}>
                Save risk
              </button>
            </div>
            {riskNote ? (
              <p className="muted small" data-effective-risk>
                {riskNote}
              </p>
            ) : null}
            <p className="muted small">
              With the streak brake set to 0, the streak lasts until the next session. with
              minutes, the engine looks at the market again after that time. If the brakes
              soft are active, the streak reduces the size; If not, block the entrance.
              This form covers day-to-day limits; the initial capital,
              soft brakes, concurrence, entry exclusions and objective
              Daily profit are adjusted in server settings.
            </p>
          </section>
          <section className="card" data-sizing-card>
            <header className="card-header">
              <h3>Position sizing</h3>
            </header>
            <div className="form-grid">
              <label>
                <span>Sizing mode</span>
                <select
                  name="sizing"
                  value={sizing.sizing}
                  onChange={(event) => setSizing({ ...sizing, sizing: event.target.value })}
                >
                  <option value="fixed_fractional">Fixed percent of equity</option>
                  <option value="vol_target">Volatility target</option>
                  <option value="kelly">Kelly fraction of the closed book</option>
                </select>
              </label>
              <label>
                <span>Target volatility (%, vol target)</span>
                <input
                  name="target_vol_annual"
                  value={sizing.target_vol_annual}
                  placeholder="20"
                  onChange={(event) =>
                    setSizing({ ...sizing, target_vol_annual: event.target.value })
                  }
                />
              </label>
              <label>
                <span>Kelly fraction (0.5 = half Kelly)</span>
                <input
                  name="kelly_fraction"
                  value={sizing.kelly_fraction}
                  onChange={(event) =>
                    setSizing({ ...sizing, kelly_fraction: event.target.value })
                  }
                />
              </label>
              <label>
                <span>Short risk factor (1 = same as long)</span>
                <input
                  name="short_risk_factor"
                  value={sizing.short_risk_factor}
                  onChange={(event) =>
                    setSizing({ ...sizing, short_risk_factor: event.target.value })
                  }
                />
              </label>
              <label>
                <span>Max gross leverage (empty = no cap)</span>
                <input
                  name="max_gross_leverage"
                  value={sizing.max_gross_leverage}
                  placeholder="no cap"
                  onChange={(event) =>
                    setSizing({ ...sizing, max_gross_leverage: event.target.value })
                  }
                />
              </label>
            </div>
            <div className="button-row" style={{ marginTop: 12 }}>
              <button type="button" className="btn" onClick={saveSizing} data-save-sizing>
                Save sizing
              </button>
            </div>
            <p className="muted small">
              Vol target scales the risk budget by target volatility over the realized
              volatility of the last 30 days (clamped 0.25x to 2x). Kelly sizes with the
              closed book: equity times the Kelly fraction times f*, and keeps the fixed
              percent until 20 closes. The short risk factor gives shorts a share of the
              long risk (0.7 = 70%). Max gross leverage caps the notional at equity times
              that number.
            </p>
          </section>
          </>
        ) : (
          <section className="card">
            <p className="muted small">
              {error
                ? "Could not read risk settings."
                : "Reading the limits that the engine uses now…"}
            </p>
          </section>
        )
      ) : null}

      {tab === "schedule" ? (
        schedule ? (
          <section className="card">
            <header className="card-header">
              <h3>Window and closure</h3>
            </header>
            <div className="form-grid">
              {(Object.keys(SCHEDULE_LABELS) as (keyof ScheduleFields)[]).map((field) => (
                <label key={field}>
                  <span>{SCHEDULE_LABELS[field]}</span>
                  <input
                    name={field}
                    value={schedule[field]}
                    onChange={(event) =>
                      setSchedule({ ...schedule, [field]: event.target.value })
                    }
                  />
                </label>
              ))}
            </div>
            <div className="button-row" style={{ marginTop: 12 }}>
              <button type="button" className="btn" onClick={saveSchedule}>
                Save schedule
              </button>
            </div>
          </section>
        ) : (
          <section className="card">
            <p className="muted small">
              {error
                ? "Could not read schedule settings."
                : "Reading the window and closure that the engine uses now..."}
            </p>
          </section>
        )
      ) : null}

      {tab === "live" ? (
        <section className="card">
          <header className="card-header">
            <h3>Live trading (OKX)</h3>
            <span
              className={`badge ${live?.mode === "live" ? "tone-bad" : ""}`}
              data-live-mode={live?.mode ?? "unknown"}
            >
              {live ? (live.mode === "live" ? "live" : "paper") : "checking…"}
            </span>
          </header>
          <p className="muted small">
            Paper is the default. Live mode needs the switches in config.json, the OKX API keys
            in the environment and every safety limit below. Dry run is on by default: orders
            are written to the audit log and never sent.
          </p>
          {live ? (
            <>
              <KvPanel
                entries={Object.fromEntries(
                  [
                    kv("Broker", live.broker),
                    kv("Environment", live.environment),
                    kv("Can start live", live.can_start ? "yes" : "no", live.can_start ? "warn" : "neutral"),
                    kv(
                      "Dry run",
                      live.dry_run ? "on (no real orders)" : "off (real orders)",
                      live.dry_run ? "good" : "bad",
                    ),
                    kv(
                      "API keys in environment",
                      live.keys_present ? "present" : "missing",
                      live.keys_present ? "good" : "warn",
                    ),
                    kv("Kill switch", live.kill_switch ? "ON: no orders" : "off", live.kill_switch ? "bad" : "good"),
                    kv("Max order notional", live.limits.max_order_notional_usd, "neutral", "number"),
                    kv("Max position notional", live.limits.max_position_notional_usd, "neutral", "number"),
                    kv("Max daily loss", live.limits.max_daily_loss_usd, "neutral", "number"),
                    kv("Max orders per day", live.limits.max_orders_per_day, "neutral", "number"),
                    kv("Leverage", live.limits.leverage, "neutral", "number"),
                    kv("Margin mode", live.limits.margin_mode),
                  ].map((entry) => [entry.label, entry]),
                )}
              />
              {live.funding ? (
                <p className="muted small" data-live-funding>
                  Funding:{" "}
                  {live.funding.rate_bps_8h === null
                    ? "no rate loaded"
                    : `${live.funding.rate_bps_8h.toFixed(2)} bps per 8h`}{" "}
                  · next payment {live.funding.next_utc.slice(11, 16)} UTC · filter{" "}
                  {live.funding.filter_bps_8h} bps · source {live.funding.source}
                </p>
              ) : null}
              {live.recent_orders && live.recent_orders.length > 0 ? (
                <div className="live-orders" data-live-orders>
                  <h4>Recent live orders</h4>
                  <ul>
                    {live.recent_orders.map((row, index) => (
                      <li key={index}>
                        {String(row.ts ?? "").slice(0, 19).replace("T", " ")} ·{" "}
                        {String(row.event ?? "")} · {String(row.symbol ?? "")}{" "}
                        {row.side ? String(row.side) : ""}{" "}
                        {row.size !== undefined ? `size ${String(row.size)}` : ""}{" "}
                        {row.notional !== undefined ? `· $${String(row.notional)}` : ""}{" "}
                        {row.code ? `· ${String(row.code)}` : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="muted small" data-live-orders-empty>
                  No live orders in the audit log yet.
                </p>
              )}
              <div className="button-row">
                <button
                  type="button"
                  className="btn"
                  disabled={liveBusy || live.kill_switch}
                  onClick={() => void toggleKill(true)}
                  data-live-kill="on"
                >
                  Stop live orders
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={liveBusy || !live.kill_switch}
                  onClick={() => void toggleKill(false)}
                  data-live-kill="off"
                >
                  Allow live orders again
                </button>
              </div>
              <p className="muted small">{live.kill_switch_file}</p>
            </>
          ) : (
            <p className="muted small">Reading the live status…</p>
          )}
        </section>
      ) : null}

      {tab === "advanced" ? (
        <section className="card">
          <header className="card-header">
            <h3>External alerts</h3>
            <span
              className={`badge ${alerts === null ? "" : alerts.enabled ? "tone-good" : ""}`}
              data-alerts-state={alerts === null ? "unknown" : alerts.enabled ? "on" : "off"}
            >
              {alerts === null ? "checking…" : alerts.enabled ? "on" : "off"}
            </span>
          </header>
          {alerts ? (
            <KvPanel
              decimals={0}
              entries={Object.fromEntries(
                [
                  kv(
                    "Channel",
                    alerts.enabled
                      ? alerts.channel === "dual"
                        ? `local file · ${alerts.file_path ?? "data/alerts.jsonl"} + webhook`
                        : alerts.channel === "file"
                        ? `local file · ${alerts.file_path ?? "data/alerts.jsonl"}`
                        : "webhook"
                      : alerts.reason ?? "unconfigured",
                    alerts.enabled ? "good" : "neutral",
                  ),
                  kv("Minimum level", alerts.min_level ?? "—"),
                  // Without active channel the server does not return counters: 0
                  // I would believe that there were attempts and none came out.
                  kv("Enviadas", alerts.sent ?? "—", "neutral", "number"),
                  kv(
                    "Fallidas",
                    alerts.failed ?? "—",
                    alerts.failed && alerts.failed > 0 ? "bad" : "neutral",
                    "number",
                  ),
                  kv(
                    "Descartadas",
                    alerts.dropped ?? "—",
                    alerts.dropped && alerts.dropped > 0 ? "warn" : "neutral",
                    "number",
                  ),
                  kv("Duplicate filtered", alerts.deduped ?? "—", "neutral", "number"),
                ].map((entry) => [entry.label, entry]),
              )}
            />
          ) : (
            <p className="muted small">Checking alert status…</p>
          )}
          <div className="alert-form">
            <label className="lab-check">
              <input
                type="checkbox"
                checked={alertForm.enabled}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, enabled: event.target.checked });
                }}
              />
              <span>
                Enable alerts
                <small>without URLs they are saved in a local file and notified in Windows; they never stop the engine</small>
              </span>
            </label>
            <label className="lab-field">
              <span>Webhook URL (optional)</span>
              <input
                type="url"
                placeholder="empty: local file or https://hooks.example.com/…"
                value={alertForm.url}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, url: event.target.value });
                }}
              />
            </label>
            <label className="lab-field">
              <span>Telegram bot token (optional)</span>
              <input
                type="password"
                placeholder="from @BotFather · or EZUR_TELEGRAM_BOT_TOKEN"
                value={alertForm.telegram_token}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, telegram_token: event.target.value });
                }}
              />
            </label>
            <label className="lab-field">
              <span>Telegram chat id (optional)</span>
              <input
                type="text"
                placeholder="your chat id · or EZUR_TELEGRAM_CHAT_ID"
                value={alertForm.telegram_chat}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, telegram_chat: event.target.value });
                }}
              />
            </label>
            <label className="lab-field">
              <span>Discord webhook URL (optional)</span>
              <input
                type="url"
                placeholder="https://discord.com/api/webhooks/… · or EZUR_DISCORD_WEBHOOK_URL"
                value={alertForm.discord_url}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, discord_url: event.target.value });
                }}
              />
            </label>
            <label className="lab-field">
              <span>Minimum level</span>
              <select
                value={alertForm.min_level}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, min_level: event.target.value });
                }}
              >
                <option value="info">info · all</option>
                <option value="warn">warn · warnings and errors</option>
                <option value="error">error · errors only</option>
              </select>
            </label>
            <button
              type="button"
              className="btn"
              onClick={saveAlerts}
              disabled={!alertDirty || !config}
            >
              Save alerts
            </button>
          </div>

          <div className="button-row">
            <button
              type="button"
              className="btn"
              onClick={sendTestAlert}
              disabled={!alerts?.enabled || testing}
              data-alert-test
            >
              {testing ? "Enviando…" : "Send test alert"}
            </button>
            <span className="muted small">
              Deliver a real alert and respond if it arrived. A "queue" is not a test.
            </span>
          </div>
          <p className="muted small">
            An unwritable local file, a fallen webhook, or a queue
            full are counted here and leave an event on the console: they never stop the engine.
          </p>
          <pre className="code-block">{JSON.stringify(config, null, 2)}</pre>
          <p className="muted small">
            The configuration is validated on the server: a value out of range is rejected
            with 422 and does not apply.
          </p>
        </section>
      ) : null}
    </div>
  );
}