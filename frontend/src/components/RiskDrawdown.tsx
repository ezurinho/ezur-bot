import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { RiskDrawdownResponse } from "../api";

const RISK_RANGES: Array<"24h" | "7d" | "all"> = ["24h", "7d", "all"];

function pct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value.toFixed(digits)}%`;
}

function money(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toLocaleString("en-US", { maximumFractionDigits: 0 });
}

function cap(value: number | null | undefined): string {
  if (value === null || value === undefined || value <= 0) return "uncapped";
  return String(value);
}

function shortDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toISOString().slice(5, 16).replace("T", " ");
}

function span(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds < 0) return "—";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m`;
  if (seconds < 86400) return `${(seconds / 3600).toFixed(1)}h`;
  return `${(seconds / 86400).toFixed(1)}d`;
}

function DrawdownChart({ points }: { points: RiskDrawdownResponse["curve"] }) {
  const geometry = useMemo(() => {
    if (points.length < 2) return null;
    const worst = Math.max(0.1, ...points.map((point) => Math.abs(point.drawdown_pct)));
    const width = 320;
    const height = 84;
    const step = width / (points.length - 1);
    const coords = points.map((point, index) => {
      const depth = Math.min(1, Math.abs(point.drawdown_pct) / worst);
      return {
        x: index * step,
        y: 6 + depth * (height - 14),
      };
    });
    const line = coords.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
    const area = `M0,6 L${coords.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" L")} L${width},6 Z`;
    return { width, height, line, area, worst };
  }, [points]);

  if (!geometry) {
    return <p className="empty muted small" data-risk-empty>no closed equity points yet · limits still apply</p>;
  }
  const last = points[points.length - 1];
  return (
    <div className="risk-dd-chart">
      <svg
        viewBox={`0 0 ${geometry.width} ${geometry.height}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={`drawdown curve: worst ${geometry.worst.toFixed(1)} percent, now ${last.drawdown_pct.toFixed(1)} percent`}
      >
        <line x1="0" y1="6" x2={geometry.width} y2="6" className="risk-dd-zero" />
        <path d={geometry.area} className="risk-dd-area" />
        <polyline points={geometry.line} className="risk-dd-line" fill="none" />
      </svg>
      <div className="risk-dd-chart-foot muted small">
        <span>peak {money(points[0]?.peak)}</span>
        <span>{points.length} points</span>
        <span>now {pct(last.drawdown_pct)}</span>
      </div>
    </div>
  );
}

export function riskCsv(data: RiskDrawdownResponse): string {
  const header = ["ts", "equity", "peak", "drawdown_pct"];
  const lines = (data.curve ?? []).map((point) =>
    [point.ts ?? "", point.equity, point.peak, point.drawdown_pct].map((value) => String(value)).join(","),
  );
  return [header.join(","), ...lines].join("\n") + "\n";
}

/**
 * Risk and drawdown panel for the Start view.
 *
 * Shows the underwater curve from closed paper equity, the current drawdown
 * against the high-water mark, and how much of each configured risk limit is
 * used today. It only reads the panel endpoint and never changes the profile.
 */
export function RiskDrawdownCard() {
  const [data, setData] = useState<RiskDrawdownResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [range, setRange] = useState<"24h" | "7d" | "all">("all");
  const [exportError, setExportError] = useState<string | null>(null);

  const load = useCallback(() => {
    let alive = true;
    setLoading(true);
    if (typeof api.riskDrawdown !== "function") {
      setError("risk panel unavailable");
      setLoading(false);
      return () => {
        alive = false;
      };
    }
    api
      .riskDrawdown(range)
      .then((next) => {
        if (!alive) return;
        setData(next);
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!alive) return;
        setError(cause instanceof Error && cause.message ? cause.message : "could not read risk and drawdown");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [range]);

  useEffect(() => load(), [load]);

  const exportRisk = () => {
    if (!data || !(data.curve ?? []).length) return;
    const blob = new Blob([riskCsv(data)], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `ezur-bot-risk-${data.window ?? range}-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const exportJson = async () => {
    if (!data || !(data.curve ?? []).length) return;
    setExportError(null);
    try {
      const response = await fetch(`/api/dashboard/risk/export?format=json&window=${data.window ?? range}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const body = await response.text();
      const blob = new Blob([body], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ezur-bot-risk-${data.window ?? range}-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (cause: unknown) {
      setExportError(cause instanceof Error && cause.message ? cause.message : "could not export risk json");
    }
  };

  const status = error ? "attention" : (data?.status ?? "ok");
  const risk = data?.risk;
  const auto = data?.auto_preset;
  const lossTone =
    risk?.daily_loss_pct_used === null || risk?.daily_loss_pct_used === undefined
      ? ""
      : risk.daily_loss_pct_used >= 100
        ? "tone-bad"
        : risk.daily_loss_pct_used >= 80
          ? "tone-warn"
          : "";

  return (
    <section
      className={`card risk-dd status-${status}`}
      data-risk-drawdown
      data-status={status}
      data-state={loading ? "loading" : error ? "error" : "ready"}
    >
      <header className="card-header">
        <div>
          <h3>risk & drawdown</h3>
          <p className="muted small risk-dd-note">
            {error
              ? `check failed · ${error}`
              : auto?.reasons?.[0]
                ? `auto preset: ${auto.reasons[0]}`
                : data?.note ?? "paper equity curve · read-only"}
          </p>
        </div>
        <div className="risk-dd-actions">
          {data ? <span className={`badge risk-dd-badge-${status}`}>{status}</span> : null}
          <div className="risk-dd-ranges" role="group" aria-label="drawdown window">
            {RISK_RANGES.map((item) => (
              <button
                key={item}
                type="button"
                className="btn btn-ghost"
                data-risk-window={item}
                aria-pressed={range === item}
                onClick={() => setRange(item)}
              >
                {item}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn btn-ghost"
            data-risk-csv
            onClick={exportRisk}
            disabled={!data || !(data.curve ?? []).length}
          >
            export csv
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            data-risk-json
            onClick={() => void exportJson()}
            disabled={!data || !(data.curve ?? []).length}
          >
            export json
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            data-risk-refresh
            onClick={load}
            disabled={loading}
          >
            {loading ? "checking…" : "refresh"}
          </button>
        </div>
      </header>

      {exportError ? (
        <p className="empty tone-warn small" role="alert" data-risk-export-error>
          export failed · {exportError}
        </p>
      ) : null}

      {data ? (
        <>
          <div className="risk-dd-grid">
            <div className="risk-dd-cell">
              <span className="risk-dd-label">current drawdown</span>
              <strong className="risk-dd-value mono" data-risk-current-dd>{pct(data.current_drawdown_pct)}</strong>
              <span className="muted small">from peak {money(data.peak_equity)}</span>
            </div>
            <div className="risk-dd-cell">
              <span className="risk-dd-label">max drawdown</span>
              <strong className={`risk-dd-value mono ${data.max_drawdown_pct >= data.drawdown_alert_pct ? "tone-bad" : ""}`} data-risk-max-dd>
                {pct(data.max_drawdown_pct)}
              </strong>
              <span className="muted small">{money(data.max_drawdown_usd)} USD · alert at {pct(data.drawdown_alert_pct, 0)}</span>
            </div>
            <div className="risk-dd-cell">
              <span className="risk-dd-label">open risk</span>
              <strong className="risk-dd-value mono" data-risk-open>{money(risk?.open_risk)}</strong>
              <span className="muted small">
                {pct(risk?.open_risk_pct, 2)} of equity · {risk?.risk_per_trade_pct ?? "—"}% per trade
              </span>
            </div>
            <div className="risk-dd-cell">
              <span className="risk-dd-label">daily loss used</span>
              <strong className={`risk-dd-value mono ${lossTone}`} data-risk-daily>
                {pct(risk?.daily_loss_pct_used)}
              </strong>
              <span className="muted small">
                {money(risk?.daily_loss_used)} / {money(risk?.daily_loss_limit)} USD limit
              </span>
            </div>
            <div className="risk-dd-cell">
              <span className="risk-dd-label">trades today</span>
              <strong className="risk-dd-value mono" data-risk-trades>
                {risk?.daily_trades ?? 0} / {cap(risk?.max_trades_per_day)}
              </strong>
              <span className="muted small">
                daily P&amp;L {money(risk?.daily_pnl)} USD
              </span>
            </div>
            <div className="risk-dd-cell">
              <span className="risk-dd-label">equity / peak</span>
              <strong className="risk-dd-value mono" data-risk-equity>{money(data.equity)}</strong>
              <span className="muted small">
                base {money(risk?.initial_capital)} · {data.mode ?? "paper"}
              </span>
            </div>
          </div>

          <DrawdownChart points={data.curve ?? []} />

          {typeof data.recovery_pct === "number" ? (
            <p className={`risk-dd-recovery small ${data.underwater ? "tone-warn" : "tone-ok"}`} data-risk-recovery>
              {data.underwater
                ? `needs +${pct(data.recovery_pct, 2)} to recover peak ${money(data.peak_equity)}`
                : `at the peak · no recovery needed`}
            </p>
          ) : null}

          {(data.worst_periods ?? []).length ? (
            <div className="risk-dd-periods" data-risk-worst>
              <span className="risk-dd-label">worst periods</span>
              <ol>
                {(data.worst_periods ?? []).slice(0, 3).map((period, index) => (
                  <li key={`${period.peak_ts ?? ""}-${period.trough_ts ?? ""}-${index}`} data-risk-period>
                    <b className="mono">-{pct(period.depth_pct, 1).replace("-", "")}</b>
                    <span className="muted small">
                      {money(period.peak_equity)} → {money(period.trough_equity)} · {shortDate(period.peak_ts)} to {shortDate(period.trough_ts)}
                    </span>
                    <span className={`badge ${period.recovered ? "badge-acked" : "badge-warn"}`}>
                      {period.recovered
                        ? `recovered in ${span(period.recovery_s)}`
                        : `open ${span(period.duration_s)}`}
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          ) : null}

          <div className="risk-dd-foot muted small">
            <span data-risk-points>{data.window ?? range} · {data.points} closed points</span>
            {data.range_start ? <span>since {data.range_start.slice(0, 16).replace("T", " ")}</span> : null}
            {auto ? (
              <span data-risk-auto>
                auto {auto.risk_per_trade_pct}% risk · {auto.max_trades_per_day} trades/day · daily loss {auto.max_daily_loss_pct}%
              </span>
            ) : null}
            {risk?.max_drawdown_limit_pct ? (
              <span>configured drawdown cap {pct(risk.max_drawdown_limit_pct, 1)}</span>
            ) : (
              <span>no configured drawdown cap · alerts at {pct(data.drawdown_alert_pct, 0)} / {pct(data.drawdown_critical_pct, 0)}</span>
            )}
            {data.blocked ? <span className="tone-warn">engine blocked</span> : null}
          </div>
        </>
      ) : loading ? (
        <p className="empty muted small">reading risk limits…</p>
      ) : null}
    </section>
  );
}
