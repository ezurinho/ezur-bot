import { useEffect, useState } from "react";
import { api } from "../api";
import type { SystemAlertsResponse } from "../api";
import { useClock } from "./Sparkline";
import { ageLabel } from "../utils";

export type HealthTone = "good" | "warn" | "bad" | "";

export interface HealthRow {
  key: string;
  label: string;
  value: string;
  tone: HealthTone;
}

function ageText(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  if (seconds < 0) return "just now";
  return `${ageLabel(Date.now() - seconds * 1000)} old`;
}

/** The rows of the system health card, from the alerts endpoint. */
export function healthRows(info: SystemAlertsResponse | null): HealthRow[] {
  if (!info) return [];
  const checks = info.checks;
  const engine = checks.engine_status ?? "unknown";
  const engineTone: HealthTone =
    engine === "running" ? "good" : engine === "idle" ? "warn" : "bad";
  const feed = checks.feed_status ?? "unknown";
  const feedTone: HealthTone = feed === "ok" ? "good" : feed === "degraded" ? "warn" : "bad";
  const errors = checks.recent_errors ?? 0;
  const drawdown = checks.drawdown_pct;
  const threshold = checks.drawdown_alert_pct;
  const drawdownTone: HealthTone =
    drawdown === null || drawdown === undefined
      ? ""
      : threshold > 0 && drawdown >= threshold
        ? "bad"
        : drawdown >= threshold / 2
          ? "warn"
          : "good";
  return [
    {
      key: "engine",
      label: "Engine",
      value: `${engine}${checks.engine_mode ? ` · ${checks.engine_mode}` : ""}`,
      tone: engineTone,
    },
    {
      key: "ready",
      label: "Ready to trade",
      value: checks.ready ? "yes" : checks.ready_reasons.join(", ") || "no",
      tone: checks.ready ? "good" : "warn",
    },
    {
      key: "feed",
      label: "Data feed",
      value: `${feed} · last bar ${ageText(checks.last_bar_age_s)}`,
      tone: feedTone,
    },
    {
      key: "errors",
      label: `Errors in the last ${checks.recent_error_window_min ?? 60} min`,
      value: String(errors),
      tone: errors === 0 ? "good" : errors < 5 ? "warn" : "bad",
    },
    {
      key: "drawdown",
      label: "Drawdown from the peak",
      value:
        drawdown === null || drawdown === undefined
          ? "—"
          : `${drawdown.toFixed(2)}% of a ${threshold.toFixed(1)}% alert`,
      tone: drawdownTone,
    },
  ];
}

/** The card: one line per check and the open alerts under it. */
export function SystemHealth() {
  const [info, setInfo] = useState<SystemAlertsResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [nonce, setNonce] = useState(0);
  const tick = useClock(30_000);

  useEffect(() => {
    let cancelled = false;
    if (typeof api.systemAlerts !== "function") {
      setFailed(true);
      return;
    }
    api
      .systemAlerts()
      .then((payload) => {
        if (cancelled) return;
        setInfo(payload);
        setFailed(false);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, [nonce, tick.getTime() > 0 ? Math.floor((tick.getTime() / 30_000) as number) : 0]);

  const rows = healthRows(info);
  const status = info?.status ?? "unknown";
  const badge =
    status === "ok"
      ? "badge tone-good"
      : status === "attention"
        ? "badge tone-warn"
        : status === "critical"
          ? "badge tone-bad"
          : "badge";
  const open = (info?.alerts ?? []).filter((alert) => !alert.acked);
  const checked = info?.checked_at ? Date.parse(info.checked_at) : null;

  return (
    <section className="card home-health" data-system-health data-health-status={status}>
      <header className="card-header">
        <h3>System health</h3>
        <span className={badge} data-health-badge>
          {status === "ok" ? "all clear" : status === "attention" ? "needs a look" : status === "critical" ? "critical" : failed ? "not reachable" : "reading…"}
        </span>
      </header>
      {failed && !info ? (
        <p className="muted small" data-health-error>
          The health check did not answer. The engine may be starting.
        </p>
      ) : null}
      {rows.length ? (
        <ul className="health-list">
          {rows.map((row) => (
            <li key={row.key} className={row.tone ? `tone-${row.tone}` : ""} data-health-row={row.key}>
              <span className="health-label">{row.label}</span>
              <span className="health-value mono">{row.value}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {info ? (
        <p className="muted small" data-health-summary>
          {info.summary}
        </p>
      ) : null}
      {open.length ? (
        <ul className="health-alerts">
          {open.slice(0, 3).map((alert) => (
            <li key={alert.id} className={alert.severity === "critical" ? "tone-bad" : "tone-warn"}>
              <b>{alert.title}</b> {alert.detail}
            </li>
          ))}
        </ul>
      ) : null}
      <div className="health-foot">
        {checked !== null && Number.isFinite(checked) ? (
          <span className="muted small" data-health-checked>
            checked {ageLabel(Date.now() - checked)} ago
          </span>
        ) : null}
        <button type="button" className="chip" onClick={() => setNonce((value) => value + 1)} data-health-refresh>
          check again
        </button>
      </div>
    </section>
  );
}
