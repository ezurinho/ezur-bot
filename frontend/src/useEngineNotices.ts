import { useEffect, useRef } from "react";
import { api } from "./api";
import { engineBanner, tradeClosedNotice, type EngineBannerInfo } from "./engineNotice";
import type { ToastInput } from "./toast";
import type { SnapshotData } from "./types";
import { marketFreshness, snapshotAgeLabel, stallNotice, type Freshness, type LinkState } from "./utils";

/**
 * The shell's engine notices:
 * - the bar while the engine is stopped, paused or in error (a condition);
 * - the toast when a trade closes (an event), with the newest trade result
 *   and a button that opens History;
 * - the toast when the market feed goes stale and when it comes back, once
 *   per change, never on the first snapshot.
 */
export function useEngineNotices(
  snapshot: SnapshotData | null,
  connection: LinkState,
  lastUpdate: number | null,
  nowMs: number,
  push: (toast: ToastInput) => number,
  onOpenHistory: () => void,
): EngineBannerInfo | null {
  const silent = snapshotAgeLabel(connection, lastUpdate, nowMs);
  const banner = engineBanner(snapshot?.status ?? null, connection, silent !== null);
  const tradesSeen = useRef<number | null>(null);
  const tradesToday = snapshot?.risk.daily_trades ?? null;
  useEffect(() => {
    if (tradesToday === null) return;
    const previous = tradesSeen.current;
    tradesSeen.current = tradesToday;
    if (previous === null || tradesToday <= previous) return;
    const closed = tradesToday - previous;
    const action = { label: "open History", run: onOpenHistory };
    const show = (trade?: Record<string, unknown> | null) =>
      push({ ...tradeClosedNotice(closed, trade), action });
    if (typeof api.trades !== "function") {
      show();
      return;
    }
    api
      .trades({ limit: 1 })
      .then((rows) => show(Array.isArray(rows) && rows.length ? rows[0] : null))
      .catch(() => show());
  }, [tradesToday, push, onOpenHistory]);

  // The server grades the feed with the timeframe in mind (a 4h candle stays
  // fresh for hours); the wall-clock label only says how old the last candle is.
  const quality = snapshot?.data.quality ?? "unknown";
  const tone: Freshness["tone"] =
    quality === "ok" ? "live" : quality === "degraded" ? "lag" : quality === "stale" ? "stale" : "none";
  const label = marketFreshness(snapshot?.data.last_bar_ts ?? null, nowMs, snapshot?.strategy?.timeframe).label;
  const freshSeen = useRef<Freshness["tone"] | undefined>(undefined);
  useEffect(() => {
    if (connection !== "open" || silent !== null) return;
    const previous = freshSeen.current;
    freshSeen.current = tone;
    const notice = stallNotice(previous, tone, label);
    if (notice) push({ ...notice, ttl: 8000 });
  }, [connection, silent, tone, label, push]);

  return banner;
}
