import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { BrainPayload } from "../brain";
import { actionWord, curveValues, presetFromBase, presetMoves } from "../brain";
import { Sparkline } from "./Sparkline";

const POLL_MS = 5000;

/**
 * The visible "brain": one sentence that says what the bot is doing and why,
 * plus the panic button, today's summary and the live auto preset. It reads
 * `/api/brain` (real snapshot + real closed history) and refreshes every few
 * seconds so the sentence follows the engine without a reload.
 */
export function BrainPanel() {
  const [brain, setBrain] = useState<BrainPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [modeBusy, setModeBusy] = useState(false);
  const alive = useRef(true);

  const load = useCallback(() => {
    Promise.resolve(api.brain?.())
      .then((payload) => {
        if (!payload) return;
        if (!alive.current) return;
        setBrain(payload);
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!alive.current) return;
        setError(cause instanceof Error ? cause.message : "brain unavailable");
      });
  }, []);

  useEffect(() => {
    alive.current = true;
    load();
    const timer = window.setInterval(load, POLL_MS);
    return () => {
      alive.current = false;
      window.clearInterval(timer);
    };
  }, [load]);

  const togglePanic = async () => {
    if (!brain) return;
    setBusy(true);
    try {
      if (brain.decision.panic || brain.manual_panic) await api.panicOff();
      else await api.panicOn();
      load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "panic failed");
    } finally {
      setBusy(false);
    }
  };

  const chooseMode = async (next: "auto" | "manual") => {
    if (!brain || modeBusy || (brain.auto_mode ?? "auto") === next) return;
    if (typeof api.setAutoMode !== "function") return;
    setModeBusy(true);
    try {
      await api.setAutoMode(next);
      load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "risk mode failed");
    } finally {
      setModeBusy(false);
    }
  };

  if (!brain) {
    return (
      <section className="brain-panel brain-loading" data-brain data-state="loading" aria-live="polite">
        <span className="brain-dot" aria-hidden="true" />
        <p className="brain-sentence">{error ? `Brain offline: ${error}` : "Reading the brain…"}</p>
      </section>
    );
  }

  const { decision, today, preset, risk_now: riskNow, stats } = brain;
  const move = presetMoves(preset, riskNow);
  const fromBase = presetFromBase(preset);
  const autoMode = brain.auto_mode ?? "auto";
  const changes = brain.auto_changes ?? [];
  const feed = brain.decisions ?? [];
  const curves = brain.curves;
  const equityValues = curveValues(curves, "equity");
  const drawdownValues = curveValues(curves, "drawdown");
  const riskValues = curveValues(curves, "risk");
  const charts: { key: "equity" | "drawdown" | "risk"; label: string; values: number[]; now: string; empty: string }[] = [
    {
      key: "equity",
      label: "equity",
      values: equityValues,
      now: curves?.equity_now != null ? curves.equity_now.toLocaleString(undefined, { maximumFractionDigits: 0 }) : "—",
      empty: "no closed trades yet",
    },
    {
      key: "drawdown",
      label: "drawdown",
      values: drawdownValues,
      now: `${(curves?.drawdown_now_pct ?? 0).toFixed(1)}%`,
      empty: "no drawdown yet",
    },
    {
      key: "risk",
      label: "risk per trade",
      values: riskValues,
      now: `${riskNow.risk_per_trade_pct}%`,
      empty: "risk at base preset",
    },
  ];
  const panicking = decision.panic;
  const winRate = Math.round((stats.win_rate || 0) * 100);

  return (
    <section
      className={`brain-panel brain-${decision.tone}`}
      data-brain
      data-state={decision.tone}
      data-action={decision.action}
      data-panic={panicking ? "true" : "false"}
      aria-live="polite"
    >
      <header className="brain-head">
        <span className="brain-title">
          <span className="brain-dot" aria-hidden="true" />
          brain
        </span>
        <span className="brain-chip" data-brain-action>
          {actionWord(decision.action)}
        </span>
        <span className="brain-chip brain-chip-soft" data-brain-bucket>
          {decision.bucket}
        </span>
        <span className="brain-mode-switch" role="group" aria-label="risk mode" data-brain-mode={autoMode}>
          <button
            type="button"
            className={autoMode === "manual" ? "on" : ""}
            aria-pressed={autoMode === "manual"}
            data-brain-mode-btn="manual"
            onClick={() => void chooseMode("manual")}
            disabled={modeBusy}
            title="Manual: the bot keeps the saved risk values"
          >
            manual
          </button>
          <button
            type="button"
            className={autoMode === "auto" ? "on" : ""}
            aria-pressed={autoMode === "auto"}
            data-brain-mode-btn="auto"
            onClick={() => void chooseMode("auto")}
            disabled={modeBusy}
            title="Auto: the bot tunes risk from live results"
          >
            auto
          </button>
        </span>
        <button
          type="button"
          className={`brain-panic${panicking ? " on" : ""}`}
          onClick={() => void togglePanic()}
          disabled={busy}
          data-panic-toggle
          aria-pressed={panicking}
          title={panicking ? "Resume trading" : "Stop new entries now"}
        >
          {panicking ? "resume" : "panic mode"}
        </button>
      </header>

      <p className="brain-sentence" data-brain-sentence>
        {decision.sentence}
      </p>

      <div className="brain-chips" data-brain-reasons>
        {decision.reasons.slice(0, 3).map((reason) => (
          <span className="brain-chip brain-chip-soft" key={reason}>
            {reason}
          </span>
        ))}
      </div>

      <div className="brain-grid">
        <div className="brain-cell">
          <span className="brain-label">today</span>
          <strong className={`brain-value${today.pnl > 0 ? " good" : today.pnl < 0 ? " bad" : ""}`} data-brain-today>
            {today.pnl > 0 ? "+" : ""}
            {today.pnl.toLocaleString(undefined, { maximumFractionDigits: 0 })}
          </strong>
          <span className="brain-sub" data-brain-today-sentence>
            {today.sentence}
          </span>
        </div>
        <div className="brain-cell">
          <span className="brain-label">edge</span>
          <strong className="brain-value">{stats.trades ? `${winRate}% win` : "—"}</strong>
          <span className="brain-sub">
            {stats.trades ? `${stats.expectancy_r.toFixed(2)}R · ${stats.trades} trades` : "no closed trades yet"}
          </span>
        </div>
        <div className="brain-cell">
          <span className="brain-label">auto preset</span>
          <strong className="brain-value" data-brain-preset>
            {preset.risk_per_trade_pct}% risk
          </strong>
          <span className="brain-sub">
            {preset.max_trades_per_day} trades/day · {preset.max_daily_loss_pct}% daily cap
          </span>
          {move ? (
            <span className="brain-sub brain-move" data-brain-move>
              {`live: ${move}`}
            </span>
          ) : null}
        </div>
      </div>

      <div className="brain-preset-why" data-brain-preset-why data-basis-trades={preset.basis?.trades ?? ""}>
        <div className="brain-preset-head">
          <span className="brain-label">auto preset · what changed and why</span>
          <span
            className={`brain-preset-shift${fromBase.length ? " moved" : ""}`}
            data-brain-from-base
          >
            {fromBase.length ? `from base: ${fromBase.join(" · ")}` : "at base preset: no change"}
          </span>
        </div>
        {preset.explained?.length ? (
          <ul className="brain-evidence">
            {preset.explained.map((row) => (
              <li
                key={row.label}
                className={`brain-evidence-row tone-${row.tone ?? "plain"}`}
                data-preset-evidence={row.label}
              >
                <span className="brain-evidence-label">{row.label}</span>
                <span className="brain-evidence-text">{row.text}</span>
              </li>
            ))}
          </ul>
        ) : null}
        <p className="brain-preset-rule" data-brain-preset-rule>
          <span className="brain-evidence-label">rule</span>
          <span>{preset.reasons.join(" · ")}</span>
        </p>
        {preset.forward?.text ? (
          <p
            className={`brain-preset-rule brain-preset-forward${preset.forward.clears ? " clears" : ""}`}
            data-brain-forward
            data-forward-trades={preset.forward.trades}
            data-forward-clears={preset.forward.clears ? "yes" : "no"}
          >
            <span className="brain-evidence-label">forward vs base</span>
            <span>{preset.forward.text}</span>
          </p>
        ) : null}
      </div>

      <div className="brain-charts" data-brain-charts data-points={curves?.points ?? 0}>
        {charts.map((chart) => (
          <div className="brain-chart" key={chart.key} data-brain-chart={chart.key} data-count={chart.values.length}>
            <div className="brain-chart-head">
              <span className="brain-label">{chart.label}</span>
              <strong className="brain-chart-now" data-brain-chart-now={chart.key}>
                {chart.now}
              </strong>
            </div>
            {chart.values.length >= 2 ? (
              <Sparkline values={chart.values} height={34} label={`${chart.label} over ${chart.values.length} points`} />
            ) : (
              <p className="brain-empty">{chart.empty}</p>
            )}
          </div>
        ))}
      </div>

      <div className="brain-live">
        <div className="brain-list" data-brain-changes data-count={changes.length}>
          <span className="brain-label">auto changes</span>
          {changes.length === 0 ? (
            <p className="brain-empty">no auto changes yet · risk stays at the base preset until the history moves it</p>
          ) : (
            <ul>
              {changes.slice(0, 4).map((change) => (
                <li key={change.ts} data-auto-change>
                  <span className="brain-time" title={change.ts}>
                    {change.ts.slice(11, 16)}
                  </span>
                  <span className="brain-line">{change.line}</span>
                  <span className="brain-why">{change.reasons[0]}</span>
                  {change.effect ? (
                    <span className="brain-effect" data-auto-effect>
                      effect: {change.effect}
                    </span>
                  ) : null}
                  <span className="brain-nums">
                    {change.numbers.trades} trades · win {change.numbers.win_rate}% ·{" "}
                    {change.numbers.expectancy_r >= 0 ? "+" : ""}
                    {change.numbers.expectancy_r}R · DD {change.numbers.drawdown_pct}% · streak {change.numbers.loss_streak}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="brain-list" data-brain-feed data-count={feed.length}>
          <span className="brain-label">live decisions</span>
          {feed.length === 0 ? (
            <p className="brain-empty">no decisions logged yet</p>
          ) : (
            <ul>
              {feed.slice(0, 5).map((item, index) => (
                <li key={`${item.ts}-${index}`}>
                  <span className="brain-time" title={item.ts ?? ""}>
                    {(item.ts ?? "").slice(11, 16)}
                  </span>
                  <span className={`brain-kind brain-kind-${item.level ?? "info"}`}>{item.kind}</span>
                  <span className="brain-line">{item.message}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </section>
  );
}
