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

const TABS = ["instrumentos", "strategy", "risk", "horarios", "avanzado"] as const;
type Tab = (typeof TABS)[number];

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
 * from the primary because there is no other source: only the primary executes orders, ayes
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
    return { error: `Ya hay un instrumento con el yesmbolo ${clean}.` };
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
  cooldown_minutes: "Cooldown tras salida (min)",
  no_trade_after_consecutive_losses: "Brake after N consecutive stalls (0 = no brake)",
  loss_streak_cooldown_min: "Streak brake duration (0 = until next session)",
};

const SCHEDULE_LABELS: Record<keyof ScheduleFields, string> = {
  trade_window_start: "Start of input window",
  trade_window_end: "End of ticket window",
  session_close_time: "Logout",
};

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
  const [alertForm, setAlertForm] = useState({ enabled: false, url: "", min_level: "warn" });
  const [alertDirty, setAlertDirty] = useState(false);
  const [tab, setTab] = useState<Tab>("instrumentos");
  const [config, setConfig] = useState<Record<string, unknown> | null>(null);
  const [schema, setSchema] = useState<Awaited<ReturnType<typeof api.strategySchema>> | null>(
    null,
  );
  const [paramForm, setParamForm] = useState<Record<string, string> | null>(null);
  const [paramDirty, setParamDirty] = useState(false);
  const [risk, setRisk] = useState<RiskFields | null>(null);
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
            ? "Alerta entregada parcialmente"
            : "Alerta de prueba entregada"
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
    if (!config || alertDirty) return;
    const alerts = (config.alerts ?? {}) as Record<string, unknown>;
    setAlertForm({
      enabled: Boolean(alerts.enabled),
      url: String(alerts.webhook_url ?? ""),
      min_level: String(alerts.min_level ?? "warn"),
    });
  }, [config, alertDirty]);

  const saveAlerts = async () => {
    await save(
      {
        alerts: {
          enabled: alertForm.enabled,
          webhook_url: alertForm.url.trim(),
          min_level: alertForm.min_level,
        },
      },
      "Alertas guardadas y aplicadas",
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
    void save({ risk: patch }, "Horarios guardados y aplicados");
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
      `${symbol} quitado. El feed se reinicia con la lista nueva.`,
    );
  };

  return (
    <div className="page">
      <h2>Configuration</h2>
      <div className="button-row">
        {TABS.map((value) => (
          <button
            key={value}
            type="button"
            className={value === tab ? "btn active" : "btn"}
            onClick={() => setTab(value)}
          >
            {value}
          </button>
        ))}
      </div>
      {error ? <p className="tone-bad">{error}</p> : null}
      {message ? <p className="tone-good">{message}</p> : null}

      {tab === "instrumentos" ? (
        <section className="card">
          <header className="card-header">
            <h3>Instrumentos</h3>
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
                    <th>Plaza</th>
                    <th>Rol</th>
                    <th>Plantilla</th>
                    <th>Tick</th>
                    <th>Valor tick</th>
                    <th>Decimales</th>
                    <th>Divisa</th>
                    <th aria-label="Quitar" />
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
                            Quitar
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
                  <span>Plaza (opcional)</span>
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
                The new instrument copies tick, tick value, decimals, currency and
                primary template. Only the primary executes orders: the addition serves
                to see its price on the panel. When you save, the feed is rebuilt and the
                charged candles are discarded, alas the bot reheats before
                decide. If the square does not serve that yesmbolo, the rest may stop arriving
                of candles until you remove it. The primary cannot be removed from here.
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
              {schema ? `activa: ${schema.active}` : ""}
            </span>
          </header>
          <p className="muted small">
            Formulario generado desde el esquema que declara el plugin activo. Se abre con
            lo que el motor usa ahora; los valores fuera de rango los rechaza el servidor.
            {schema && schema.available.length > 1 ? (
              <>
                {""}
                Installed: {schema.available.join(",")}. Only the
                activa.
              </>
            ) : null}
          </p>
          {schema?.params_schema?.properties ? (
            paramForm === null ? (
              <p className="muted small">
                {error
                  ? "Could not read current settings: Form does not open with example numbers."
                  : "Reading the parameters that the motor uses now…"}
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
                Guardar risk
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

      {tab === "horarios" ? (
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
                Guardar horarios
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

      {tab === "avanzado" ? (
        <section className="card">
          <header className="card-header">
            <h3>Alertas externas</h3>
            <span
              className={`badge ${alerts === null ? "" : alerts.enabled ? "tone-good" : ""}`}
              data-alerts-state={alerts === null ? "unknown" : alerts.enabled ? "on" : "off"}
            >
              {alerts === null ? "consultando…" : alerts.enabled ? "activas" : "apagadas"}
            </span>
          </header>
          {alerts ? (
            <KvPanel
              decimals={0}
              entries={Object.fromEntries(
                [
                  kv(
                    "Canal",
                    alerts.enabled
                      ? alerts.channel === "dual"
                        ? `archivo local · ${alerts.file_path ?? "data/alerts.jsonl"} + webhook`
                        : alerts.channel === "file"
                        ? `archivo local · ${alerts.file_path ?? "data/alerts.jsonl"}`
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
                  kv("Duplicadas filtradas", alerts.deduped ?? "—", "neutral", "number"),
                ].map((entry) => [entry.label, entry]),
              )}
            />
          ) : (
            <p className="muted small">Consultando estado de alertas…</p>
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
                Activar alertas
                <small>without URLs they are saved in a local file and notified in Windows; they never stop the engine</small>
              </span>
            </label>
            <label className="lab-field">
              <span>URL del webhook (opcional)</span>
              <input
                type="url"
                placeholder="empty: local file o https://hooks.tuservicio.com/…"
                value={alertForm.url}
                disabled={!config}
                onChange={(event) => {
                  setAlertDirty(true);
                  setAlertForm({ ...alertForm, url: event.target.value });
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
                <option value="warn">warn · avisos y errores</option>
                <option value="error">error · errors only</option>
              </select>
            </label>
            <button
              type="button"
              className="btn"
              onClick={saveAlerts}
              disabled={!alertDirty || !config}
            >
              Guardar alertas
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