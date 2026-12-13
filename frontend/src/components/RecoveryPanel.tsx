import { useMemo } from "react";
import { formatValue } from "../utils";

export interface EquityPoint {
  ts: string;
  equity: number;
}

export interface RecoveryEpisode {
  startTs: string;
  endTs: string;
  peak: number;
  trough: number;
  depth: number;
  depthPct: number;
  recovered: boolean;
  durationMs: number;
}

export interface RecoverySummary {
  baseline: number;
  baselineSource: "initial" | "first";
  netProfit: number;
  maxDrawdown: number;
  maxDrawdownPct: number;
  recoveryFactor: number | null;
  currentDrawdownPct: number;
  episodes: RecoveryEpisode[];
  longest: RecoveryEpisode | null;
  underwaterMs: number;
}

const DAY = 86_400_000;

/** A short span for a bar label. Days are useful; seconds are not. */
export function formatSpan(ms: number): string {
  const safe = Math.max(0, Number(ms) || 0);
  if (safe < 3_600_000) return `${Math.round(safe / 60_000)}m`;
  if (safe < DAY) {
    const hours = Math.floor(safe / 3_600_000);
    const minutes = Math.floor((safe % 3_600_000) / 60_000);
    return minutes ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  const days = Math.floor(safe / DAY);
  const hours = Math.floor((safe % DAY) / 3_600_000);
  return hours ? `${days}d ${hours}h` : `${days}d`;
}

/**
 * Recoveries are measured from a running peak, never from the first close.
 * The factor is net profit / deepest drawdown. The time underwater is shown
 * beside it, not mixed into it: a fast recovery and a slow one can have the
 * same factor.
 */
export function recoverySummary(
  points: EquityPoint[],
  initialCapital?: number | null,
): RecoverySummary | null {
  const clean = (points || [])
    .filter((point) => Number.isFinite(Date.parse(point.ts)) && Number.isFinite(point.equity))
    .slice()
    .sort((a, b) => Date.parse(a.ts) - Date.parse(b.ts));
  if (clean.length === 0) return null;

  const hasInitial = typeof initialCapital === "number" && Number.isFinite(initialCapital) && initialCapital > 0;
  const baseline = hasInitial ? initialCapital : clean[0].equity;
  let peak = baseline;
  let peakTs = clean[0].ts;
  let last = baseline;
  let lastTs = clean[0].ts;
  let open: RecoveryEpisode | null = null;
  const episodes: RecoveryEpisode[] = [];

  const close = (episode: RecoveryEpisode, endTs: string, recovered: boolean) => {
    episode.endTs = endTs;
    episode.recovered = recovered;
    episode.durationMs = Math.max(0, Date.parse(endTs) - Date.parse(episode.startTs));
    episodes.push(episode);
  };

  for (const point of clean) {
    last = point.equity;
    lastTs = point.ts;
    if (point.equity > peak) {
      if (open) {
        close(open, point.ts, true);
        open = null;
      }
      peak = point.equity;
      peakTs = point.ts;
    } else if (point.equity < peak) {
      if (!open) {
        open = {
          startTs: peakTs,
          endTs: point.ts,
          peak,
          trough: point.equity,
          depth: peak - point.equity,
          depthPct: peak > 0 ? ((peak - point.equity) / peak) * 100 : 0,
          recovered: false,
          durationMs: 0,
        };
      } else if (point.equity < open.trough) {
        open.trough = point.equity;
        open.depth = open.peak - point.equity;
        open.depthPct = open.peak > 0 ? (open.depth / open.peak) * 100 : 0;
      }
    } else if (open) {
      close(open, point.ts, true);
      open = null;
    }
  }

  if (open) {
    open.endTs = lastTs;
    open.durationMs = Math.max(0, Date.parse(lastTs) - Date.parse(open.startTs));
    episodes.push(open);
  }

  const deepest = episodes.reduce<RecoveryEpisode | null>(
    (best, item) => (!best || item.depth > best.depth ? item : best),
    null,
  );
  const longest = episodes.reduce<RecoveryEpisode | null>(
    (best, item) => (!best || item.durationMs > best.durationMs ? item : best),
    null,
  );
  const maxDrawdown = deepest?.depth ?? 0;
  const netProfit = last - baseline;
  const underwaterMs = episodes.reduce((sum, item) => sum + item.durationMs, 0);

  return {
    baseline,
    baselineSource: hasInitial ? "initial" : "first",
    netProfit,
    maxDrawdown,
    maxDrawdownPct: deepest?.depthPct ?? 0,
    recoveryFactor: maxDrawdown > 0 ? netProfit / maxDrawdown : null,
    currentDrawdownPct: peak > 0 ? ((last - peak) / peak) * 100 : 0,
    episodes,
    longest,
    underwaterMs,
  };
}

function money(value: number): string {
  return formatValue(value, "price", 0);
}

function factorTone(factor: number | null): string {
  if (factor === null) return "";
  if (factor >= 1) return "tone-good";
  if (factor < 0) return "tone-bad";
  return "tone-warn";
}

export function RecoveryPanel({
  points,
  baseline,
}: {
  points: EquityPoint[];
  baseline?: number | null;
}) {
  const summary = useMemo(() => recoverySummary(points, baseline), [points, baseline]);

  if (!summary || points.length < 2) {
    return (
      <section className="card recovery-card" data-recovery>
        <header className="card-header">
          <h3>Drawdown recovery</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">At least two closed operations are needed to measure a drawdown.</p>
      </section>
    );
  }

  const factor = summary.recoveryFactor;
  const factorText = factor === null ? "—" : `${factor.toFixed(1)}×`;
  const episodes = summary.episodes;
  const shown = episodes.slice(-8);
  const longest = Math.max(1, ...shown.map((item) => item.durationMs));
  const current = summary.currentDrawdownPct;
  const currentText = Math.round(current) === 0 ? "0%" : `${current.toFixed(1)}%`;

  return (
    <section className="card recovery-card" data-recovery>
      <header className="card-header">
        <h3>Drawdown recovery</h3>
        <span className="badge" data-recovery-badge>
          {episodes.length} {episodes.length === 1 ? "dip" : "dips"} · now {currentText}
        </span>
      </header>
      <div className="recovery-kpis">
        <div className="recovery-kpi" data-recovery-factor>
          <span>Recovery factor</span>
          <b className={factorTone(factor)}>{factorText}</b>
          <small>net result ÷ deepest drawdown</small>
        </div>
        <div className="recovery-kpi" data-recovery-depth>
          <span>Deepest drawdown</span>
          <b className="tone-bad">-{money(summary.maxDrawdown)}</b>
          <small>{summary.maxDrawdownPct.toFixed(1)}% from a peak</small>
        </div>
        <div className="recovery-kpi" data-recovery-longest>
          <span>Longest underwater</span>
          <b>{summary.longest ? formatSpan(summary.longest.durationMs) : "none"}</b>
          <small>{summary.longest?.recovered === false ? "still open" : "peak reached again"}</small>
        </div>
      </div>
      {episodes.length === 0 ? (
        <p className="empty">No drawdown in this record.</p>
      ) : (
        <ul className="recovery-bars" aria-label="Drawdown episodes, oldest to newest">
          {shown.map((item, index) => {
            const width = Math.max(4, Math.min(100, (item.durationMs / longest) * 100));
            const label = new Date(item.startTs).toLocaleDateString(undefined, {
              month: "2-digit",
              day: "2-digit",
            });
            return (
              <li
                key={`${item.startTs}-${index}`}
                data-recovery-episode
                data-recovered={item.recovered ? "true" : "false"}
                aria-label={`Drawdown from ${label}: ${item.depthPct.toFixed(1)} percent, ${formatSpan(item.durationMs)}, ${item.recovered ? "recovered" : "still open"}`}
              >
                <span className="recovery-date">{label}</span>
                <i className="recovery-track">
                  <b
                    className="recovery-fill"
                    data-state={item.recovered ? "recovered" : "open"}
                    style={{ width: `${width}%` }}
                  />
                </i>
                <span className="recovery-span">{formatSpan(item.durationMs)}</span>
                <span className="recovery-state">{item.recovered ? "closed" : "open"}</span>
              </li>
            );
          })}
        </ul>
      )}
      <p className="muted small recovery-note">
        Factor = net result ÷ deepest drawdown. Time underwater is separate and does not change the factor.
        The baseline is the {summary.baselineSource === "initial" ? "initial capital" : "first loaded close"}.
        {episodes.length > shown.length ? ` The last ${shown.length} of ${episodes.length} dips are shown.` : ""}
        Paper data only. made by ezur.
      </p>
    </section>
  );
}
