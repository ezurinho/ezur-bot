import type { SnapshotData } from "./types";

/**
 * Why the bot is not trading right now, in one line.
 *
 * The hero already says "working" or "waiting"; when the engine is running
 * and nothing blocks it, the operator still asks "so why no trade?". This
 * pure helper answers with the real engine facts only: feed quality, the
 * session window and the time left until the strategy candle closes. It never
 * invents a reason the snapshot does not support.
 */
export interface IdleReason {
  code: "feed_down" | "weekend" | "waiting_candle" | "no_signal";
  text: string;
}

const TIMEFRAME_MINUTES: Record<string, number> = {
  "1m": 1,
  "3m": 3,
  "5m": 5,
  "15m": 15,
  "30m": 30,
  "1h": 60,
  "2h": 120,
  "4h": 240,
  "1d": 1440,
};

export function timeframeMinutes(timeframe: string | null | undefined): number {
  return TIMEFRAME_MINUTES[String(timeframe ?? "")] ?? 240;
}

/** Minutes until the next close of the strategy candle, from `nowMs`. */
export function minutesToCandleClose(timeframe: string | null | undefined, nowMs: number): number {
  const size = timeframeMinutes(timeframe) * 60_000;
  const next = (Math.floor(nowMs / size) + 1) * size;
  return Math.max(0, Math.round((next - nowMs) / 60_000));
}

export function idleReason(snapshot: SnapshotData | null, nowMs: number = Date.now()): IdleReason | null {
  if (!snapshot || snapshot.status !== "running") return null;
  if (snapshot.risk.block_reason) return null;
  if (snapshot.data.quality === "stale") {
    return {
      code: "feed_down",
      text: "Feed down: no fresh candle is arriving. It starts again by itself when the market data comes back.",
    };
  }
  if (!snapshot.session.is_open) {
    return {
      code: "weekend",
      text: "Market closed: outside the trading session. It checks again when the session opens.",
    };
  }
  const timeframe = snapshot.strategy?.timeframe ?? snapshot.chart?.timeframe ?? "4h";
  const left = minutesToCandleClose(timeframe, nowMs);
  if (left > 1) {
    const next = new Date(nowMs + left * 60_000).toISOString().slice(11, 16);
    return {
      code: "waiting_candle",
      text: `Waiting for candle close: the ${timeframe} candle closes in ${left} min (${next} UTC).`,
    };
  }
  return {
    code: "no_signal",
    text: `No signal: the ${timeframe} candle is closed and the price does not meet the entry rule. It checks again at the next close.`,
  };
}
