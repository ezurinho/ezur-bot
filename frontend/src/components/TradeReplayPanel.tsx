import { useEffect, useState } from "react";
import { api, type TradeReplayBar, type TradeReplaySummary } from "../api";
import { formatValue } from "../utils";

/**
 * Trade replay card (History).
 *
 * Reads `GET /api/trades/{id}/replay`: the candles while one closed trade was
 * open plus a few candles on each side, with the move in R at each bar. The
 * card steps through the candles one by one and never invents a price or an
 * order inside a candle.
 */
export const REPLAY_WIDTH = 640;
export const REPLAY_HEIGHT = 220;
export const REPLAY_PAD = 14;
export const REPLAY_STEP_MS = 700;

export function replayReasonText(reason: string | null | undefined): string {
  if (reason === "no candles available") {
    return "No candles yet. Start the engine so it loads the public candles.";
  }
  if (reason === "uncovered") return "The candles do not reach this trade yet.";
  if (reason === "misaligned") return "The candles are on a different timeframe than this trade.";
  if (reason === "candles are for another symbol") return "The candles are for another symbol.";
  if (reason === "invalid trade") return "This trade cannot be replayed.";
  return "This trade cannot be replayed yet.";
}

export function replayR(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}R`;
}

export function replayPrice(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return formatValue(value, "price");
}

export interface ReplayRange {
  min: number;
  max: number;
}

export function replayRange(
  bars: TradeReplayBar[],
  extras: (number | null | undefined)[] = [],
): ReplayRange | null {
  const values: number[] = [];
  for (const bar of bars ?? []) {
    if ([bar.o, bar.h, bar.l, bar.c].every((value) => typeof value === "number" && Number.isFinite(value))) {
      values.push(bar.h, bar.l);
    }
  }
  for (const extra of extras) {
    if (typeof extra === "number" && Number.isFinite(extra)) values.push(extra);
  }
  if (values.length === 0) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  if (min === max) return { min: min - 1, max: max + 1 };
  const margin = (max - min) * 0.06;
  return { min: min - margin, max: max + margin };
}

export function replayY(
  price: number,
  range: ReplayRange,
  height = REPLAY_HEIGHT,
  pad = REPLAY_PAD,
): number {
  const span = range.max - range.min;
  if (!Number.isFinite(span) || span <= 0) return height / 2;
  const clamped = Math.min(range.max, Math.max(range.min, price));
  return pad + ((range.max - clamped) / span) * (height - pad * 2);
}

export function replayStepText(replay: TradeReplaySummary, step: number): string {
  const bars = replay.bars ?? [];
  if (bars.length === 0) return "No candles";
  const index = Math.min(bars.length - 1, Math.max(0, Math.floor(step)));
  const bar = bars[index];
  const open = replay.open_index ?? 0;
  const close = replay.close_index ?? bars.length - 1;
  const where = index < open ? "before entry" : index > close ? "after exit" : "in trade";
  return `Candle ${index + 1} of ${bars.length} · ${where} · close ${replayPrice(bar.c)}`;
}

export function replayStepR(replay: TradeReplaySummary, step: number): number | null {
  const bars = replay.bars ?? [];
  if (bars.length === 0) return null;
  const index = Math.min(bars.length - 1, Math.max(0, Math.floor(step)));
  const value = bars[index]?.r_close;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export function replayBestWorst(replay: TradeReplaySummary): string {
  const best = typeof replay.best_r === "number" && Number.isFinite(replay.best_r) ? replay.best_r : null;
  const worst = typeof replay.worst_r === "number" && Number.isFinite(replay.worst_r) ? replay.worst_r : null;
  if (best === null && worst === null) return "—";
  return `Best ${replayR(best)} · worst ${replayR(worst)}`;
}

export function TradeReplayPanel({
  tradeId,
  onClose,
}: {
  tradeId: number | string | null;
  onClose?: () => void;
}) {
  const [replay, setReplay] = useState<TradeReplaySummary | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(false);
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (tradeId === null || tradeId === undefined || tradeId === "") {
      setReplay(null);
      setError(false);
      setLoading(false);
      setPlaying(false);
      return;
    }
    let cancelled = false;
    setReplay(null);
    setError(false);
    setLoading(true);
    setPlaying(false);
    if (typeof api.tradeReplay !== "function") {
      setError(true);
      setLoading(false);
      return;
    }
    api
      .tradeReplay(tradeId)
      .then((payload) => {
        if (cancelled) return;
        setReplay(payload);
        setStep(payload.open_index ?? 0);
        setLoading(false);
      })
      .catch(() => {
        if (cancelled) return;
        setError(true);
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tradeId]);

  const count = replay?.bars?.length ?? 0;
  const last = Math.max(0, count - 1);
  const safeStep = Math.min(last, Math.max(0, step));
  const closeIndex = replay?.close_index ?? last;

  useEffect(() => {
    if (!playing || !replay?.available || count === 0) return;
    const timer = window.setInterval(() => {
      setStep((current) => Math.min(closeIndex, current + 1));
    }, REPLAY_STEP_MS);
    return () => window.clearInterval(timer);
  }, [playing, replay, count, closeIndex]);

  useEffect(() => {
    if (playing && safeStep >= closeIndex) setPlaying(false);
  }, [playing, safeStep, closeIndex]);

  if (tradeId === null || tradeId === undefined || tradeId === "") return null;

  const togglePlay = () => {
    if (!replay?.available || count === 0) return;
    if (playing) {
      setPlaying(false);
      return;
    }
    if (safeStep >= closeIndex) setStep(replay.open_index ?? 0);
    setPlaying(true);
  };

  const bars = replay?.bars ?? [];
  const entry = replay?.trade.entry_price ?? null;
  const stop = replay?.trade.stop_price ?? null;
  const target = replay?.trade.target_price ?? null;
  const range = replay?.available ? replayRange(bars, [entry, stop, target]) : null;
  const slot = count > 0 ? (REPLAY_WIDTH - REPLAY_PAD * 2) / count : 0;
  const bodyWidth = Math.max(2, Math.min(14, slot * 0.6));
  const xAt = (index: number) => REPLAY_PAD + slot * (index + 0.5);
  const stepR = replay ? replayStepR(replay, safeStep) : null;

  return (
    <section className="trade-replay" data-trade-replay>
      <header className="trade-replay-head">
        <div>
          <span className="simple-label">Replay</span>
          <h3>Trade replay</h3>
        </div>
        <div className="trade-replay-meta">
          {replay?.available ? (
            <span className="badge">
              {replay.trade.side} {replay.trade.symbol}
              {replay.timeframe ? ` · ${replay.timeframe}` : ""}
            </span>
          ) : null}
          {onClose ? (
            <button type="button" className="btn btn-ghost" data-replay-close onClick={onClose}>
              close
            </button>
          ) : null}
        </div>
      </header>
      {loading ? <p className="empty">Loading…</p> : null}
      {error ? <p className="empty tone-warn">The replay could not be loaded.</p> : null}
      {!loading && !error && replay && !replay.available ? (
        <p className="empty" data-replay-unavailable>
          {replayReasonText(replay.reason)}
        </p>
      ) : null}
      {!loading && !error && replay && replay.available ? (
        <>
          <p className="muted small" data-replay-trade>
            {replay.trade.side} {replay.trade.symbol} · entry {replayPrice(replay.trade.entry_price)} ·
            exit {replayPrice(replay.trade.exit_price)} · result {replayR(replay.realized_r)}
          </p>
          <svg
            className="trade-replay-chart"
            viewBox={`0 0 ${REPLAY_WIDTH} ${REPLAY_HEIGHT}`}
            role="img"
            aria-label="Trade replay candles"
          >
            {range ? (
              <>
                {entry !== null ? (
                  <>
                    <line
                      className="replay-line entry"
                      x1={REPLAY_PAD}
                      x2={REPLAY_WIDTH - REPLAY_PAD}
                      y1={replayY(entry, range)}
                      y2={replayY(entry, range)}
                    />
                    <text
                      className="replay-label entry"
                      x={REPLAY_WIDTH - REPLAY_PAD - 2}
                      y={replayY(entry, range) - 4}
                      textAnchor="end"
                    >
                      entry {replayPrice(entry)}
                    </text>
                  </>
                ) : null}
                {stop !== null ? (
                  <>
                    <line
                      className="replay-line stop"
                      x1={REPLAY_PAD}
                      x2={REPLAY_WIDTH - REPLAY_PAD}
                      y1={replayY(stop, range)}
                      y2={replayY(stop, range)}
                    />
                    <text
                      className="replay-label stop"
                      x={REPLAY_WIDTH - REPLAY_PAD - 2}
                      y={replayY(stop, range) - 4}
                      textAnchor="end"
                    >
                      stop {replayPrice(stop)}
                    </text>
                  </>
                ) : null}
                {target !== null ? (
                  <>
                    <line
                      className="replay-line target"
                      x1={REPLAY_PAD}
                      x2={REPLAY_WIDTH - REPLAY_PAD}
                      y1={replayY(target, range)}
                      y2={replayY(target, range)}
                    />
                    <text
                      className="replay-label target"
                      x={REPLAY_WIDTH - REPLAY_PAD - 2}
                      y={replayY(target, range) - 4}
                      textAnchor="end"
                    >
                      target {replayPrice(target)}
                    </text>
                  </>
                ) : null}
                {bars.map((bar, index) => {
                  const x = xAt(index);
                  const up = bar.c >= bar.o;
                  const yHigh = replayY(bar.h, range);
                  const yLow = replayY(bar.l, range);
                  const yOpen = replayY(bar.o, range);
                  const yClose = replayY(bar.c, range);
                  const top = Math.min(yOpen, yClose);
                  const height = Math.max(1, Math.abs(yClose - yOpen));
                  return (
                    <g
                      key={`${bar.t}-${index}`}
                      className={`replay-candle ${up ? "up" : "down"}${
                        bar.in_trade ? "" : " dim"
                      }${index === safeStep ? " current" : ""}`}
                      data-replay-bar={index}
                    >
                      <line x1={x} x2={x} y1={yHigh} y2={yLow} />
                      <rect
                        x={x - bodyWidth / 2}
                        y={top}
                        width={bodyWidth}
                        height={height}
                      />
                    </g>
                  );
                })}
                {replay.close_index !== null && replay.trade.exit_price !== null ? (
                  <circle
                    className="replay-exit"
                    cx={xAt(replay.close_index)}
                    cy={replayY(replay.trade.exit_price, range)}
                    r="4"
                  />
                ) : null}
                <line
                  className="replay-playhead"
                  x1={xAt(safeStep)}
                  x2={xAt(safeStep)}
                  y1={REPLAY_PAD}
                  y2={REPLAY_HEIGHT - REPLAY_PAD}
                />
              </>
            ) : null}
          </svg>
          <div className="replay-controls">
            <button
              type="button"
              className="btn btn-ghost"
              data-replay-prev
              disabled={safeStep <= 0}
              onClick={() => {
                setPlaying(false);
                setStep((current) => Math.max(0, current - 1));
              }}
            >
              prev
            </button>
            <button type="button" className="btn" data-replay-play onClick={togglePlay}>
              {playing ? "pause" : "play"}
            </button>
            <button
              type="button"
              className="btn btn-ghost"
              data-replay-next
              disabled={safeStep >= last}
              onClick={() => {
                setPlaying(false);
                setStep((current) => Math.min(last, current + 1));
              }}
            >
              next
            </button>
            <input
              type="range"
              min={0}
              max={last}
              value={safeStep}
              aria-label="Replay candle"
              data-replay-slider
              onChange={(event) => {
                setPlaying(false);
                setStep(Number(event.target.value));
              }}
            />
          </div>
          <div className="replay-readout">
            <span data-replay-step>{replayStepText(replay, safeStep)}</span>
            <strong
              data-replay-r
              className={
                stepR === null || stepR === 0 ? "" : stepR > 0 ? "tone-good" : "tone-bad"
              }
            >
              {replayR(stepR)}
            </strong>
            <span className="muted" data-replay-best-worst>
              {replayBestWorst(replay)}
            </span>
          </div>
          <p className="muted small review-note">{replay.note}</p>
        </>
      ) : null}
    </section>
  );
}
