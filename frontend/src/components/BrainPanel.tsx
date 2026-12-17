import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { BrainPayload } from "../brain";
import { actionWord, presetMoves } from "../brain";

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
          {preset.reasons[0] ? <span className="brain-sub">{preset.reasons[preset.reasons.length - 1]}</span> : null}
        </div>
      </div>
    </section>
  );
}
