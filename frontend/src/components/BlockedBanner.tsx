import { useEffect, useState } from "react";
import { api } from "../api";
import { rejectionAge } from "../rejectionAge";
import { unblockHint } from "../reasons";
import { useStore } from "../store";
import type { SnapshotData } from "../types";

interface EngineEvent {
  ts?: string;
  level?: string;
  category?: string;
  message?: string;
}

function ago(iso: string | undefined, now: number): string | null {
  if (!iso) return null;
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return null;
  const seconds = Math.max(0, Math.round((now - ts) / 1000));
  if (seconds < 90) return `${seconds}s ago`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 90) return `${minutes} min ago`;
  return `${Math.round(minutes / 60)}h ago`;
}

/**
 * Reasons that are not a brake: the engine is still healthy and it is simply not necessary to open
 * another now. Painting them as “risk lock” in red turns the status
 *Normal to have live operation on an alarm.
 */
const ROUTINE_BLOCK = new Set([
  "position_open",
  "order_pending",
  "cooldown_active",
  "outside_window",
  "excluded_window",
  "no_price",
  "stale_order",
  "stale_signal",
  "below_min_notional",
  "gap_through_stop",
  "gap_through_target",
]);

/**
 * Engine lock, dated.
 *
 * This notice provides what only he knows: when was the last rejection and what
 * unlocks. The **reason** in words is put on the reasoning card that
 * goes just below; repeating it here were two identical sentences in a row.
 */
export function BlockedBanner({ snapshot }: { snapshot: SnapshotData }) {
  const risk = snapshot.risk;
  const { refresh } = useStore();
  const [lastReject, setLastReject] = useState<EngineEvent | null>(null);
  const [rebuildBusy, setRebuildBusy] = useState(false);
  const [rebuildError, setRebuildError] = useState<string | null>(null);

  const rebuildAccount = async () => {
    if (rebuildBusy || typeof api.rebuildEquity !== "function") return;
    setRebuildBusy(true);
    setRebuildError(null);
    try {
      const res = await api.rebuildEquity();
      if (!res?.ok) setRebuildError(res?.error || "could not rebuild the account");
      refresh();
    } catch (cause) {
      setRebuildError((cause as Error).message || "could not rebuild the account");
    } finally {
      setRebuildBusy(false);
    }
  };

  useEffect(() => {
    if (!risk.blocked) {
      setLastReject(null);
      return;
    }
    let cancelled = false;
    // Without level filter: the engine registers the first rejection as a `warn` and
    // the following ones as `info`, and to look only in the dated notices
    // blocking with the first cue, not the last.
    api
      .events({ limit: 60 })
      .then((rows) => {
        if (cancelled) return;
        const found = (rows as EngineEvent[]).find(
          (row) => row.category === "risk" && (row.message ?? "").includes("rechazada"),
        );
        setLastReject(found ?? null);
      })
      .catch(() => {
        /* without history the panel continues saying what is important: the reason */
      });
    return () => {
      cancelled = true;
    };
  }, [risk.blocked, risk.block_reason]);

  if (!risk.blocked) {
    return (
      <div className="why-strip why-ok" data-why="open">
        <span className="led led-live" aria-hidden="true" />
        <div>
          <b>Can operate.</b> There is no active block right now: if a cue arrives
          that meets the rules and session limits, it will be executed.
        </div>
      </div>
    );
  }

  const when = ago(lastReject?.ts, Date.now());
  const context = { lossStreakCooldownMin: risk.limits.loss_streak_cooldown_min ?? 0 };
  const hint = unblockHint(risk.block_reason, context);
  const recent = risk.rejection_recent ?? [];
  // The last entry in the book is the newest: the notice says which door it was and
  // How long ago, without inventing an age if the mark cannot be read.
  const lastEntry = recent.length > 0 ? recent[recent.length - 1] : null;
  const lastCode = lastEntry ? lastEntry.code : null;
  const lastAge = rejectionAge(lastEntry?.ts, Date.now());
  const routine = risk.block_reason !== null && ROUTINE_BLOCK.has(risk.block_reason);
  const edge = risk.edge;
  const edgeFigures =
    risk.block_reason === "edge_below_cost" &&
    edge &&
    typeof edge.expectancy_r === "number" &&
    typeof edge.cost_r === "number"
      ? { scope: edge.scope, expectancy: edge.expectancy_r, cost: edge.cost_r }
      : null;
  return (
    <div
      className={`why-strip ${routine ? "why-hold" : "why-blocked"}`}
      data-why={routine ? "hold" : "blocked"}
      data-block-reason={risk.block_reason}
    >
      <span className={`led ${routine ? "led-hold" : "led-stale"}`} aria-hidden="true" />
      <div>
        <b>{routine ? "No new entries for now" : "Active risk lock"}</b>
        <span className="why-meta">
          {risk.block_count > 0
            ? `${risk.block_count} ${risk.block_count === 1 ? "rejected signal" : "rejected signals"}`
            : "no rejected signals"}
          {when ? ` · last ${when}` : ""}
          {hint ? ` · ${hint}` : ""}
        </span>
        {typeof risk.rejection_window === "number" && risk.rejection_window > 0 ? (
          <span className="why-meta" data-rejections="24h">
            {`rejections 24h: ${risk.rejection_window}`}
          </span>
        ) : null}
        {lastCode ? (
          <span className="why-meta" data-rejection-last={lastCode}>
            {`last rejection: ${lastCode}${lastAge ? ` (${lastAge})` : ""}`}
          </span>
        ) : null}
        {recent.length > 0 ? (
          <ul className="why-recent">
            {recent.map((row) => (
              <li key={`${row.ts}-${row.code}`}>{row.explain}</li>
            ))}
          </ul>
        ) : null}
        {edgeFigures ? (
          <span className="why-meta" data-edge="blocked">
            Measured expectancy ({edgeFigures.scope}) {Math.round(edgeFigures.expectancy)} R ·
            cost per trade {Math.round(edgeFigures.cost)} R
          </span>
        ) : null}
        {risk.block_reason === "equity_mismatch" ? (
          <div className="why-action">
            <button
              type="button"
              className="btn btn-start"
              data-rebuild-account
              disabled={rebuildBusy}
              onClick={() => void rebuildAccount()}
            >
              {rebuildBusy ? "Rebuilding…" : "Rebuild account"}
            </button>
            {rebuildError ? (
              <span className="tone-bad small" data-rebuild-error>
                {rebuildError}
              </span>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}