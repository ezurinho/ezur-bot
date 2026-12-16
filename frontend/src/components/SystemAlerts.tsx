import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { SystemAlertsResponse } from "../api";

function checkedLabel(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

/**
 * Small fault panel for the Start view.
 *
 * It answers one question — is anything broken right now? — with short,
 * plain-language rows. A quiet system stays one line tall. It refreshes on its
 * own and with the button; a failed request is shown instead of pretending the
 * system is fine.
 */
export function SystemAlertsCard() {
  const [data, setData] = useState<SystemAlertsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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

  const status = error ? "attention" : data?.status ?? "ok";
  const alerts = data?.alerts ?? [];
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

      {!error && alerts.length ? (
        <ul className="alerts-list" data-alerts-list>
          {alerts.map((alert) => (
            <li key={alert.id} className={`alert-row severity-${alert.severity}`} data-alert-id={alert.id}>
              <span className="alert-dot" aria-hidden="true" />
              <span className="alert-copy">
                <b>{alert.title}</b>
                <span className="muted small">{alert.detail}</span>
              </span>
              <span className={`badge ${alert.severity === "critical" ? "badge-error" : "badge-warn"}`}>
                {alert.severity}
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
    </section>
  );
}
