import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../api";
import type { SystemAlertHistoryEntry, SystemAlertsResponse } from "../api";

function checkedLabel(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function historyState(entry: SystemAlertHistoryEntry): string {
  if (entry.resolved_at) return "resolved";
  if (entry.acked_at) return "acked";
  return "active";
}

function csvCell(value: string | number | null | undefined): string {
  const text = value === null || value === undefined ? "" : String(value);
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function thresholdPreview(
  drawdown: number | null | undefined,
  alertPct: number,
  criticalPct: number,
): string {
  if (!Number.isFinite(alertPct) || !Number.isFinite(criticalPct)) return "enter two numbers";
  if (alertPct <= 0 || alertPct > 50) return "alert must be 0-50%";
  if (criticalPct <= 0 || criticalPct > 100) return "critical must be 0-100%";
  if (criticalPct <= alertPct) return "critical must be above alert";
  if (drawdown === null || drawdown === undefined || !Number.isFinite(drawdown)) {
    return "no closed drawdown reading yet";
  }
  const value = Math.abs(drawdown);
  const state = value >= criticalPct ? "critical" : value >= alertPct ? "alert" : "below alert";
  return `at ${value.toFixed(2)}% drawdown: ${state} (not saved)`;
}

export function alertsHistoryCsv(history: SystemAlertHistoryEntry[]): string {
  const header = [
    "id",
    "severity",
    "title",
    "state",
    "count",
    "first_seen",
    "last_seen",
    "resolved_at",
    "acked_at",
    "detail",
  ];
  const lines = history.map((entry) =>
    [
      entry.id,
      entry.severity,
      entry.title,
      historyState(entry),
      entry.count,
      entry.first_seen ?? "",
      entry.last_seen ?? "",
      entry.resolved_at ?? "",
      entry.acked_at ?? "",
      entry.detail,
    ]
      .map(csvCell)
      .join(","),
  );
  return [header.join(","), ...lines].join("\n") + "\n";
}

/**
 * Small fault panel for the Start view.
 *
 * It answers one question — is anything broken right now? — with short,
 * plain-language rows. The open alerts stay visible after they are
 * acknowledged: ack is a note for the operator, not a way to hide a fault.
 * Below them sits the recent alert history saved by the server, with a CSV
 * export. It refreshes on its own and with the button; a failed request is
 * shown instead of pretending the system is fine.
 */
export function SystemAlertsCard() {
  const [data, setData] = useState<SystemAlertsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [acking, setAcking] = useState<string | null>(null);
  const [ackError, setAckError] = useState<string | null>(null);
  const [alertPct, setAlertPct] = useState("5");
  const [criticalPct, setCriticalPct] = useState("10");
  const [editingThresholds, setEditingThresholds] = useState(false);
  const [savingThresholds, setSavingThresholds] = useState(false);
  const [thresholdsMsg, setThresholdsMsg] = useState<string | null>(null);
  const [thresholdsError, setThresholdsError] = useState<string | null>(null);

  const load = useCallback((silent = false) => {
    let alive = true;
    if (!silent) setLoading(true);
    api
      .systemAlerts()
      .then((next) => {
        if (!alive) return;
        setData(next);
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!alive) return;
        setError(cause instanceof Error && cause.message ? cause.message : "could not check the system");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    const cancel = load();
    const timer = window.setInterval(() => load(true), 20_000);
    return () => {
      cancel();
      window.clearInterval(timer);
    };
  }, [load]);

  const acknowledge = useCallback(
    (id: string) => {
      setAcking(id);
      setAckError(null);
      api
        .ackSystemAlert(id)
        .then(() => {
          load(true);
        })
        .catch((cause: unknown) => {
          setAckError(
            cause instanceof Error && cause.message ? cause.message : "could not acknowledge the alert",
          );
        })
        .finally(() => setAcking(null));
    },
    [load],
  );

  const thresholdKey = data?.thresholds
    ? `${data.thresholds.drawdown_alert_pct}|${data.thresholds.drawdown_critical_pct}`
    : "";
  useEffect(() => {
    if (editingThresholds || !thresholdKey) return;
    const [alert, critical] = thresholdKey.split("|");
    setAlertPct(alert);
    setCriticalPct(critical);
    // Only resync when the server thresholds change and the user is not editing.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [thresholdKey]);

  const saveThresholds = (alertValue: number, criticalValue: number) => {
    setSavingThresholds(true);
    setThresholdsError(null);
    setThresholdsMsg(null);
    if (typeof api.setAlertThresholds !== "function") {
      setThresholdsError("thresholds unavailable");
      setSavingThresholds(false);
      return;
    }
    api
      .setAlertThresholds(alertValue, criticalValue)
      .then((next) => {
        setEditingThresholds(false);
        setThresholdsMsg(`saved ${next.thresholds.drawdown_alert_pct}% / ${next.thresholds.drawdown_critical_pct}%`);
        load(true);
      })
      .catch((cause: unknown) => {
        setThresholdsError(cause instanceof Error && cause.message ? cause.message : "could not save thresholds");
      })
      .finally(() => setSavingThresholds(false));
  };

  const submitThresholds = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    saveThresholds(Number(alertPct), Number(criticalPct));
  };

  const exportHistory = () => {
    const history = data?.history ?? [];
    if (!history.length) return;
    const blob = new Blob([alertsHistoryCsv(history)], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `ezur-bot-alerts-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const status = error ? "attention" : data?.status ?? "ok";
  const alerts = data?.alerts ?? [];
  const history = data?.history ?? [];
  const checks = data?.checks;

  return (
    <section
      className={`card system-alerts status-${status}`}
      role="status"
      aria-live="polite"
      data-system-alerts
      data-status={status}
    >
      <header className="card-header">
        <div>
          <h3>system alerts</h3>
          <p className="muted small" data-alerts-summary>
            {error
              ? `check failed · ${error}`
              : data
                ? data.summary
                : loading
                  ? "checking…"
                  : ""}
          </p>
        </div>
        <div className="alerts-actions">
          {data ? (
            <span className="muted small" data-alerts-checked>
              checked {checkedLabel(data.checked_at)}
            </span>
          ) : null}
          <button
            type="button"
            className="btn btn-ghost"
            data-alerts-refresh
            onClick={() => load()}
            disabled={loading}
          >
            {loading ? "checking…" : "check now"}
          </button>
        </div>
      </header>

      {ackError ? (
        <p className="alerts-ack-error small" role="alert" data-alert-ack-error>
          {ackError}
        </p>
      ) : null}

      {data?.thresholds ? (
        <form className="alerts-thresholds" data-alert-thresholds onSubmit={submitThresholds}>
          <label>
            <span className="muted small">alert %</span>
            <input
              type="number"
              step="0.5"
              min="0.5"
              max="50"
              value={alertPct}
              data-alert-threshold-alert
              onChange={(event) => {
                setEditingThresholds(true);
                setAlertPct(event.target.value);
              }}
            />
          </label>
          <label>
            <span className="muted small">critical %</span>
            <input
              type="number"
              step="0.5"
              min="1"
              max="100"
              value={criticalPct}
              data-alert-threshold-critical
              onChange={(event) => {
                setEditingThresholds(true);
                setCriticalPct(event.target.value);
              }}
            />
          </label>
          <button type="submit" className="btn btn-ghost" data-alert-thresholds-save disabled={savingThresholds}>
            {savingThresholds ? "saving…" : "save thresholds"}
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            data-alert-thresholds-reset
            onClick={() => saveThresholds(5, 10)}
            disabled={savingThresholds}
          >
            reset
          </button>
          <span className="muted small alerts-threshold-preview" data-alert-threshold-preview>
            {thresholdPreview(checks?.drawdown_pct, Number(alertPct), Number(criticalPct))}
          </span>
          {thresholdsMsg ? (
            <span className="muted small" data-alert-thresholds-msg>
              {thresholdsMsg}
            </span>
          ) : null}
          {thresholdsError ? (
            <span className="tone-bad small" role="alert" data-alert-thresholds-error>
              {thresholdsError}
            </span>
          ) : null}
        </form>
      ) : null}

      {!error && alerts.length ? (
        <ul className="alerts-list" data-alerts-list>
          {alerts.map((alert) => (
            <li key={alert.id} className={`alert-row severity-${alert.severity}`} data-alert-id={alert.id}>
              <span className="alert-dot" aria-hidden="true" />
              <span className="alert-copy">
                <b>{alert.title}</b>
                <span className="muted small">{alert.detail}</span>
              </span>
              <span className="alert-actions">
                {alert.acked ? (
                  <span className="badge badge-acked" data-alert-acked>
                    acked
                  </span>
                ) : (
                  <button
                    type="button"
                    className="btn btn-ghost alert-ack"
                    data-alert-ack={alert.id}
                    onClick={() => acknowledge(alert.id)}
                    disabled={acking === alert.id}
                  >
                    {acking === alert.id ? "acking…" : "ack"}
                  </button>
                )}
                <span className={`badge ${alert.severity === "critical" ? "badge-error" : "badge-warn"}`}>
                  {alert.severity}
                </span>
              </span>
            </li>
          ))}
        </ul>
      ) : null}

      {!error && data && !alerts.length ? (
        <p className="alerts-ok small" data-alerts-ok>
          engine {checks?.engine_status ?? "—"} · feed {checks?.feed_status ?? "—"}
          {checks?.drawdown_pct !== null && checks?.drawdown_pct !== undefined
            ? ` · drawdown ${checks.drawdown_pct.toFixed(2)}%`
            : ""}
          {checks ? ` · error events ${checks.recent_errors}/${checks.recent_error_window_min} min` : ""}
        </p>
      ) : null}

      {!error && data && history.length ? (
        <div className="alerts-history" data-alerts-history>
          <div className="alerts-history-head">
            <span className="muted small">recent alerts · {history.length}</span>
            <button
              type="button"
              className="btn btn-ghost"
              data-alerts-history-csv
              onClick={exportHistory}
            >
              export csv
            </button>
          </div>
          <ul className="alerts-history-list">
            {history.slice(0, 8).map((entry) => {
              const state = historyState(entry);
              return (
                <li
                  key={`${entry.id}-${entry.first_seen ?? ""}`}
                  className={`alerts-history-row state-${state}`}
                  data-history-id={entry.id}
                  data-history-state={state}
                >
                  <span className="alert-dot" aria-hidden="true" />
                  <span className="alert-copy">
                    <b>{entry.title}</b>
                    <span className="muted small">
                      {entry.detail ? `${entry.detail} · ` : ""}
                      {state}
                      {entry.resolved_at ? ` ${checkedLabel(entry.resolved_at)}` : ""}
                      {entry.count > 1 ? ` · x${entry.count}` : ""}
                    </span>
                  </span>
                  <span className={`badge history-state-${state}`}>{state}</span>
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
