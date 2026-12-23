import { useEffect, useState } from "react";
import { api } from "../api";
import type { HistoryLabResponse } from "../api";

function signed(value: number, digits = 2): string {
  if (!Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(digits)}%`;
}

function curvePath(points: { t: number; equity: number }[], width: number, height: number): string {
  if (points.length < 2) return "";
  const values = points.map((p) => p.equity);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = width / (points.length - 1);
  return points
    .map((p, i) => {
      const x = i * step;
      const y = height - ((p.equity - min) / span) * height;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

/**
 * History lab card: the walk-forward result on years of old candles.
 *
 * Equity curve, drawdown, win rate, profit factor, Sharpe, profit per year
 * against buy and hold, the saved winning preset and the bootstrap p-value.
 * Reads `/api/history-lab` once on mount: one request, no polling.
 */
export function BacktestCard() {
  const [data, setData] = useState<HistoryLabResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const next = await api.historyLab?.();
        if (alive && next) setData(next);
      } catch (cause: unknown) {
        if (!alive) return;
        setError(cause instanceof Error && cause.message ? cause.message : "history lab unavailable");
      }
    };
    void load();
    return () => {
      alive = false;
    };
  }, []);

  if (!data && !error) {
    return (
      <section className="card backtest-card backtest-loading" data-backtest data-state="loading" aria-label="backtest">
        <header className="backtest-head">
          <h3>backtest</h3>
          <span className="chip">history lab</span>
        </header>
        <p className="muted small">reading the history lab…</p>
      </section>
    );
  }

  if (error || !data?.available) {
    return (
      <section className="card backtest-card" data-backtest data-state="empty" aria-label="backtest">
        <header className="backtest-head">
          <h3>backtest</h3>
          <span className="chip">history lab</span>
        </header>
        <p className="muted small" data-backtest-empty>
          {error ? `history lab unavailable · ${error}` : "no backtest yet · run python -m server.history_lab"}
        </p>
      </section>
    );
  }

  const oos = data.oos ?? {};
  const curve = data.curve ?? [];
  const years = oos.yearly ?? [];
  const params = data.memory?.params ?? {};
  const boot = oos.bootstrap;
  const range = data.range;
  const W = 320;
  const H = 84;
  const path = curvePath(curve, W, H);
  const start = curve[0]?.equity ?? 1000;
  const yearsLabel = range?.start && range?.end ? `${range.start} → ${range.end} · ${range.interval ?? "1h"}` : data.method ?? "walk-forward";

  return (
    <section
      className="card backtest-card"
      data-backtest
      data-state={data.memory?.enabled ? "enabled" : "disabled"}
      aria-label="backtest"
    >
      <header className="backtest-head">
        <h3>backtest</h3>
        <span className="chip">history lab</span>
        <span className="backtest-range">{yearsLabel}</span>
      </header>

      <div className="backtest-top">
        <div className="backtest-curve" aria-label="out-of-sample equity curve">
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img">
            <defs>
              <linearGradient id="btFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.28" />
                <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
              </linearGradient>
            </defs>
            <line x1="0" y1={H - ((start - (Math.min(...curve.map((p) => p.equity)) || start)) /
              ((Math.max(...curve.map((p) => p.equity)) - Math.min(...curve.map((p) => p.equity))) || 1)) * H}
              x2={W} y2={H - ((start - (Math.min(...curve.map((p) => p.equity)) || start)) /
              ((Math.max(...curve.map((p) => p.equity)) - Math.min(...curve.map((p) => p.equity))) || 1)) * H}
              className="backtest-base" />
            {path ? <path d={`${path} L${W},${H} L0,${H} Z`} fill="url(#btFill)" /> : null}
            {path ? <path d={path} className="backtest-line" data-backtest-curve /> : null}
          </svg>
        </div>
        <div className="backtest-kpis">
          <div className="backtest-kpi">
            <span className="brain-label">out-of-sample</span>
            <strong className={Number(oos.net_pct) >= 0 ? "good" : "bad"} data-backtest-net>
              {signed(Number(oos.net_pct ?? 0))}
            </strong>
            <span className="brain-sub">{oos.trades ?? 0} trades after fees</span>
          </div>
          <div className="backtest-kpi">
            <span className="brain-label">max drawdown</span>
            <strong>{Number(oos.max_drawdown_pct ?? 0).toFixed(1)}%</strong>
          </div>
          <div className="backtest-kpi">
            <span className="brain-label">win rate</span>
            <strong>{Number(oos.win_rate ?? 0).toFixed(1)}%</strong>
          </div>
          <div className="backtest-kpi">
            <span className="brain-label">profit factor</span>
            <strong>{Number(oos.profit_factor ?? 0).toFixed(2)}</strong>
          </div>
          <div className="backtest-kpi">
            <span className="brain-label">sharpe</span>
            <strong>{Number(oos.sharpe ?? 0).toFixed(2)}</strong>
          </div>
          {boot ? (
            <div className="backtest-kpi">
              <span className="brain-label">bootstrap p</span>
              <strong className={boot.significant ? "good" : ""}>{boot.p_value.toFixed(3)}</strong>
              <span className="brain-sub">{boot.significant ? "edge above luck" : "not significant yet"}</span>
            </div>
          ) : null}
        </div>
      </div>

      {years.length > 0 ? (
        <table className="backtest-years" data-backtest-years>
          <thead>
            <tr>
              <th>year</th>
              <th>pair</th>
              <th>bot</th>
              <th>buy &amp; hold</th>
              <th>trades</th>
            </tr>
          </thead>
          <tbody>
            {years.map((row) => (
              <tr key={`${row.year}-${row.symbol}`}>
                <td>{row.year}</td>
                <td className="mono">{row.symbol.replace("USDT", "")}</td>
                <td className={row.net_pct >= 0 ? "good" : "bad"}>{signed(row.net_pct)}</td>
                <td className={row.buy_hold_pct >= 0 ? "good" : "bad"}>{signed(row.buy_hold_pct)}</td>
                <td>{row.trades}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}

      <footer className="backtest-foot">
        <span data-backtest-preset>
          {data.memory?.enabled
            ? `history lab preset (Auto): channel ${params.channel ?? "—"} · stop ${params.stop_atr ?? "—"} ATR · RR ${params.rr ?? "—"}`
            : "preset off: out-of-sample not positive after fees"}
        </span>
        {data.preregistration_sha256 ? (
          <span className="mono muted small" title={data.preregistration_sha256}>
            hash {data.preregistration_sha256.slice(0, 12)}
          </span>
        ) : null}
      </footer>
    </section>
  );
}
