import { useEffect, useState } from "react";
import { usePrevious } from "../motion";
import { api, type ExcursionSummary, type JournalEntry } from "../api";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { DispatchButton } from "../components/Controls";
import { SimplePositionChart } from "../components/SimplePositionChart";
import { SystemHealth } from "../components/SystemHealth";
import { GateCard } from "../components/GateCard";
import { milestoneLine, lastReachedMilestone } from "../paperMilestones";
import { useClock } from "../components/Sparkline";
import { plainReason, unblockHint } from "../reasons";
import { channelWatch } from "../channelWatch";
import { idleReason } from "../idle";
import { useUiMode } from "../mode";
import { useOptionalTheme } from "../theme";
import { DEFAULT_GOAL, goalProgress, goalYearsLine } from "../goal";
import {
  DEFAULT_PAPER_GOAL,
  paperGoalBreakevenLine,
  paperGoalBreakevenTone,
  paperGoalCloseExpectation,
  paperGoalCount,
  paperGoalDependenceLine,
  paperGoalDrawdownLine,
  paperGoalEdgeLine,
  paperGoalEdgeTLine,
  paperGoalEtaLine,
  paperGoalExpectancyLine,
  paperGoalHint,
  paperGoalHoldLine,
  paperGoalLine,
  paperGoalNeedLine,
  paperGoalOldClosesNote,
  paperGoalPaceExpectation,
  paperGoalPaceLine,
  paperGoalPassChanceLine,
  paperGoalPfCurve,
  paperGoalPfVsTarget,
  paperGoalPfCurveNote,
  paperGoalPfLabel,
  paperGoalProgress,
  paperGoalRHistogram,
  paperGoalRecoveryLine,
  paperGoalRule,
  paperGoalStatus,
  paperGoalStreaksLine,
  paperGoalSummaryLine,
  paperGoalSummaryText,
  paperGoalTestChanceLine,
  paperVsTest,
} from "../paperGoal";
import { paperEventLine } from "../paperLog";
import { nextCheckFrom, paperNextCheck, paperOpenPositionAge, paperOpenPositionLine } from "../paperTest";
import {
  paperReplayAutoNote,
  paperReplayChip,
  paperReplayCompare,
  paperReplayCosts,
  paperReplayEngineCheck,
  paperReplayLine,
  paperReplayWindow,
} from "../paperReplay";
import type { AgentInfo, PaperReplayInfo, ResearchInfo } from "../types";
import type { GateInfo } from "../gate";
import { researchHeadline } from "../research";
import {
  agentBlockedLine,
  agentBucketLines,
  agentClosestLine,
  agentHeadline,
  agentJournalLine,
  agentMemoryLine,
  agentProposalExpected,
  agentProposalRule,
  agentProposalTone,
  agentProposalVerdict,
  agentProposalWhy,
  agentScheduleLine,
} from "../agent";
import { drawdownRoomLine } from "../riskRoom";
import { exitQualityLine } from "../excursions";
import { normalizeTag } from "../journalTags";
import { tagPerformance, tagPerformanceLine } from "../journalStats";
import {
  homeWeekReview,
  homeWeekReviewBestLine,
  homeWeekReviewCostsLine,
  homeWeekReviewDaysLine,
  homeWeekReviewSummaryText,
  homeWeekReviewTagLine,
  mondayKey,
} from "../homeWeekReview";
import { exitWord, whatWorks } from "../whatWorks";
import { liveChecklist } from "../liveChecklist";
import {
  yearConcentration,
  yearConcentrationLine,
  yearConsistency,
  yearConsistencyLine,
  yearDays,
  yearDaysLine,
  yearDaysRideLine,
  yearMonths,
  yearMonthsLine,
} from "../yearRide";
import { yearCosts, yearCostsLine } from "../yearCosts";
import { useStore } from "../store";
import { formatDateTime, formatValue, marketFreshness, sessionWindow, sideLabel, toFinite } from "../utils";
import { downloadDailyReport, localDay, sessionDay } from "../dailyReport";
import { downloadSessionReport } from "../sessionReport";
import { dailyLossLimitOf } from "../riskGuard";
import { equityChangeText, signedValue, sparkGeometry, underwaterGeometry, underwaterLine, type ForwardEquity } from "../brain";
import { ClosureChart } from "../components/ClosureChart";
import { TradeReplayPanel } from "../components/TradeReplayPanel";
import { DailyResults } from "../components/DailyResults";
import { PairPerformance } from "../components/PairPerformance";
import { ResultTape } from "../components/ResultTape";
import { RiskBudgetCard } from "../components/RiskBudget";
import { SessionClock } from "../components/SessionClock";
import { RiskGuard } from "../components/RiskGuard";
import { AutoPresetStrip } from "../components/AutoPresetStrip";
import { AnnualBacktestCard } from "../components/AnnualBacktestCard";
import { BacktestCard } from "../components/BacktestCard";
import { BrainPanel } from "../components/BrainPanel";
import { StrategyCompareCard } from "../components/StrategyCompare";
import { SystemAlertsCard } from "../components/SystemAlerts";
import { RepoAgentRow } from "../components/RepoAgentRow";
import { PositionSizer } from "../components/PositionSizer";
import { RiskDrawdownCard } from "../components/RiskDrawdown";


type Trade = Record<string, unknown>;

interface LiveInfo {
  mode: string;
  dry_run: boolean;
  keys_present: boolean;
  kill_switch: boolean;
  live_enabled: boolean;
  limits: {
    max_order_notional_usd: number;
    max_position_notional_usd: number;
    max_daily_loss_usd: number;
    max_orders_per_day: number;
  };
}

interface YearStats {
  year: number;
  trades: number;
  pnl_net: number;
  start_equity: number;
  return_pct: number;
  wins: number;
  losses: number;
}

function yearStatsOf(stats: Record<string, unknown> | undefined): YearStats | null {
  const raw = stats?.year;
  if (!raw || typeof raw !== "object") return null;
  const row = raw as Record<string, unknown>;
  const pnl = toFinite(row.pnl_net);
  if (pnl === null) return null;
  return {
    year: Number(row.year) || new Date().getFullYear(),
    trades: Number(row.trades) || 0,
    pnl_net: pnl,
    start_equity: Number(row.start_equity) || 0,
    return_pct: Number(row.return_pct) || 0,
    wins: Number(row.wins) || 0,
    losses: Number(row.losses) || 0,
  };
}

export interface Recap {
  total: number;
  wins: number;
  losses: number;
  /** Operations without measured pnl_net: they do not add up or against. */
  unmeasured: number;
  worst: number;
  best: number;
  mainReason: string | null;
  fees: number;
  gross: number;
  /** Sum of the measured net results of the day (after fees). */
  net: number;
  /** Gross win over gross loss; null while there is no losing trade. */
  profitFactor: number | null;
  /** Longest run of consecutive losing closes in the list order. */
  worstStreak: number;
  /** Largest peak-to-trough drop of the cumulative net result, as a positive amount. */
  maxDrawdown: number;
}

/** Summary in words of what happened today. Exported to be able to test it. */
export function summarize(trades: Trade[]): Recap {
  // An absent pnl_net is not a tie: it is counted separately instead of adding 0 and
  // make the operation seem measured.
  const pnls = trades
    .map((trade) => toFinite(trade.pnl_net))
    .filter((value): value is number => value !== null);
  // A close without a reason is not a reason: counting its empty string made
  // the report say "Most common close: " with nothing after it.
  const reasons = trades
    .map((trade) => String(trade.exit_reason ?? "").trim())
    .filter((reason) => reason !== "");
  const counts = reasons.reduce<Record<string, number>>((acc, reason) => {
    acc[reason] = (acc[reason] ?? 0) + 1;
    return acc;
  }, {});
  const mainReason =
    Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
  // An absent or broken commission cannot convert the total to NaN: it is skipped.
  const fees = trades.reduce((sum, trade) => {
    const value = toFinite(trade.fees);
    return value === null ? sum : sum + Math.abs(value);
  }, 0);
  const grossWin = pnls.filter((value) => value > 0).reduce((sum, value) => sum + value, 0);
  const grossLoss = pnls.filter((value) => value < 0).reduce((sum, value) => sum - value, 0);
  let streak = 0;
  let worstStreak = 0;
  let running = 0;
  let peak = 0;
  let maxDrawdown = 0;
  for (const value of pnls) {
    streak = value < 0 ? streak + 1 : 0;
    if (streak > worstStreak) worstStreak = streak;
    running += value;
    if (running > peak) peak = running;
    const drop = peak - running;
    if (drop > maxDrawdown) maxDrawdown = drop;
  }
  return {
    total: trades.length,
    unmeasured: trades.length - pnls.length,
    wins: pnls.filter((value) => value > 0).length,
    losses: pnls.filter((value) => value < 0).length,
    worst: pnls.length ? Math.min(...pnls) : 0,
    best: pnls.length ? Math.max(...pnls) : 0,
    mainReason,
    fees,
    // What I would have given the day before commissions: separating the two numbers is
    // which allows us to see if the problem is the rule or the cost.
    gross: pnls.reduce((sum, value) => sum + value, 0) + fees,
    net: pnls.reduce((sum, value) => sum + value, 0),
    profitFactor: grossLoss > 0 ? grossWin / grossLoss : null,
    worstStreak,
    maxDrawdown,
  };
}

/**
 * Only operations closed within the current session.
 *
 * The list below asks for the last 200 operations in the entire history; yes
 * the summary were made on that list, "Today: 38 operations" would be false in
 * as many days as there were before. Without a session opening date you cannot
 * assert "today", alas it returns an empty list instead of exaggerating.
 */
export function tradesSince(trades: Trade[], sinceIso: string | null | undefined): Trade[] {
  const since = sinceIso ? Date.parse(sinceIso) : NaN;
  if (Number.isNaN(since)) return [];
  return trades.filter((trade) => {
    const ts = Date.parse(String(trade.closed_ts ?? ""));
    return Number.isFinite(ts) && ts >= since;
  });
}

function money(value: number): string {
  return value.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 });
}

/** KPI and history only count closings; the open position is separate. */
export function closedTodayLabel(count: number): string {
  return `${count} ${count === 1 ? "trade" : "trades"} closed today`;
}

/** Money left before the day's loss wall; 0 once the wall is reached. */
export function dailyRoomLeft(limit: number | null, pnl: number): number | null {
  if (limit === null || !Number.isFinite(limit) || limit <= 0) return null;
  if (!Number.isFinite(pnl)) return null;
  return Math.max(0, limit + Math.min(0, pnl));
}

/** The loss sentence, with the room left after today's result. */
export function dailyLossText(
  limit: number | null,
  softBrakeAt: number | null | undefined,
  pnl: number,
): string {
  if (limit === null || !Number.isFinite(limit)) {
    return "The server did not send the daily loss limit: without that data it cannot be said how much you can lose today.";
  }
  const amount = (value: number) =>
    value.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 });
  const brake = softBrakeAt ? `; at ${amount(softBrakeAt)} size is halved` : "";
  const room = dailyRoomLeft(limit, pnl);
  const tail =
    room === 0
      ? " The daily wall is reached."
      : room !== null
        ? ` ${amount(room)} left.`
        : "";
  return `It can lose at most ${amount(limit)} per day${brake}.${tail}`;
}

/** A small non-zero day is not zero: say it is under one percent. */
export function dailyPercentLabel(pct: number): string {
  if (!Number.isFinite(pct) || pct === 0) return "0%";
  if (Math.abs(pct) < 0.5) return pct > 0 ? "under 1% up" : "under 1% down";
  return `${pct > 0 ? "+" : ""}${Math.round(pct)}%`;
}

/** The quote's day change, short enough for the hero hint. */
export function dayChangeLabel(pct: number | null | undefined): string | null {
  if (pct === null || pct === undefined || !Number.isFinite(pct)) return null;
  if (Math.abs(pct) < 0.005) return "flat today";
  return `${pct > 0 ? "+" : ""}${pct.toFixed(2)}% today`;
}

/** How far the session has moved, and how long is left until it closes. */
export function sessionProgress(
  openTs: string | null | undefined,
  closeTs: string | null | undefined,
  nowMs: number,
): { fraction: number; leftMs: number } | null {
  const open = openTs ? Date.parse(openTs) : NaN;
  const close = closeTs ? Date.parse(closeTs) : NaN;
  if (!Number.isFinite(open) || !Number.isFinite(close) || close <= open) return null;
  const fraction = Math.min(1, Math.max(0, (nowMs - open) / (close - open)));
  return { fraction, leftMs: Math.max(0, close - nowMs) };
}

/** "14h 53m" or "45m": short enough for the ring center. */
export function timeLeftLabel(ms: number): string {
  const minutes = Math.max(0, Math.ceil(ms / 60_000));
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest ? `${hours}h ${rest}m` : `${hours}h`;
}

/** Minutes in a strategy timeframe such as "4h", "15m" or "1d". */
export function timeframeMinutes(timeframe: string | null | undefined): number | null {
  if (!timeframe) return null;
  const match = /^(\d+)([mhd])$/.exec(timeframe.trim());
  if (!match) return null;
  const value = Number(match[1]);
  const unit = match[2];
  const minutes = unit === "m" ? value : unit === "h" ? value * 60 : value * 1440;
  return minutes > 0 ? minutes : null;
}

/** "4 hours", "1 hour", "15 minutes" or "1 day". */
export function timeframeWord(timeframe: string | null | undefined): string {
  const minutes = timeframeMinutes(timeframe);
  if (!minutes) return "candle";
  if (minutes % 1440 === 0) return minutes === 1440 ? "day" : `${minutes / 1440} days`;
  if (minutes % 60 === 0) return minutes === 60 ? "hour" : `${minutes / 60} hours`;
  return `${minutes} minutes`;
}

/** How far the current candle has moved, and how long until the next look. */
export function nextLookProgress(
  timeframe: string | null | undefined,
  nowMs: number,
): { fraction: number; leftMs: number } | null {
  const minutes = timeframeMinutes(timeframe);
  if (!minutes) return null;
  const step = minutes * 60_000;
  const leftMs = step - (((nowMs % step) + step) % step);
  const fraction = Math.min(1, Math.max(0, 1 - leftMs / step));
  return { fraction, leftMs };
}

export interface WeekSquare {
  key: string;
  label: string;
  pnl: number | null;
  state: "good" | "bad" | "flat";
  trades: number;
  wins: number;
  losses: number;
}

/** One square per week of the year up to now: green made money, red lost it. */
export function weekSquares(trades: Trade[], nowMs: number): WeekSquare[] {
  const now = new Date(nowMs);
  const year = now.getUTCFullYear();
  const firstMonday = Date.parse(`${mondayKey(new Date(Date.UTC(year, 0, 1)))}T00:00:00Z`);
  const lastMonday = Date.parse(`${mondayKey(now)}T00:00:00Z`);
  const totals = new Map<string, { pnl: number; trades: number; wins: number; losses: number }>();
  for (const trade of trades) {
    const raw = trade.closed_ts;
    if (raw === null || raw === undefined) continue;
    const when = new Date(String(raw));
    if (Number.isNaN(when.getTime())) continue;
    const key = mondayKey(when);
    // The first week of January can start in December: count it by its Monday,
    // not by the calendar year of the close.
    const mondayMs = Date.parse(`${key}T00:00:00Z`);
    if (mondayMs < firstMonday || mondayMs > lastMonday) continue;
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) continue;
    const row = totals.get(key) ?? { pnl: 0, trades: 0, wins: 0, losses: 0 };
    row.pnl += pnl;
    row.trades += 1;
    if (pnl > 0) row.wins += 1;
    if (pnl < 0) row.losses += 1;
    totals.set(key, row);
  }
  const weeks: WeekSquare[] = [];
  for (let cursor = firstMonday; cursor <= lastMonday; cursor += 7 * 86_400_000) {
    const monday = new Date(cursor);
    const key = monday.toISOString().slice(0, 10);
    const row = totals.get(key);
    const pnl = row ? row.pnl : null;
    weeks.push({
      key,
      label: monday.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" }),
      pnl,
      state: pnl === null || pnl === 0 ? "flat" : pnl > 0 ? "good" : "bad",
      trades: row?.trades ?? 0,
      wins: row?.wins ?? 0,
      losses: row?.losses ?? 0,
    });
  }
  return weeks;
}

const RING_RADIUS = 62;
const RING_LENGTH = 2 * Math.PI * RING_RADIUS;

/** A single sentence, without indicator names: what is missing to operate again. */
export function nextOperationLabel({
  hasPosition,
  hasPending,
}: {
  hasPosition: boolean;
  hasPending: boolean;
}): string {
  if (hasPosition) return "You need to close the open position.";
  if (hasPending) return "The next candle is missing to execute the entry.";
  return "There is a crossing left for the next entry.";
}

/**
 * What happens if the trade hits the stop or the target.
 *
 * `open_risk` exits the distance input→stop by the tick value: is
 * gross money. Saying "lose 61.04" without further ado is read as net, alas, the
 * closes sentence by clarifying that the two figures come before commissions.
 */
/** Distance to the target divided by the distance to the stop, in R. */
export function positionRewardRatio(position: {
  entry_price: number;
  stop_price: number;
  target_price: number | null;
}): number | null {
  const risk = Math.abs(position.entry_price - position.stop_price);
  if (!Number.isFinite(risk) || risk <= 0 || position.target_price === null) return null;
  const reward = Math.abs(position.target_price - position.entry_price);
  // A target at the entry is not a reward: it would print a 0 R target.
  if (!Number.isFinite(reward) || reward <= 0) return null;
  return reward / risk;
}

export function positionOutlook(openRisk: number, rewardRatio: number | null): string {
  const stop = `If it hits the stop it loses ${money(openRisk)}.`;
  if (rewardRatio === null) {
    // With no target there is one figure, not two; "both figures" was false.
    return `${stop} The figure is before fees.`;
  }
  return `${stop} If it hits the target, it gains ${money(
    openRisk * rewardRatio,
  )} (the target is at ${Math.round(rewardRatio)} R). Both figures are before fees.`;
}

/** The price, breathing: it flashes green or red on every change. */
function LivePrice({ price }: { price: number }) {
  const previous = usePrevious(price);
  const direction = previous === undefined || previous === price ? "" : price > previous ? "up" : "down";
  return (
    <span key={price} className={`live-price ${direction ? `flash-${direction}` : ""}`.trim()}>
      {direction ? (direction === "up" ? "▲" : "▼") : ""}
      {formatValue(price, "price")}
    </span>
  );
}

/**
 * The beginner view.
 *
 * One sentence that says what the bot is doing, three numbers that matter and
 * the last few results. Everything else (phases, ATR, gates, funnel) lives one
 * click away in Pro; here it would only be noise.
 */
export function SimpleDashboard({
  onOpenPaperTest,
  onOpenChart,
}: { onOpenPaperTest?: () => void; onOpenChart?: (symbol: string) => void } = {}) {
  const { snapshot, error, connection, lastUpdate, refresh } = useStore();
  const { setMode } = useUiMode();
  const themeCtx = useOptionalTheme();
  const [trades, setTrades] = useState<Trade[]>([]);
  const [tradesLoaded, setTradesLoaded] = useState(false);
  const [tradesError, setTradesError] = useState(false);
  const [tradesReload, setTradesReload] = useState(0);
  const [journal, setJournal] = useState<Record<string, JournalEntry>>({});
  const [journalEditId, setJournalEditId] = useState<string | null>(null);
  const [journalNote, setJournalNote] = useState("");
  const [journalTagsText, setJournalTagsText] = useState("");
  const [journalSaving, setJournalSaving] = useState(false);
  const [journalError, setJournalError] = useState<string | null>(null);
  const [replayId, setReplayId] = useState<number | null>(null);
  const [excursions, setExcursions] = useState<ExcursionSummary | null>(null);
  const [autoMode, setAutoMode] = useState<"auto" | "manual" | null>(null);
  const [autoBusy, setAutoBusy] = useState(false);
  const [autoError, setAutoError] = useState<string | null>(null);
  const [rebuildBusy, setRebuildBusy] = useState(false);
  const [rebuildError, setRebuildError] = useState<string | null>(null);
  const [equity, setEquity] = useState<ForwardEquity | null>(null);
  const [paperReplay, setPaperReplay] = useState<PaperReplayInfo | null>(null);
  const [gate, setGate] = useState<GateInfo | null>(null);
  const [research, setResearch] = useState<ResearchInfo | null>(null);
  const [agent, setAgent] = useState<AgentInfo | null>(null);
  // The folded cards request their own data, so they mount only when opened.
  const [moreOpen, setMoreOpen] = useState(false);
  const [paperCopyNote, setPaperCopyNote] = useState("");
  const [weekCopyNote, setWeekCopyNote] = useState("");
  const [liveInfo, setLiveInfo] = useState<LiveInfo | null>(null);
  const [liveBusy, setLiveBusy] = useState(false);
  const [liveError, setLiveError] = useState<string | null>(null);
  const [liveConfirm, setLiveConfirm] = useState(false);
  const [closeConfirm, setCloseConfirm] = useState(false);
  const [closeBusy, setCloseBusy] = useState(false);
  const [closeError, setCloseError] = useState<string | null>(null);
  const now = useClock(15_000);

  useEffect(() => {
    let alive = true;
    if (typeof api.journal !== "function") return;
    api
      .journal()
      .then((data) => {
        if (alive) setJournal(data?.entries ?? {});
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [snapshot?.risk.daily_trades, tradesReload]);

  useEffect(() => {
    let alive = true;
    api
      .trades({ limit: 1000 })
      .then((rows) => {
        if (!alive) return;
        setTrades(rows as Trade[]);
        setTradesLoaded(true);
        setTradesError(false);
      })
      .catch(() => {
        if (alive) setTradesError(true);
      });
    return () => {
      alive = false;
    };
  }, [snapshot?.risk.daily_trades, tradesReload]);

  useEffect(() => {
    let alive = true;
    if (typeof api.excursions !== "function") return;
    Promise.resolve(api.excursions())
      .then((res) => {
        if (alive && res) setExcursions(res);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [snapshot?.risk.daily_trades, snapshot?.status, tradesReload]);

  const openJournalEditor = (tradeKey: string, entry: JournalEntry | undefined) => {
    setJournalEditId(tradeKey);
    setJournalNote(entry?.note ?? "");
    setJournalTagsText((entry?.tags ?? []).join(", "));
    setJournalError(null);
  };

  const saveJournalEntry = async (tradeKey: string) => {
    const id = Number(tradeKey);
    if (!Number.isFinite(id)) return;
    if (typeof api.saveJournal !== "function") {
      setJournalError("this server cannot save notes");
      return;
    }
    setJournalSaving(true);
    setJournalError(null);
    const tags = journalTagsText
      .split(",")
      .map((tag) => normalizeTag(tag))
      .filter(Boolean);
    try {
      const saved = await api.saveJournal(id, { note: journalNote, tags });
      setJournal((current) => {
        const next = { ...current };
        if (saved && !saved.cleared) next[tradeKey] = saved;
        else delete next[tradeKey];
        return next;
      });
      setJournalEditId(null);
    } catch (cause) {
      setJournalError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setJournalSaving(false);
    }
  };

  const clearJournalEntry = async (tradeKey: string) => {
    const id = Number(tradeKey);
    if (!Number.isFinite(id)) return;
    if (typeof api.clearJournal !== "function") {
      setJournalError("this server cannot clear notes");
      return;
    }
    setJournalSaving(true);
    setJournalError(null);
    try {
      await api.clearJournal(id);
      setJournal((current) => {
        const next = { ...current };
        delete next[tradeKey];
        return next;
      });
      setJournalEditId(null);
    } catch (cause) {
      setJournalError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setJournalSaving(false);
    }
  };

  // Full auto state and the paper account curve: both are optional reads, a
  // server without them keeps the page working without invented figures.
  useEffect(() => {
    let alive = true;
    const load = () => {
      if (typeof api.autoMode === "function") {
        Promise.resolve(api.autoMode())
          .then((res) => {
            if (alive && res && (res.mode === "auto" || res.mode === "manual")) setAutoMode(res.mode);
          })
          .catch(() => undefined);
      }
      if (typeof api.brain === "function") {
        Promise.resolve(api.brain())
          .then((res) => {
            if (!alive || !res) return;
            if (res.forward_equity) setEquity(res.forward_equity);
            if (res.auto_mode === "auto" || res.auto_mode === "manual") {
              setAutoMode((previous) => previous ?? (res.auto_mode as "auto" | "manual"));
            }
          })
          .catch(() => undefined);
      }
    };
    load();
    const timer = window.setInterval(load, 30_000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [snapshot?.risk.daily_trades]);

  // The latest research round: what was tested and what stayed.
  useEffect(() => {
    let alive = true;
    if (typeof api.research !== "function") return;
    Promise.resolve(api.research())
      .then((res) => {
        if (!alive || !res || typeof res !== "object") return;
        setResearch(res);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  // The AI research card: what the agent learned, proposed and promoted.
  useEffect(() => {
    let alive = true;
    if (typeof api.agent !== "function") return;
    Promise.resolve(api.agent())
      .then((res) => {
        if (!alive || !res || typeof res !== "object") return;
        setAgent(res);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [snapshot?.risk.daily_trades]);

  useEffect(() => {
    if (!agent?.running) return;
    let alive = true;
    const timer = window.setInterval(() => {
      if (typeof api.agent !== "function") return;
      Promise.resolve(api.agent())
        .then((res) => {
          if (alive && res && typeof res === "object") setAgent(res);
        })
        .catch(() => undefined);
    }, 5000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [agent?.running]);

  // The paper replay: the same rules and costs on 2026 candles. The engine
  // runs it once in the background and caches it; the card asks on load.
  useEffect(() => {
    let alive = true;
    let timer: number | null = null;
    let asked = false;
    const read = () => {
      if (typeof api.paperReplay !== "function") return;
      Promise.resolve(api.paperReplay())
        .then((res) => {
          if (!alive || !res || typeof res !== "object") return;
          setPaperReplay(res);
          if (res.available) return;
          if (res.computing) {
            timer = window.setTimeout(read, 4000);
            return;
          }
          if (!asked && typeof api.runPaperReplay === "function") {
            asked = true;
            Promise.resolve(api.runPaperReplay())
              .then((next) => {
                if (!alive || !next || typeof next !== "object") return;
                setPaperReplay(next);
                if (!next.available) timer = window.setTimeout(read, 4000);
              })
              .catch(() => undefined);
          }
        })
        .catch(() => undefined);
    };
    read();
    return () => {
      alive = false;
      if (timer !== null) window.clearTimeout(timer);
    };
  }, []);

  // The real-money gate and the unseen-coin holdout: read once on load.
  useEffect(() => {
    let alive = true;
    if (typeof api.gate !== "function") return;
    Promise.resolve(api.gate())
      .then((res) => {
        if (alive && res && typeof res === "object") setGate(res as GateInfo);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  const toggleAuto = async () => {
    if (autoBusy || autoMode === null || typeof api.setAutoMode !== "function") return;
    const next = autoMode === "auto" ? "manual" : "auto";
    setAutoBusy(true);
    setAutoError(null);
    try {
      const res = await api.setAutoMode(next);
      setAutoMode(res && (res.mode === "auto" || res.mode === "manual") ? res.mode : next);
    } catch (cause) {
      setAutoError((cause as Error).message || "could not save the mode");
    } finally {
      setAutoBusy(false);
    }
  };

  const rebuildAccount = async () => {
    if (rebuildBusy || typeof api.rebuildEquity !== "function") return;
    setRebuildBusy(true);
    setRebuildError(null);
    try {
      const res = await api.rebuildEquity();
      if (!res?.ok) {
        setRebuildError(res?.error || "could not rebuild the account");
      }
      refresh();
    } catch (cause) {
      setRebuildError((cause as Error).message || "could not rebuild the account");
    } finally {
      setRebuildBusy(false);
    }
  };

  const closeNow = async () => {
    if (closeBusy || typeof api.closePosition !== "function") return;
    setCloseBusy(true);
    setCloseError(null);
    try {
      const res = await api.closePosition();
      if (!res?.closed) setCloseError("Nothing was open to close.");
      setCloseConfirm(false);
      refresh();
    } catch (cause) {
      setCloseError((cause as Error).message || "could not close the trade");
    } finally {
      setCloseBusy(false);
    }
  };

  useEffect(() => {
    let alive = true;
    const load = () => {
      if (typeof api.liveStatus !== "function") return;
      Promise.resolve(api.liveStatus())
        .then((res) => {
          if (alive && res) setLiveInfo(res as unknown as LiveInfo);
        })
        .catch(() => undefined);
    };
    load();
    const timer = window.setInterval(load, 30_000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [snapshot?.mode]);

  const toggleRealMoney = async () => {
    if (liveBusy) return;
    const isLive = snapshot?.mode === "live";
    if (!isLive && !liveConfirm) {
      setLiveConfirm(true);
      setLiveError(null);
      return;
    }
    setLiveBusy(true);
    setLiveError(null);
    try {
      if (isLive) {
        if (typeof api.liveDisarm === "function") await api.liveDisarm();
      } else if (typeof api.liveArm === "function") {
        const res = await api.liveArm(true);
        if (!res?.armed) {
          const missing = res?.missing ?? [];
          setLiveError(
            missing.includes("keys")
              ? "Add your OKX keys first (OKX_API_KEY, OKX_SECRET_KEY, OKX_PASSPHRASE)."
              : missing.includes("kill_switch")
                ? "The kill switch is on. Turn it off in Advanced first."
                : "Real money was not turned on.",
          );
        }
      }
    } catch (cause) {
      setLiveError((cause as Error).message || "could not change the real money switch");
    } finally {
      setLiveBusy(false);
      setLiveConfirm(false);
    }
  };

  if (!snapshot) {
    // A broken link used to show the skeleton forever. Say what failed, give
    // the reader one action, and keep the promise clear: no order is placed.
    if (error || connection === "closed") {
      return (
        <div className="page simple home-v2">
          <section className="card simple-start-error" role="alert" data-start-error>
            <h2>The dashboard cannot reach the local server.</h2>
            <p>Start ezur.exe and wait for the paper engine. Then press Retry.</p>
            {error ? (
              <p className="simple-hint" data-start-error-detail>
                {error}
              </p>
            ) : null}
            <div className="simple-start-error-actions">
              <button type="button" className="btn btn-ghost" onClick={refresh}>
                Retry
              </button>
            </div>
            <p className="simple-hint">This page has not placed an order.</p>
          </section>
        </div>
      );
    }
    return (
      <div className="page" aria-busy="true" aria-label="Loading engine status">
        <div className="simple-hero skeleton-block" />
        <div className="simple-cards">
          {[0, 1, 2].map((index) => (
            <div key={index} className="simple-card skeleton-card">
              <span className="skeleton skeleton-line short" />
              <span className="skeleton skeleton-line tall" />
              <span className="skeleton skeleton-line" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  const { risk, position, quotes, session, status } = snapshot;
  const pending = snapshot.orders.some((order) => order.status === "pending");
  const nextStep = nextOperationLabel({ hasPosition: Boolean(position), hasPending: pending });
  const dayTrades = tradesSince(trades, session.open_ts);
  const capital = risk.equity - risk.daily_pnl || risk.equity;
  const dailyPct = capital ? (risk.daily_pnl / capital) * 100 : 0;
  const primarySymbol = snapshot.instruments.find((item) => item.role === "primary")?.symbol;
  const primaryQuote = primarySymbol ? quotes[primarySymbol] : null;
  const price = primaryQuote?.last ?? null;
  const dayChange = dayChangeLabel(primaryQuote?.change_pct);
  const hours = sessionWindow(session.open_ts, session.close_ts);
  const reportDay = sessionDay(session.open_ts) ?? localDay();
  const reportSession = hours ? { label: session.label, ...hours } : null;

  const fresh = marketFreshness(snapshot.data.last_bar_ts, now.getTime(), snapshot.strategy?.timeframe);
  const offline = connection !== "open";
  const live = status === "running" && fresh.tone === "live" && !offline;
  const lastBarLabel = snapshot.data.last_bar_ts
    ? new Date(snapshot.data.last_bar_ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : null;
  const blocked = Boolean(risk.blocked || risk.block_reason);
  const managing = status === "running" && Boolean(position) && risk.block_reason === "position_open";
  const state = status === "running" ? (blocked && !managing ? "waiting" : "working") : status;
  const blind = status === "running" && (fresh.tone === "stale" || fresh.tone === "none");

  // One word the operator can read from across the room: operating or waiting.
  const statusKey = offline
    ? "offline"
    : status === "running"
      ? blind || state === "waiting"
        ? "waiting"
        : "operating"
      : status === "paused"
        ? "paused"
        : status === "error"
          ? "error"
          : "stopped";
  const statusWord =
    statusKey === "operating"
      ? "Operating"
      : statusKey === "waiting"
        ? "Waiting"
        : statusKey === "offline"
          ? "Offline"
          : statusKey === "paused"
            ? "Paused"
            : statusKey === "error"
              ? "Error"
              : "Stopped";

  const headline = offline
    ? "ezur is offline"
    : blind
      ? "ezur is waiting for the market"
      : state === "working"
        ? "ezur is operating"
        : state === "waiting"
          ? "ezur is waiting"
          : state === "paused"
            ? "ezur is on pause"
            : state === "error"
              ? "ezur has stopped due to an error"
              : "ezur is stopped";

  const explanation = offline
    ? "The engine is not answering. The figures on this screen are the last ones received and are not being updated."
    : blind
      ? `No new market candles are arriving (${fresh.label}). Without fresh data it cannot decide. It resumes when the feed returns.`
      : state === "working"
        ? position
          ? `It has an open ${sideLabel(position.side)} on ${position.symbol}. You do not need to do anything.`
          : "It watches the market for an entry and enters on its own when the rule fires."
        : state === "waiting"
          ? "New trades are blocked right now. The reason is below, in plain words."
          : state === "paused"
            ? "The bot is paused. It does not read the market. Press Start to continue."
            : "The bot is stopped. Press Start to let it trade again.";

  const reasonContext = { lossStreakCooldownMin: risk.limits.loss_streak_cooldown_min ?? 0 };
  const reason = risk.block_reason && !managing ? plainReason(risk.block_reason, reasonContext) : null;
  const idle = idleReason(snapshot, now.getTime());
  const unlock = risk.block_reason && !managing ? unblockHint(risk.block_reason, reasonContext) : null;
  const initialCapital = risk.limits.initial_capital ?? null;
  const dailyLossLimit = dailyLossLimitOf(risk.limits, risk.equity, risk.daily_pnl, initialCapital);
  const lossText = dailyLossText(dailyLossLimit, risk.limits.soft_brake_at, risk.daily_pnl);
  const sinceStart = initialCapital && initialCapital > 0 ? risk.equity - initialCapital : null;
  const sinceStartPct = sinceStart !== null && initialCapital ? (sinceStart / initialCapital) * 100 : null;
  const spark = equity ? sparkGeometry(equity.points, 640, 132, 12) : null;
  const equityTone = equity && equity.change > 0 ? "tone-good" : equity && equity.change < 0 ? "tone-bad" : "";
  const look = nextLookProgress(snapshot.strategy?.timeframe, now.getTime());
  const channel = channelWatch(
    snapshot.strategy?.phases,
    price,
    snapshot.strategy?.timeframe,
    snapshot.data.last_bar_ts,
    snapshot.strategy?.excluded_entry_weekdays,
    snapshot.strategy?.excluded_entry_hours,
  );
  const ring = look ?? sessionProgress(session.open_ts, session.close_ts, now.getTime());
  const yearStats = yearStatsOf(snapshot.stats);
  const positions = snapshot.positions ?? (position ? [position] : []);
  const portfolio = snapshot.portfolio ?? null;
  const riskPerTrade = risk.limits.risk_per_trade_pct ?? null;
  const maxOpen = portfolio?.max_concurrent ?? risk.limits.max_concurrent_positions ?? null;
  const maxDrawdownPct = risk.limits.max_drawdown_pct ?? null;
  const riskMoney = riskPerTrade !== null ? (risk.equity * riskPerTrade) / 100 : null;
  const dayStopMoney = dailyLossLimit;
  const drawdownLine = drawdownRoomLine(risk.equity, risk.peak_equity, maxDrawdownPct);
  const isLive = snapshot.mode === "live";
  const realMoneyOn = isLive && !(liveInfo?.dry_run ?? false);
  const keysReady = liveInfo?.keys_present ?? false;
  const safeTone = risk.blocked && risk.block_reason !== "position_open" ? "care" : "safe";
  const weeks = weekSquares(trades, now.getTime());
  const thisWeekKey = mondayKey(now);
  const thisWeekSquare = weeks.find((week) => week.key === thisWeekKey);
  const thisWeek = thisWeekSquare?.pnl ?? 0;
  const thisWeekTrades = thisWeekSquare?.trades ?? 0;
  const thisWeekWins = thisWeekSquare?.wins ?? 0;
  const thisWeekLosses = thisWeekSquare?.losses ?? 0;
  const greenWeeks = weeks.filter((week) => week.state === "good").length;
  const redWeeks = weeks.filter((week) => week.state === "bad").length;
  const day = themeCtx?.theme === "daylight";
  const goal = snapshot.goal ?? DEFAULT_GOAL;
  const goalPnl = yearStats?.pnl_net ?? 0;
  const goalBar = goalProgress(goalPnl, goal.target_per_year);
  const goalPct = Math.round(goalBar.rawPct);
  const paperGoal = snapshot.paper_goal ?? DEFAULT_PAPER_GOAL;
  const paperBar = paperGoalProgress(paperGoal);
  const paperStatus = paperGoalStatus(paperGoal);
  const paperPf = paperGoalPfLabel(paperGoal);
  const paperTrades = Math.max(0, paperGoal.trades);
  const oldClosesNote = paperGoalOldClosesNote(trades, paperGoal);
  const paperWinRate = paperTrades > 0 ? `${Math.round(paperGoal.win_rate * 100)}%` : "—";
  const paperAvgR =
    paperTrades > 0
      ? `${paperGoal.avg_r > 0 ? "+" : ""}${paperGoal.avg_r.toFixed(2)} R`
      : "—";
  const paperNet =
    paperTrades > 0 ? `${paperGoal.net > 0 ? "+" : ""}${money(paperGoal.net)}` : "—";
  const paperPaceMonths =
    goal.trades > 0 && paperGoal.target_trades > 0
      ? Math.max(1, Math.round((paperGoal.target_trades / (goal.trades / 7)) * 12))
      : null;
  const paperEdge = paperGoalEdgeLine(paperGoal);
  const paperBreakeven = paperGoalBreakevenLine(paperGoal);
  const paperBreakevenTone = paperGoalBreakevenTone(paperGoal);
  const paperExpectancy = paperGoalExpectancyLine(paperGoal);
  const paperHold = paperGoalHoldLine(paperGoal);
  const paperDrawdown = paperGoalDrawdownLine(paperGoal);
  const paperStreaks = paperGoalStreaksLine(paperGoal);
  const paperRecovery = paperGoalRecoveryLine(paperGoal);
  const paperPace = paperGoalPaceLine(paperGoal, now.getTime());
  const paperPaceExpectation = paperGoalPaceExpectation(paperGoal);
  const paperSummary = paperGoalSummaryLine(paperGoal, now.getTime());
  const paperPfVs = paperGoalPfVsTarget(paperGoal);
  const paperEta = paperGoalEtaLine(paperGoal, now.getTime());
  const paperClose = paperGoalCloseExpectation(paperGoal, now.getTime());
  const paperEvents = Array.isArray(snapshot.paper_events) ? snapshot.paper_events.slice(0, 5) : [];
  const paperNextCheckLine = paperNextCheck(
    nextCheckFrom(snapshot.data?.last_bar_ts ?? null, snapshot.strategy?.timeframe ?? null),
    now.getTime(),
  );
  const openPositions =
    Array.isArray(snapshot.positions) && snapshot.positions.length
      ? snapshot.positions
      : snapshot.position
        ? [snapshot.position]
        : [];
  const paperOpenLine = openPositions.length
    ? `Open now: ${paperOpenPositionLine(openPositions[0])}`
    : null;
  const paperOpenAgeLine = openPositions.length
    ? paperOpenPositionAge(openPositions[0], now.getTime())
    : null;
  const paperDependence = paperGoalDependenceLine(paperGoal);
  const paperEdgeT = paperGoalEdgeTLine(paperGoal);
  const paperNeed = paperGoalNeedLine(paperGoal);
  const paperChance = paperGoalPassChanceLine(paperGoal);
  const paperTestChance = paperGoalTestChanceLine(paperGoal, goal);
  const copyPaperGoal = async () => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(paperGoalSummaryText(paperGoal, goal));
        setPaperCopyNote("summary copied");
      } else {
        setPaperCopyNote("clipboard not available");
      }
    } catch {
      setPaperCopyNote("could not copy");
    }
  };
  const rHist = paperGoalRHistogram(paperGoal);
  const rHistMax = Math.max(1, ...rHist.map((bucket) => bucket.count));
  const pfCurve = paperGoalPfCurve(paperGoal);
  const pfCurveNote = paperGoalPfCurveNote(paperGoal);
  const paperVs = paperVsTest(goal, paperGoal);
  const replayAutoNote = paperReplayAutoNote(autoMode);
  const replayChip = paperReplay?.available ? paperReplayChip(paperReplay) : null;
  const replayCompare = paperReplay?.available ? paperReplayCompare(paperReplay, paperGoal) : "";
  const replayCosts = paperReplay?.available ? paperReplayCosts(paperReplay) : "";
  const engineCheck = paperReplayEngineCheck(snapshot, now.getTime());
  const ready = liveChecklist({
    goal,
    paper: paperGoal,
    limits: liveInfo?.limits ?? null,
    killSwitch: Boolean(liveInfo?.kill_switch),
    online: !offline,
    fresh: fresh.tone === "live",
  });
  const costsLine = yearCostsLine(yearCosts(trades, now.getTime()));
  const rideConcentration = yearConcentrationLine(yearConcentration(trades, now.getTime()));
  const rideMonths = yearMonthsLine(yearMonths(trades, now.getTime()));
  const rideDayData = yearDays(trades, now.getTime());
  const rideDays = yearDaysLine(rideDayData);
  const rideDayRide = yearDaysRideLine(rideDayData);
  const rideConsistency = yearConsistencyLine(yearConsistency(trades, now.getTime()));
  const underwater = equity ? underwaterGeometry(equity.points, 640, 56, 6) : null;
  const underwaterText = underwaterLine(underwater);
  const worked = whatWorks(trades, now.getTime());
  const tagPerf = tagPerformance(trades, journal, now.getTime());
  const tagLine = tagPerformanceLine(tagPerf);
  const exitQualityText = exitQualityLine(excursions);
  const week = homeWeekReview(trades, journal, now.getTime());
  const weekBest = homeWeekReviewBestLine(week);
  const weekTags = homeWeekReviewTagLine(week);
  const weekDays = homeWeekReviewDaysLine(week);
  const weekCosts = homeWeekReviewCostsLine(week);
  const copyWeekReview = async () => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(homeWeekReviewSummaryText(week));
        setWeekCopyNote("summary copied");
      } else {
        setWeekCopyNote("clipboard not available");
      }
    } catch {
      setWeekCopyNote("could not copy");
    }
  };

  return (
    <div className="page simple home-v2" data-simple-home>
      <section
        className={`simple-hero state-${offline ? "stopped" : blind ? "waiting" : state}`}
        data-simple-hero
        data-live={live ? "true" : "false"}
      >
        <span className="simple-led" aria-hidden="true" />
        <div className="hero-copy">
          <div className="home-meta">
            <span
              className="stamp-badge hero-stamp"
              data-paper-stamp
              title="Paper money only: no real order is placed"
            >
              Paper money only
            </span>
            <span
              className={`fresh-chip fresh-${fresh.tone}`}
              title="Age of the last candle received from the market"
              data-freshness={fresh.tone}
            >
              {fresh.label}
            </span>
            <span className={`home-state home-state-${statusKey}`} data-engine-state={statusKey}>
              <i aria-hidden="true" />
              {statusWord}
            </span>
            {themeCtx ? (
              <div
                className="home-daynight"
                role="group"
                aria-label="Day or night look"
                data-daynight={day ? "day" : "night"}
              >
                <button
                  type="button"
                  className={`home-daynight-btn ${day ? "is-on" : ""}`}
                  data-daynight-day
                  aria-pressed={day}
                  onClick={() => themeCtx.setTheme("daylight")}
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <circle cx="12" cy="12" r="4.2" />
                    <path d="M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5.3 5.3l1.7 1.7M17 17l1.7 1.7M18.7 5.3L17 7M7 17l-1.7 1.7" />
                  </svg>
                  Day
                </button>
                <button
                  type="button"
                  className={`home-daynight-btn ${day ? "" : "is-on"}`}
                  data-daynight-night
                  aria-pressed={!day}
                  onClick={() => themeCtx.setTheme("wraith")}
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
                  </svg>
                  Night
                </button>
              </div>
            ) : null}
          </div>
          <h2 data-headline>{headline}</h2>
          <p data-why>{explanation}</p>
          {reason ? (
            <p className="simple-reason" data-why>
              {reason}
            </p>
          ) : null}
          {unlock ? <p className="simple-unlock">{unlock}</p> : null}
          <div className="simple-hint home-price" data-hero-hint>
            {primarySymbol ?? "—"} {price !== null ? <LivePrice price={price} /> : "no price yet"}
            {dayChange ? (
              <>
                {", "}
                <span
                  className={`day-change ${primaryQuote && primaryQuote.change_pct && primaryQuote.change_pct > 0 ? "tone-good" : primaryQuote && primaryQuote.change_pct && primaryQuote.change_pct < 0 ? "tone-bad" : "muted"}`}
                  data-day-change
                >
                  {dayChange}
                </span>
              </>
            ) : null}{" "}
            {lastBarLabel ? <>, last candle {lastBarLabel}</> : <>, no candle yet</>}
          </div>
          {state === "working" && !blind ? (
            <p className="simple-hint" data-next-step>
              <b>Next operation:</b> {nextStep}
            </p>
          ) : null}
          {channel && !position && !blind && (state === "working" || state === "waiting") ? (
            <p className="simple-hint" data-channel-watch>
              {channel.line}
            </p>
          ) : null}
          {(state === "working" || state === "waiting") && !blind && idle ? (
            <p className="simple-hint" data-idle-reason={idle.code}>
              <b>Why:</b> {idle.text}
            </p>
          ) : null}
          <div className="simple-hero-actions home-actions">
            {risk.block_reason === "equity_mismatch" ? (
              <button
                type="button"
                className="btn btn-start"
                data-rebuild-account
                disabled={rebuildBusy}
                onClick={() => void rebuildAccount()}
              >
                {rebuildBusy ? "Rebuilding…" : "Rebuild account"}
              </button>
            ) : null}
            {status === "running" ? null : <DispatchButton action="start" label="Start" />}
            {status === "running" ? <DispatchButton action="stop" label="Stop" /> : null}
          </div>
          {rebuildError ? (
            <p className="tone-bad small" data-rebuild-error>
              {rebuildError}
            </p>
          ) : null}
        </div>
        {ring ? (
          <div
            className="home-ring"
            data-session-ring
            data-progress={ring.fraction.toFixed(3)}
            role="img"
            aria-label={
              look
                ? `Next look in ${timeLeftLabel(ring.leftMs)}`
                : `${session.label} session: ${timeLeftLabel(ring.leftMs)} left`
            }
          >
            <svg viewBox="0 0 150 150" aria-hidden="true">
              <circle className="home-ring-track" cx="75" cy="75" r={RING_RADIUS} />
              <circle
                className="home-ring-arc"
                cx="75"
                cy="75"
                r={RING_RADIUS}
                strokeDasharray={RING_LENGTH}
                strokeDashoffset={RING_LENGTH * (1 - ring.fraction)}
              />
            </svg>
            <span className="home-ring-copy">
              <strong>{timeLeftLabel(ring.leftMs)}</strong>
              <small>{look ? "next look" : "left in session"}</small>
            </span>
          </div>
        ) : (
          <div className="home-ring home-ring-idle" aria-hidden="true">
            <svg viewBox="0 0 150 150">
              <circle className="home-ring-track" cx="75" cy="75" r={RING_RADIUS} />
            </svg>
            <span className="home-ring-copy">
              <strong>—</strong>
              <small>no session</small>
            </span>
          </div>
        )}
      </section>

      <nav className="simple-jump" aria-label="Jump to a section" data-simple-jump>
        {(
          [
            ["simple-chart", "Chart"],
            ["simple-goal", "Goal"],
            ["simple-paper", "Paper test"],
            ["simple-money", "Money"],
            ["simple-week", "Week"],
            ["simple-works", "What works"],
            ["simple-research", "Research"],
            ["simple-history", "History"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className="simple-jump-link"
            data-simple-jump-link={id}
            onClick={() =>
              document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" })
            }
          >
            {label}
          </button>
        ))}
      </nav>

      <SimplePositionChart
        position={openPositions[0] ?? null}
        primary={snapshot.chart?.primary ?? "BTC"}
        now={now.getTime()}
        onOpenChart={onOpenChart}
      />

      <section
        className="card home-goal"
        id="simple-goal"
        data-goal-card
        data-goal-reached={goalBar.reached ? "true" : "false"}
      >
        <header className="home-goal-head">
          <div className="home-goal-copy">
            <span className="simple-label">Your goal</span>
            <h3 data-goal-title>{money(goal.target_per_year)} a year</h3>
          </div>
          <div className="home-goal-now">
            <strong
              className={goalPnl > 0 ? "tone-good" : goalPnl < 0 ? "tone-bad" : ""}
              data-goal-this-year
            >
              {goalPnl > 0 ? "+" : ""}
              {money(goalPnl)}
            </strong>
            <span>this year</span>
          </div>
        </header>
        <div
          className="home-goal-bar"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(goalBar.pct)}
          aria-label="Progress toward the goal this year"
          data-goal-bar
          data-goal-pct={goalPct}
        >
          <span className="home-goal-fill" style={{ width: `${goalBar.pct}%` }} />
        </div>
        <p className="home-goal-line" data-goal-progress>
          {goalBar.reached
            ? `Goal reached: ${money(goalPnl)} this year, ${goalPct}% of ${money(goal.target_per_year)}.`
            : goalPnl > 0
              ? `${goalPct}% of the goal. ${money(goalBar.left)} to go this year.`
              : goalPnl < 0
                ? `0% of the goal. This year is down ${money(Math.abs(goalPnl))}.`
                : "0% of the goal. The bar fills when trades close in profit."}
        </p>
        <p className="simple-hint" data-goal-honest>
          With {money(goal.start_capital)} the average year is {money(goal.avg_year)}. To make{" "}
          {money(goal.target_per_year)} a year you need about {money(goal.capital_for_target)}.
        </p>
        <p className="simple-hint" data-goal-years>
          {goalYearsLine(goal)}
        </p>
      </section>

      <section
        className="card home-paper-goal"
        id="simple-paper"
        data-paper-goal
        data-paper-goal-status={paperStatus.key}
      >
        <header className="home-paper-goal-head">
          <div className="home-paper-goal-copy">
            <h3 data-paper-goal-title>{paperGoal.target_trades} trades on paper</h3>
          </div>
          <span
            className={`home-paper-goal-chip home-paper-goal-chip-${paperStatus.key}`}
            data-paper-goal-status-word
          >
            {paperStatus.word}
          </span>
        </header>
        <div className="home-paper-goal-count">
          <strong data-paper-goal-trades>{paperGoalCount(paperGoal)}</strong>
          <span data-paper-goal-to-go>
            {paperBar.tradesToGo > 0
              ? `${paperBar.tradesToGo} ${paperBar.tradesToGo === 1 ? "trade" : "trades"} to go`
              : "All trades closed"}
          </span>
        </div>
        <p className="home-paper-goal-summary" data-paper-goal-summary>
          {paperSummary}
        </p>
        {milestoneLine(paperGoal) ? (
          <p className="home-paper-goal-milestone" data-paper-goal-milestone>
            {milestoneLine(paperGoal)}
            {lastReachedMilestone(paperGoal)
              ? ` · last: ${lastReachedMilestone(paperGoal)!.label.toLowerCase()}`
              : ""}
          </p>
        ) : null}
        {paperNextCheckLine ? (
          <p className="home-paper-goal-wait" data-paper-goal-next-check>
            {paperNextCheckLine}
          </p>
        ) : null}
        {paperOpenLine ? (
          <p className="home-paper-goal-open-line" data-paper-goal-open-line>
            {paperOpenLine}
          </p>
        ) : null}
        {paperOpenAgeLine ? (
          <p className="home-paper-goal-open-age" data-paper-goal-open-age>
            {paperOpenAgeLine}
          </p>
        ) : null}
        {paperGoal.trades <= 0 ? (
          <p className="home-paper-goal-wait" data-paper-goal-wait>
            No trade has closed yet. The bot looks at the market every 4 hours and waits for a
            breakout; a slow week is normal.
          </p>
        ) : null}
        {paperPaceExpectation ? (
          <p className="home-paper-goal-wait" data-paper-goal-pace-expectation>
            {paperPaceExpectation}
          </p>
        ) : null}
        {paperClose ? (
          <p className="home-paper-goal-wait" data-paper-goal-close>
            {paperClose}
          </p>
        ) : null}
        <p className="home-paper-goal-wait" data-paper-goal-eta>
          {paperEta}
        </p>
        {onOpenPaperTest ? (
          <button
            type="button"
            className="btn btn-ghost home-paper-goal-open"
            data-paper-goal-open
            onClick={onOpenPaperTest}
          >
            See the paper test
          </button>
        ) : null}
        <div
          className="home-paper-goal-bar"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(paperBar.pct)}
          aria-label="Progress of the paper test"
          data-paper-goal-bar
          data-paper-goal-pct={Math.round(paperBar.pct)}
        >
          <span className="home-paper-goal-fill" style={{ width: `${paperBar.pct}%` }} />
        </div>
        <dl className="home-paper-goal-stats">
          <div className="home-paper-goal-stat" data-paper-goal-pf-row>
            <dt>Profit factor</dt>
            <dd data-paper-goal-pf>{paperPf}</dd>
          </div>
          <div className="home-paper-goal-stat">
            <dt>Win rate</dt>
            <dd data-paper-goal-winrate>{paperWinRate}</dd>
          </div>
          <div className="home-paper-goal-stat">
            <dt>Average R</dt>
            <dd data-paper-goal-avgr>{paperAvgR}</dd>
          </div>
          <div className="home-paper-goal-stat">
            <dt>Net</dt>
            <dd
              className={paperGoal.net > 0 ? "tone-good" : paperGoal.net < 0 ? "tone-bad" : ""}
              data-paper-goal-net
            >
              {paperNet}
            </dd>
          </div>
        </dl>
        <p
          className={`home-paper-goal-pf-vs tone-${paperPfVs.tone === "good" ? "good" : paperPfVs.tone === "bad" ? "bad" : "muted"}`}
          data-paper-goal-pf-vs
          data-paper-goal-pf-tone={paperPfVs.tone}
        >
          {paperPfVs.text}
        </p>
        <div className="home-paper-goal-edge" data-paper-goal-edge>
          <p data-paper-goal-edge-line>{paperEdge}</p>
          <p
            className={
              paperBreakevenTone === "good"
                ? "tone-good"
                : paperBreakevenTone === "bad"
                  ? "tone-bad"
                  : ""
            }
            data-paper-goal-need
            data-beats-breakeven={paperBreakevenTone}
          >
            {paperBreakeven}
          </p>
          <p data-paper-goal-expectancy>{paperExpectancy}</p>
        </div>
        <div className="home-paper-log" data-paper-log>
          <span className="home-paper-log-title">Recent paper trades</span>
          {paperEvents.length ? (
            <ul className="home-paper-log-list">
              {paperEvents.map((event) => (
                <li
                  key={`${event.kind}:${event.ts}:${event.symbol}:${event.side}`}
                  className={`home-paper-log-row home-paper-log-${event.kind}`}
                  data-paper-event={event.kind}
                >
                  <span className="home-paper-log-time">{formatDateTime(event.ts)}</span>
                  <span className="home-paper-log-text">{paperEventLine(event)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="home-paper-log-empty" data-paper-log-empty>
              No paper trades opened or closed yet. Opens and closes show here as they happen.
            </p>
          )}
        </div>
        {rHist.length > 0 ? (
          <div className="home-rhist" data-paper-goal-rhist>
            <span className="home-rhist-title">How the trades ended, in R</span>
            <div className="home-rhist-bars">
              {rHist.map((bucket) => (
                <div
                  key={bucket.key}
                  className="home-rhist-col"
                  data-rhist-bucket={bucket.key}
                  data-rhist-count={bucket.count}
                >
                  <span className="home-rhist-count">{bucket.count}</span>
                  <span className="home-rhist-track">
                    <span
                      className={`home-rhist-bar ${
                        bucket.key === "under_-1" || bucket.key === "m1_to_0"
                          ? "home-rhist-bar-bad"
                          : "home-rhist-bar-good"
                      }`}
                      style={{
                        height: `${
                          bucket.count > 0
                            ? Math.max(8, Math.round((bucket.count / rHistMax) * 100))
                            : 0
                        }%`,
                      }}
                    />
                  </span>
                  <span className="home-rhist-label">{bucket.label}</span>
                </div>
              ))}
            </div>
          </div>
        ) : null}
        {paperReplay?.available ? (
          <div
            className="home-paper-replay"
            data-paper-replay
            data-paper-replay-trades={paperReplay.trades ?? 0}
            data-paper-replay-pf={paperReplay.profit_factor ?? 0}
            data-paper-replay-reached={paperReplay.goal?.reached ? "yes" : "no"}
          >
            <div className="home-paper-replay-head">
              <span className="home-paper-replay-title">
                Replay on 2026 candles
                {paperReplayWindow(paperReplay) ? ` (${paperReplayWindow(paperReplay)})` : ""}
              </span>
              {replayChip ? (
                <span
                  className={`home-paper-replay-chip home-paper-replay-chip-${replayChip.tone}`}
                  data-paper-replay-chip
                  data-paper-replay-chip-tone={replayChip.tone}
                >
                  {replayChip.label}
                </span>
              ) : null}
            </div>
            <p data-paper-replay-line>{paperReplayLine(paperReplay)}</p>
            {replayCompare ? (
              <p className="home-paper-replay-vs" data-paper-replay-vs>
                {replayCompare}
              </p>
            ) : null}
            {replayCosts ? (
              <p className="home-paper-replay-costs" data-paper-replay-costs>
                {replayCosts}
              </p>
            ) : null}
            {research?.available ? (
              <p
                className="home-paper-replay-research"
                data-paper-replay-research
                data-research-round={research.round ?? ""}
                data-research-ship={research.decision?.ship ? "yes" : "no"}
              >
                {researchHeadline(research)}
              </p>
            ) : null}
            <p className="simple-hint" data-paper-replay-note>
              {paperReplay.note}
            </p>
          </div>
        ) : paperReplay?.computing ? (
          <p className="simple-hint" data-paper-replay data-paper-replay-state="computing">
            Replaying the same rules on 2026 candles… It takes about a minute and runs once.
          </p>
        ) : null}
        {replayAutoNote ? (
          <p
            className={`simple-hint home-paper-replay-auto home-paper-replay-auto-${replayAutoNote.tone}`}
            data-paper-replay-auto
            data-paper-replay-auto-tone={replayAutoNote.tone}
          >
            {replayAutoNote.line}
          </p>
        ) : null}
        <p
          className="simple-hint"
          data-paper-engine
          data-paper-engine-state={engineCheck.state}
        >
          {engineCheck.line}
        </p>
        <details className="home-more" data-paper-goal-more>
          <summary>More about the test numbers</summary>
          <div className="home-more-body">
            {paperHold ? <p data-paper-goal-hold>{paperHold}</p> : null}
            {paperDrawdown ? <p data-paper-goal-dd>{paperDrawdown}</p> : null}
            {paperStreaks ? <p data-paper-goal-streaks>{paperStreaks}</p> : null}
            {paperRecovery ? <p data-paper-goal-recovery>{paperRecovery}</p> : null}
            {paperPace ? <p data-paper-goal-pace>{paperPace}</p> : null}
            {paperDependence ? <p data-paper-goal-dependence>{paperDependence}</p> : null}
            {paperEdgeT ? <p data-paper-goal-tstat>{paperEdgeT}</p> : null}
            {paperNeed ? <p data-paper-goal-to-pass>{paperNeed}</p> : null}
            {paperChance ? <p data-paper-goal-chance>{paperChance}</p> : null}
            {paperTestChance ? <p data-paper-goal-test-chance>{paperTestChance}</p> : null}
        {pfCurve ? (
          <div
            className="home-pfcurve"
            data-paper-goal-pfcurve
            data-pfcurve-points={pfCurve.points}
            data-pfcurve-last={pfCurve.lastPf.toFixed(2)}
            data-pfcurve-max={pfCurve.maxPf.toFixed(2)}
          >
            <span className="home-pfcurve-title">Profit factor after each trade</span>
            <svg
              className="home-pfcurve-chart"
              viewBox="0 0 640 56"
              preserveAspectRatio="none"
              role="img"
              aria-label="Profit factor after each trade"
            >
              <line
                x1="0"
                y1={pfCurve.oneY}
                x2="640"
                y2={pfCurve.oneY}
                className="home-pfcurve-one"
              />
              <line
                x1="0"
                y1={pfCurve.targetY}
                x2="640"
                y2={pfCurve.targetY}
                className="home-pfcurve-target"
              />
              <path d={pfCurve.area} className="home-pfcurve-area" />
              <path d={pfCurve.d} pathLength={1} className="home-pfcurve-line" />
              <circle cx={pfCurve.lastX} cy={pfCurve.lastY} r="4" className="home-pfcurve-dot" />
            </svg>
            <span className="home-pfcurve-note" data-paper-goal-pfcurve-note>
              {pfCurveNote}
            </span>
          </div>
        ) : null}
        <p className="home-paper-goal-line" data-paper-goal-line>
          {paperGoalLine(paperGoal)}
        </p>
        <p className="home-paper-goal-rule" data-paper-goal-rule>
          {paperGoalRule(paperGoal)}
        </p>
        <p className="simple-hint" data-paper-goal-hint>
          {paperGoalHint(paperGoal, now.getTime())}
        </p>
        <p className="simple-hint" data-paper-goal-backtest>
          The 2020-2026 test made profit factor {goal.profit_factor.toFixed(2)} over {goal.trades}{" "}
          trades. It won {Math.round(goal.win_rate * 100)}% of them.
          {paperPaceMonths
            ? ` At that pace ${paperGoal.target_trades} trades take about ${paperPaceMonths} months.`
            : ""}
        </p>
        {paperVs.ready ? (
          <div
            className={`home-paper-goal-vs home-paper-goal-vs-${paperVs.tone}`}
            data-paper-goal-vs
            data-paper-goal-vs-tone={paperVs.tone}
          >
            <span className="home-paper-goal-vs-title" data-paper-goal-vs-title>
              Against the old test
            </span>
            <p data-paper-goal-vs-pf>{paperVs.pfLine}</p>
            <p data-paper-goal-vs-winrate>{paperVs.winRateLine}</p>
            {paperVs.note ? (
              <p className="simple-hint" data-paper-goal-vs-note>
                {paperVs.note}
              </p>
            ) : null}
          </div>
        ) : null}
          </div>
        </details>
        <div className="home-paper-goal-actions">
          <button
            type="button"
            className="home-paper-goal-copy-btn"
            data-paper-goal-copy
            onClick={() => void copyPaperGoal()}
          >
            copy summary
          </button>
          {paperCopyNote ? (
            <span className="home-paper-goal-copy-note" data-paper-goal-copy-note>
              {paperCopyNote}
            </span>
          ) : null}
        </div>
      </section>

      <GateCard gate={gate} />

      <SystemHealth />

      <section
        className={`card home-ready ${ready.ready ? "home-ready-all" : ""}`}
        data-ready-card
        data-ready-done={ready.done}
        data-ready-total={ready.total}
        data-ready-state={ready.ready ? "ready" : "wait"}
      >
        <header className="home-ready-head">
          <div>
            <h3>Before real money</h3>
          </div>
          <span
            className={`home-ready-chip ${ready.ready ? "home-ready-chip-done" : ""}`}
            data-ready-count
          >
            {ready.done} of {ready.total} checks done
          </span>
        </header>
        <ul className="home-ready-list">
          {ready.items.map((item) => (
            <li
              key={item.key}
              className={`home-ready-item ${item.done ? "home-ready-item-done" : ""}`}
              data-ready-item={item.key}
              data-ready-check={item.done ? "done" : "todo"}
            >
              <span className="home-ready-mark" aria-hidden="true">
                {item.done ? "✓" : "○"}
              </span>
              <div className="home-ready-copy">
                <span className="home-ready-title">{item.title}</span>
                <span className="home-ready-line">{item.line}</span>
              </div>
            </li>
          ))}
        </ul>
        <p className="simple-hint" data-ready-hint>
          These checks are a gate, not a promise. Real fills can be worse than paper. Real money
          stays off until you turn it on.
        </p>
      </section>

      {portfolio && portfolio.members && portfolio.members.length > 0 ? (
        <section className="home-coins" data-coin-chips>
          <div className="home-coins-head">
            <span className="simple-label">The coins the bot watches</span>
            <span className="simple-hint" data-next-look>
              {look
                ? `It looks at the market every ${timeframeWord(snapshot.strategy?.timeframe)}. Next look in ${timeLeftLabel(look.leftMs)}.`
                : "It looks at the market on every new candle."}
            </span>
          </div>
          <div className="home-coins-row">
            {portfolio.members.map((member) => {
              const coinState = member.has_position
                ? "in"
                : member.has_pending
                  ? "soon"
                  : member.block_reason
                    ? "wait"
                    : "watch";
              const coinWord =
                coinState === "in"
                  ? "in a trade"
                  : coinState === "soon"
                    ? "order ready"
                    : coinState === "wait"
                      ? "waiting"
                      : "watching";
              return (
                <div
                  key={member.symbol}
                  className={`home-coin home-coin-${coinState}`}
                  data-coin-chip={member.symbol}
                  data-coin-state={coinState}
                >
                  <span className="home-coin-dot" aria-hidden="true" />
                  <strong className="home-coin-symbol">{member.symbol}</strong>
                  <span className="home-coin-word">{coinWord}</span>
                  {member.has_position && member.unrealized !== null ? (
                    <span
                      className={`home-coin-money ${member.unrealized > 0 ? "tone-good" : member.unrealized < 0 ? "tone-bad" : ""}`}
                    >
                      {member.unrealized > 0 ? "+" : ""}
                      {money(member.unrealized)}
                    </span>
                  ) : null}
                </div>
              );
            })}
          </div>
        </section>
      ) : null}

      <section className="card home-how" data-how-it-works>
        <span className="simple-label">How it works</span>
        <ol className="home-how-steps">
          <li data-how-step="look">
            <strong>1</strong>
            <span>It looks at the market every {timeframeWord(snapshot.strategy?.timeframe)}.</span>
          </li>
          <li data-how-step="trade">
            <strong>2</strong>
            <span>It buys or sells when the trend is clear.</span>
          </li>
          <li data-how-step="stop">
            <strong>3</strong>
            <span>It stops out if the price goes the wrong way.</span>
          </li>
        </ol>
      </section>

      <section className="card home-auto" data-full-auto>
        <div className="home-auto-copy">
          <h3>Full auto</h3>
          <p>
            The bot picks its own risk after every closed trade and comes back by itself after a restart.
            You do not have to press anything: it keeps working on paper.
          </p>
          {autoError ? <p className="tone-bad small">{autoError}</p> : null}
        </div>
        <div className="home-auto-control">
          <span className="home-auto-word" data-full-auto-state data-on={autoMode === "auto" ? "true" : "false"}>
            {autoMode === "auto" ? "On" : autoMode === "manual" ? "Off" : "…"}
          </span>
          <button
            type="button"
            role="switch"
            aria-checked={autoMode === "auto"}
            aria-label="Full auto"
            className="home-switch"
            data-full-auto-toggle
            disabled={autoMode === null || autoBusy}
            onClick={() => void toggleAuto()}
          >
            <span className="home-switch-thumb" aria-hidden="true" />
          </button>
        </div>
        <span className="home-auto-foot">
          {autoMode === "auto"
            ? "Risk is managed for you: it reads the real closed book and moves size, daily cap and trades per day."
            : autoMode === "manual"
              ? "Manual risk: the numbers you save in Settings stay until you turn Full auto back on."
              : "Reading the mode…"}
        </span>
      </section>

      <div className="simple-cards home-stats">
        <article className="simple-card primary home-year" id="simple-money" data-year-card>
          <span className="simple-card-index" aria-hidden="true">01</span>
          <span className="simple-label">Money made this year</span>
          <strong
            className={`simple-big home-year-big ${yearStats && yearStats.pnl_net > 0 ? "tone-good" : yearStats && yearStats.pnl_net < 0 ? "tone-bad" : ""}`}
            data-year-money
          >
            {yearStats ? (
              <AnimatedNumber value={yearStats.pnl_net} format={(value) => `${value > 0 ? "+" : ""}${money(value)}`} />
            ) : (
              "—"
            )}
          </strong>
          <span className="simple-foot">
            {yearStats
              ? `${yearStats.year}: ${yearStats.return_pct > 0 ? "+" : ""}${yearStats.return_pct.toFixed(1)}% on the money at the start of the year`
              : "No closed trades this year yet."}
          </span>
          <span className="simple-hint">
            {yearStats
              ? `${yearStats.trades} ${yearStats.trades === 1 ? "trade" : "trades"} closed, ${yearStats.wins} won, ${yearStats.losses} lost`
              : "The number shows up after the first closed trade."}
          </span>
        </article>

        <article className="simple-card" data-simple-today>
          <span className="simple-card-index" aria-hidden="true">02</span>
          <span className="simple-label">Today</span>
          <strong className={`simple-big ${risk.daily_pnl > 0 ? "tone-good" : risk.daily_pnl < 0 ? "tone-bad" : ""}`}>
            <AnimatedNumber value={risk.daily_pnl} format={(value) => `${value > 0 ? "+" : ""}${money(value)}`} />
          </strong>
          <span className="simple-foot">{dailyPercentLabel(dailyPct)} of account money</span>
          <span className="simple-hint">{lossText}</span>
        </article>

        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">03</span>
          <span className="simple-label">Account balance</span>
          <strong className="simple-big">
            <AnimatedNumber value={risk.equity} format={money} />
          </strong>
          {sinceStart !== null ? (
            <span
              className={`simple-foot ${sinceStart > 0 ? "tone-good" : sinceStart < 0 ? "tone-bad" : ""}`}
              data-since-start
            >
              Since the start: {sinceStart > 0 ? "+" : ""}
              {money(sinceStart)}
              {sinceStartPct !== null ? ` (${sinceStartPct > 0 ? "+" : ""}${Math.round(sinceStartPct)}%)` : ""}
            </span>
          ) : null}
          <span className="simple-hint">
            {position ? "Only closed operations: the open one does not change this figure yet. " : ""}
            {closedTodayLabel(risk.daily_trades)}
            {position ? ", 1 open" : ""},{" "}
            {price !== null ? <>price now <LivePrice price={price} /></> : "no price yet"}
          </span>
        </article>

        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">04</span>
          <span className="simple-label">Open position</span>
          {position ? (
            <>
              <strong className="simple-big">
                {sideLabel(position.side)} {position.units} u
              </strong>
              <span className={`simple-foot ${position.unrealized && position.unrealized > 0 ? "tone-good" : position.unrealized && position.unrealized < 0 ? "tone-bad" : ""}`}>
                {position.unrealized === null
                  ? `Entered at ${formatValue(position.entry_price, "price")}`
                  : position.unrealized === 0
                    ? "Right now it is at par: neither wins nor loses."
                    : `${position.unrealized > 0 ? "winning" : "losing"} ${money(Math.abs(position.unrealized))} right now`}
              </span>
              <span className="simple-hint">
                Entered at {formatValue(position.entry_price, "price")}, stop{" "}
                {formatValue(position.stop_price, "price")}
                {position.target_price !== null ? `, target ${formatValue(position.target_price, "price")}` : ""}
              </span>
              {position.breakeven ? (
                <span className="simple-hint tone-good" data-breakeven>
                  Break-even armed: the stop sits at the entry, this trade can no longer close at a loss.
                </span>
              ) : null}
              {position.trailing ? (
                <span className="simple-hint tone-good" data-trailing>
                  Trailing stop armed: the stop follows the best price by R.
                </span>
              ) : null}
              {Number(risk.limits.exit_on_opposite ?? 0) > 0 ? (
                <span className="simple-hint" data-opposite-exit>
                  Opposite signal exit on: a signal against this trade closes it.
                </span>
              ) : null}
              {Number.isFinite(risk.open_risk) && risk.open_risk > 0 ? (
                <span className="simple-hint" data-position-outlook>
                  {positionOutlook(risk.open_risk, positionRewardRatio(position))}
                </span>
              ) : null}
            </>
          ) : (
            <>
              <strong className="simple-big muted-big">none</strong>
              <span className="simple-foot">There is no money at risk right now</span>
            </>
          )}
          {positions.length > 1 ? (
            <ul className="home-positions" data-portfolio-positions>
              {positions.map((item) => (
                <li key={item.symbol}>
                  <span className="home-positions-symbol">{item.symbol}</span>
                  <span className="home-positions-side">{sideLabel(item.side)}</span>
                  <strong className={item.unrealized && item.unrealized > 0 ? "tone-good" : item.unrealized && item.unrealized < 0 ? "tone-bad" : ""}>
                    {item.unrealized === null ? "—" : `${item.unrealized > 0 ? "+" : ""}${money(item.unrealized)}`}
                  </strong>
                </li>
              ))}
            </ul>
          ) : null}
          {portfolio?.enabled ? (
            <span className="simple-hint" data-portfolio-line>
              {portfolio.open_positions} of {portfolio.max_concurrent} open, {portfolio.symbols.length} coins watched
            </span>
          ) : null}
          {positions.length > 0 ? (
            <div className="home-close">
              <button
                type="button"
                className={`btn ${closeConfirm ? "btn-stop" : "btn-ghost"} home-close-btn`}
                data-close-now
                disabled={closeBusy}
                onClick={() => {
                  if (closeConfirm) {
                    void closeNow();
                  } else {
                    setCloseConfirm(true);
                    setCloseError(null);
                  }
                }}
              >
                {closeBusy ? "…" : closeConfirm ? "Yes, close now" : "Close now"}
              </button>
              {closeConfirm ? (
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => setCloseConfirm(false)}
                >
                  Cancel
                </button>
              ) : null}
              {closeError ? (
                <span className="tone-bad small" data-close-error>
                  {closeError}
                </span>
              ) : null}
            </div>
          ) : null}
        </article>
      </div>

      <div className="simple-cards home-safe-row">
        <article className={`simple-card home-safe home-safe-${safeTone}`} data-safe-card data-safe={safeTone}>
          <span className="simple-card-index" aria-hidden="true">05</span>
          <span className="simple-label">Is it safe?</span>
          <strong className="simple-big home-safe-big" data-safe-answer>
            {safeTone === "safe" ? "Yes" : "Careful"}
          </strong>
          <span className="simple-foot" data-safe-line>
            {riskMoney !== null
              ? `It can lose at most ${money(riskMoney)} on one trade`
              : "The risk per trade is not set"}
            {dayStopMoney !== null ? ` and ${money(dayStopMoney)} in one day.` : "."}
          </span>
          <span className="simple-hint">
            {maxDrawdownPct !== null ? `It stops if the account drops ${Math.round(maxDrawdownPct)}% from its best. ` : ""}
            {maxOpen !== null ? `At most ${maxOpen} ${maxOpen === 1 ? "trade" : "trades"} open at once. ` : ""}
            {realMoneyOn ? "Real money is on." : "Right now it uses play money."}
          </span>
          {drawdownLine ? (
            <span className="simple-hint" data-safe-drawdown>
              {drawdownLine}
            </span>
          ) : null}
        </article>

        <article className={`simple-card home-real ${realMoneyOn ? "home-real-on" : ""}`} data-real-money data-real-on={realMoneyOn ? "true" : "false"}>
          <span className="simple-card-index" aria-hidden="true">06</span>
          <span className="simple-label">Real money</span>
          <strong className="simple-big home-real-big" data-real-state>
            {realMoneyOn ? "On" : isLive ? "Dry run" : "Off"}
          </strong>
          <span className="simple-foot">
            {realMoneyOn
              ? "The bot trades with your real money, with the safety limits below."
              : isLive
                ? "Live mode is on but dry run is on: orders are only written to the log."
                : "Play money only. Nothing real is bought or sold."}
          </span>
          <span className="simple-hint" data-real-limits>
            {liveInfo
              ? `Max ${money(liveInfo.limits.max_order_notional_usd)} per order, max ${money(liveInfo.limits.max_position_notional_usd)} at once, stop after ${money(liveInfo.limits.max_daily_loss_usd)} lost in a day, max ${liveInfo.limits.max_orders_per_day} orders a day.`
              : "Safety limits: small orders, a daily stop and a kill switch."}
          </span>
          {liveError ? <p className="tone-bad small" data-real-error>{liveError}</p> : null}
          <div className="home-real-actions">
            <button
              type="button"
              className={`btn ${realMoneyOn ? "btn-ghost" : "btn-start"} home-real-btn`}
              data-real-toggle
              disabled={liveBusy}
              onClick={() => void toggleRealMoney()}
            >
              {liveBusy
                ? "…"
                : realMoneyOn
                  ? "Back to play money"
                  : liveConfirm
                    ? "Yes, use real money"
                    : "Use real money"}
            </button>
            {liveConfirm && !realMoneyOn ? (
              <button type="button" className="btn btn-ghost" onClick={() => setLiveConfirm(false)}>
                Cancel
              </button>
            ) : null}
          </div>
          {!realMoneyOn && !keysReady && liveInfo ? (
            <span className="simple-hint" data-real-keys>
              Add your OKX keys first to use real money.
            </span>
          ) : null}
        </article>
      </div>

      <section className="card home-weeks" id="simple-week" data-week-card>
        <header className="home-weeks-head">
          <div>
            <h3>Each square is one week</h3>
          </div>
          <div className="home-weeks-now">
            <strong
              className={thisWeek > 0 ? "tone-good" : thisWeek < 0 ? "tone-bad" : ""}
              data-week-this
            >
              {thisWeek > 0 ? "+" : ""}
              {money(thisWeek)}
            </strong>
            <span>this week</span>
          </div>
        </header>
        <p className="home-weeks-line" data-week-line>
          {thisWeekTrades > 0
            ? `This week: ${thisWeekTrades} ${thisWeekTrades === 1 ? "trade" : "trades"} closed, ${thisWeekWins} won, ${thisWeekLosses} lost, ${thisWeek > 0 ? "+" : ""}${money(thisWeek)}.`
            : "This week: no closed trades yet."}
        </p>
        <div className="home-weeks-grid" data-week-squares>
          {weeks.map((week, index) => (
            <span
              key={week.key}
              className={`home-week home-week-${week.state}`}
              data-week-square
              data-week-state={week.state}
              style={{ animationDelay: `${Math.min(index, 24) * 16}ms` }}
              role="img"
              aria-label={`Week of ${week.label}: ${
                week.pnl === null ? "no trades" : `${week.pnl > 0 ? "+" : ""}${money(week.pnl)}`
              }`}
              title={`Week of ${week.label}: ${
                week.pnl === null ? "no trades" : `${week.pnl > 0 ? "+" : ""}${money(week.pnl)}`
              }`}
            />
          ))}
        </div>
        <span className="simple-hint" data-week-legend>
          Green = money made. Red = money lost. Grey = no trades. {greenWeeks} green, {redWeeks} red
          so far this year.
        </span>
      </section>

      <section className="card home-week-review" data-week-review>
        <header className="home-week-review-head">
          <div>
            <h3 data-week-review-range>
              Week of {week.startLabel} to {week.endLabel}
            </h3>
          </div>
          {week.trades > 0 ? (
            <div className="home-paper-goal-actions home-week-review-actions">
              <button
                type="button"
                className="home-paper-goal-copy-btn"
                data-week-copy
                onClick={() => void copyWeekReview()}
              >
                copy week summary
              </button>
              {weekCopyNote ? (
                <span className="home-paper-goal-copy-note" data-week-copy-note>
                  {weekCopyNote}
                </span>
              ) : null}
            </div>
          ) : null}
        </header>
        {week.trades === 0 ? (
          <p className="home-what-empty" data-week-review-empty>
            No trades closed this week yet. The review fills in as trades close.
          </p>
        ) : (
          <>
            <div className="home-week-review-stats">
              <div className="home-week-review-stat" data-week-review-trades>
                <span className="home-what-title">Trades</span>
                <strong>{week.trades}</strong>
                <span className="home-week-review-sub">
                  {week.wins} won, {week.losses} lost{week.flats > 0 ? `, ${week.flats} flat` : ""}
                </span>
              </div>
              <div className="home-week-review-stat" data-week-review-net>
                <span className="home-what-title">Net</span>
                <strong className={week.net > 0 ? "tone-good" : week.net < 0 ? "tone-bad" : ""}>
                  {week.net > 0 ? "+" : ""}
                  {money(week.net)}
                </strong>
                <span className="home-week-review-sub">
                  {week.avgR !== null
                    ? `Average ${week.avgR > 0 ? "+" : ""}${week.avgR.toFixed(2)}R`
                    : "Average R not saved"}
                </span>
              </div>
              <div className="home-week-review-stat" data-week-review-pf>
                <span className="home-what-title">Profit factor</span>
                <strong
                  className={
                    week.profitFactor === null ? "" : week.profitFactor >= 1 ? "tone-good" : "tone-bad"
                  }
                >
                  {week.profitFactor !== null ? week.profitFactor.toFixed(2) : "—"}
                </strong>
                <span className="home-week-review-sub">
                  {week.grossLoss > 0
                    ? `made ${money(week.grossProfit)}, lost ${money(week.grossLoss)}`
                    : `made ${money(week.grossProfit)}, no losses`}
                </span>
              </div>
            </div>
            {weekBest ? (
              <p className="simple-hint" data-week-review-best>
                {weekBest}
              </p>
            ) : null}
            {weekTags ? (
              <p className="simple-hint" data-week-review-tags>
                {weekTags}
              </p>
            ) : (
              <p className="simple-hint" data-week-review-tags-empty>
                No tag on this week's trades yet. Add one in recent closes to see what each tag made.
              </p>
            )}
            {weekDays ? (
              <p className="simple-hint" data-week-review-days>
                {weekDays}
              </p>
            ) : null}
            {weekCosts ? (
              <p className="simple-hint" data-week-review-costs>
                {weekCosts}
              </p>
            ) : null}
            <p className="simple-hint" data-week-review-note>
              A week is a small sample: a hint, not a verdict. Paper money only.
            </p>
          </>
        )}
      </section>

      <section className="card home-what-works" id="simple-works" data-what-works>
        <header className="home-what-head">
          <h3>What worked this year</h3>
        </header>
        {worked.trades === 0 ? (
          <p className="home-what-empty" data-what-works-empty>
            No closed trades this year yet.
          </p>
        ) : (
          <>
            <div className="home-what-grid">
              <div className="home-what-block" data-what-works-coins>
                <span className="home-what-title">By coin</span>
                <ul className="home-what-list">
                  {worked.byCoin.map((row) => (
                    <li key={row.key} className="home-what-row" data-what-works-coin={row.key}>
                      <span className="home-what-name">{row.word}</span>
                      <span className="home-what-count">
                        {row.trades} {row.trades === 1 ? "trade" : "trades"}
                      </span>
                      <strong className={row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}>
                        {row.net > 0 ? "+" : ""}
                        {money(row.net)}
                      </strong>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="home-what-block" data-what-works-exits>
                <span className="home-what-title">By how the trade ended</span>
                <ul className="home-what-list">
                  {worked.byExit.map((row) => (
                    <li key={row.key} className="home-what-row" data-what-works-exit={row.key}>
                      <span className="home-what-name">{row.word}</span>
                      <span className="home-what-count">
                        {row.trades} {row.trades === 1 ? "trade" : "trades"}
                      </span>
                      <strong className={row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}>
                        {row.net > 0 ? "+" : ""}
                        {money(row.net)}
                      </strong>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="home-what-block" data-what-works-days>
                <span className="home-what-title">By weekday</span>
                <ul className="home-what-list">
                  {worked.byDay.map((row) => (
                    <li key={row.key} className="home-what-row" data-what-works-day={row.key}>
                      <span className="home-what-name">{row.word}</span>
                      <span className="home-what-count">
                        {row.trades} {row.trades === 1 ? "trade" : "trades"}
                      </span>
                      <strong className={row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}>
                        {row.net > 0 ? "+" : ""}
                        {money(row.net)}
                      </strong>
                    </li>
                  ))}
                </ul>
              </div>
              {worked.byHold.length > 0 ? (
                <div className="home-what-block" data-what-works-holds>
                  <span className="home-what-title">By how long it was held</span>
                  <ul className="home-what-list">
                    {worked.byHold.map((row) => (
                      <li key={row.key} className="home-what-row" data-what-works-hold={row.key}>
                        <span className="home-what-name">{row.word}</span>
                        <span className="home-what-count">
                          {row.trades} {row.trades === 1 ? "trade" : "trades"}
                        </span>
                        <strong className={row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}>
                          {row.net > 0 ? "+" : ""}
                          {money(row.net)}
                        </strong>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
              <div className="home-what-block" data-what-works-sides>
                <span className="home-what-title">By side</span>
                <ul className="home-what-list">
                  {worked.bySide.map((row) => (
                    <li key={row.key} className="home-what-row" data-what-works-side={row.key}>
                      <span className="home-what-name">{row.word}</span>
                      <span className="home-what-count">
                        {row.trades} {row.trades === 1 ? "trade" : "trades"}
                      </span>
                      <strong className={row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}>
                        {row.net > 0 ? "+" : ""}
                        {money(row.net)}
                      </strong>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="home-what-block" data-what-works-tags>
                <span className="home-what-title">By tag</span>
                {tagPerf.rows.length > 0 ? (
                  <ul className="home-what-list">
                    {tagPerf.rows.map((row) => (
                      <li key={row.tag} className="home-what-row" data-what-works-tag={row.tag}>
                        <span className="home-what-name">{row.tag}</span>
                        <span className="home-what-count">
                          {row.trades} {row.trades === 1 ? "trade" : "trades"}
                        </span>
                        <strong className={row.net > 0 ? "tone-good" : row.net < 0 ? "tone-bad" : ""}>
                          {row.net > 0 ? "+" : ""}
                          {money(row.net)}
                        </strong>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="simple-hint" data-what-works-tags-empty>
                    No trade has a tag yet. Add a tag on a recent close to see what each one makes.
                  </p>
                )}
              </div>
            </div>
            <p className="simple-hint" data-what-works-hint>
              {worked.enough
                ? "Counts matter more than the money. One big trade can move a line a lot."
                : `Only ${worked.trades} ${worked.trades === 1 ? "trade" : "trades"} this year: too few to tell what works. Counts matter more than the money.`}
            </p>
            {tagLine ? (
              <p className="simple-hint" data-what-works-tags-line>
                {tagLine}
              </p>
            ) : null}
            {costsLine ? (
              <p className="simple-hint" data-what-works-costs>
                {costsLine}
              </p>
            ) : null}
            <details className="home-more" data-what-works-more>
              <summary>More about this year</summary>
              <div className="home-more-body">
            {rideConcentration ? (
              <p className="simple-hint" data-what-works-concentration>
                {rideConcentration}
              </p>
            ) : null}
            {rideMonths ? (
              <p className="simple-hint" data-what-works-months>
                {rideMonths}
              </p>
            ) : null}
            {rideDays ? (
              <p className="simple-hint" data-what-works-daystats>
                {rideDays}
              </p>
            ) : null}
            {rideDayRide ? (
              <p className="simple-hint" data-what-works-dayride>
                {rideDayRide}
              </p>
            ) : null}
            {rideConsistency ? (
              <p className="simple-hint" data-what-works-consistency>
                {rideConsistency}
              </p>
            ) : null}
            {exitQualityText ? (
              <p className="simple-hint" data-what-works-exit-quality>
                {exitQualityText}
              </p>
            ) : null}
              </div>
            </details>
          </>
        )}
      </section>

      <section
        className="card home-agent"
        id="simple-research"
        data-ai-research
        data-agent-available={agent?.available ? "yes" : "no"}
        data-agent-running={agent?.running ? "yes" : "no"}
      >
        <header className="home-agent-head">
          <h3>AI research</h3>
        </header>
        <p className="home-agent-line" data-agent-headline>
          {agentHeadline(agent)}
        </p>
        {agent?.running ? (
          <p className="home-agent-progress" data-agent-progress>
            {agent.progress?.detail || agent.progress?.stage || "Working…"}
          </p>
        ) : null}
        <p className="simple-hint" data-agent-journal>
          {agentJournalLine(agent)}
        </p>
        {agent?.available ? (
          <>
            <div className="home-agent-grid">
              <div className="home-agent-block" data-agent-wins>
                <span className="home-agent-title">What worked</span>
                {agentBucketLines(agent.attribution?.top_wins).length > 0 ? (
                  <ul className="home-agent-list">
                    {agentBucketLines(agent.attribution?.top_wins).map((line, index) => (
                      <li key={`win-${index}`} className="home-agent-row home-agent-row-good">
                        {line}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="simple-hint">No clear win yet.</p>
                )}
              </div>
              <div className="home-agent-block" data-agent-mistakes>
                <span className="home-agent-title">What went wrong</span>
                {agentBucketLines(agent.attribution?.top_mistakes).length > 0 ? (
                  <ul className="home-agent-list">
                    {agentBucketLines(agent.attribution?.top_mistakes).map((line, index) => (
                      <li key={`miss-${index}`} className="home-agent-row home-agent-row-bad">
                        {line}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="simple-hint">No clear mistake yet.</p>
                )}
              </div>
            </div>
            {(agent.proposals ?? []).length > 0 ? (
              <div className="home-agent-proposals" data-agent-proposals>
                <span className="home-agent-title">Last round</span>
                <ul className="home-agent-list">
                  {(agent.proposals ?? []).map((proposal) => (
                    <li key={proposal.id} className="home-agent-proposal" data-agent-proposal={proposal.id}>
                      <div className="home-agent-proposal-head">
                        <strong>{proposal.name}</strong>
                        <span
                          className={`home-agent-chip home-agent-chip-${agentProposalTone(proposal)}`}
                          data-agent-proposal-status={proposal.status}
                        >
                          {proposal.status === "passed" ? "passed" : "failed"}
                        </span>
                      </div>
                      <p className="home-agent-rule">{agentProposalRule(proposal)}</p>
                      <p className="home-agent-why">{agentProposalWhy(proposal)}</p>
                      <p className="home-agent-expected">{agentProposalExpected(proposal)}</p>
                      <p className="home-agent-result">{agentProposalVerdict(proposal)}</p>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <p className="simple-hint" data-agent-memory>
              {agentMemoryLine(agent)}
            </p>
            {agentBlockedLine(agent) ? (
              <p className="simple-hint" data-agent-blocked>
                {agentBlockedLine(agent)}
              </p>
            ) : null}
            {agentClosestLine(agent) ? (
              <p className="simple-hint" data-agent-closest>
                {agentClosestLine(agent)}
              </p>
            ) : null}
            <p className="simple-hint" data-agent-schedule>
              {agentScheduleLine(agent)}
            </p>
            <p className="simple-hint" data-agent-note>
              {agent.note}
            </p>
          </>
        ) : null}
      </section>

      <RepoAgentRow />

      <section className="card home-words" data-glossary>
        <header className="home-words-head">
          <h3>What the words mean</h3>
        </header>
        <details className="home-more" data-glossary-more>
          <summary>Open the word list</summary>
          <dl className="home-words-list">
          <div className="home-words-row" data-glossary-row="stop">
            <dt>Stop</dt>
            <dd>The price where the bot gets out so a loss stays small.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="drawdown">
            <dt>Drawdown</dt>
            <dd>How far the account is below its best day. It is the pain on the way down.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="profit-factor">
            <dt>Profit factor</dt>
            <dd>Money won divided by money lost. Above 1 means the wins beat the losses.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="win-rate">
            <dt>Win rate</dt>
            <dd>The share of closed trades that made money. 33% means 1 in 3 trades won.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="payoff">
            <dt>Payoff</dt>
            <dd>The average win divided by the average loss. 3.60 means wins are 3.6 times bigger than losses.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="breakeven-win-rate">
            <dt>Breakeven win rate</dt>
            <dd>
              The win rate the test needs to break even at its own average win and loss. Under it, the test
              loses money.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="test-needs">
            <dt>What the test needs</dt>
            <dd>
              How many of the trades left must win to reach the {paperGoal.target_pf} profit factor at
              the current average win and loss. The chance lines are guesses: one from the trades
              closed so far, one from the 2020-2026 test numbers.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="expectancy">
            <dt>Expectancy</dt>
            <dd>The money one closed trade made on average. Net money divided by closed trades.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="average-r">
            <dt>Average R</dt>
            <dd>
              How much one trade made or lost against the money risked. +1R means the trade made back
              what was risked; -1R means it lost the full risk.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="fees-funding">
            <dt>Fees and funding</dt>
            <dd>
              The money the exchange takes on each trade (fees) and the small payment a held trade
              pays or gets every few hours (funding).
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="recovery-factor">
            <dt>Recovery factor</dt>
            <dd>
              The net money divided by the deepest fall. A high number means the test made back
              many times what it lost at its worst.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="losing-streak">
            <dt>Losing streak</dt>
            <dd>
              How many losing trades came one after another. The longest one shows what a bad run
              can look like.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="consistency">
            <dt>Consistency</dt>
            <dd>
              The share of the year's net that came from the best day. Under 50% means no single
              day carries the year.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="profit-dependence">
            <dt>Profit dependence</dt>
            <dd>
              What the profit factor would be without the best trade, and without the 3 best
              trades. Under 1.00 means a few big trades carry the test.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="left-on-table">
            <dt>Left on the table</dt>
            <dd>
              The best move a winning trade reached minus what it actually made, in R. A low share
              kept means the exit gave back a move that was there.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="tag">
            <dt>Tag</dt>
            <dd>
              A short word you save on a trade, like plan or chop. The What worked and week review
              cards show what each tag made.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="replay">
            <dt>Replay</dt>
            <dd>
              The candles while one trade was open, one step at a time, with the move in R at each
              candle.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="week-review">
            <dt>Week review</dt>
            <dd>
              This week from Monday to Sunday: trades, net, average R, best and worst trade, and
              what each tag made. A week is a small sample, not a verdict.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="t-statistic">
            <dt>t-statistic</dt>
            <dd>
              How many standard errors the average trade sits above zero. Around 2 or more means
              luck alone would rarely produce it; under 2 the sample is still small.
            </dd>
          </div>
          <div className="home-words-row" data-glossary-row="volatility">
            <dt>Volatility</dt>
            <dd>How much the price jumps around. The bot bets smaller when it jumps a lot.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="walk-forward">
            <dt>Walk-forward list</dt>
            <dd>Each January the bot picks coins using only past closed trades, never future ones.</dd>
          </div>
          <div className="home-words-row" data-glossary-row="backtest">
            <dt>Backtest</dt>
            <dd>A test on old prices. It shows what would have happened, not what will happen.</dd>
          </div>
          </dl>
        </details>
      </section>

      {spark && equity ? (
        <section className="card home-equity" data-equity-card>
          <header className="home-equity-head">
            <div>
              <h3>Account curve</h3>
            </div>
            <div className="home-equity-figure">
              <strong className={equityTone}>{signedValue(equity.change)}</strong>
              <span>{equityChangeText(equity)}</span>
            </div>
          </header>
          <svg
            className="home-spark"
            viewBox="0 0 640 132"
            preserveAspectRatio="none"
            role="img"
            aria-label="Paper account curve"
          >
            <defs>
              <linearGradient id="home-spark-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" style={{ stopColor: "var(--accent)", stopOpacity: 0.34 }} />
                <stop offset="100%" style={{ stopColor: "var(--accent)", stopOpacity: 0 }} />
              </linearGradient>
            </defs>
            <line x1="0" y1={spark.zeroY} x2="640" y2={spark.zeroY} className="home-spark-zero" />
            <path d={spark.area} className="home-spark-area" />
            <path d={spark.d} pathLength={1} className="home-spark-line" />
            <circle cx={spark.lastX} cy={spark.lastY} r="4.5" className="home-spark-dot" />
          </svg>
          {underwater ? (
            <div className="home-underwater" data-underwater data-underwater-max={underwater.maxDrop.toFixed(2)}>
              <span className="home-underwater-label">How far under the best day</span>
              <svg
                className="home-underwater-chart"
                viewBox="0 0 640 56"
                preserveAspectRatio="none"
                role="img"
                aria-label="Drawdown from the best day"
              >
                <line
                  x1="0"
                  y1={underwater.zeroY}
                  x2="640"
                  y2={underwater.zeroY}
                  className="home-underwater-zero"
                />
                <path d={underwater.area} className="home-underwater-area" />
                <path d={underwater.d} pathLength={1} className="home-underwater-line" />
              </svg>
            </div>
          ) : null}
          <p className="simple-hint" data-underwater-line>
            {underwaterText}
          </p>
        </section>
      ) : null}

      <section className="card simple-history" id="simple-history">
        <header className="card-header">
          <h3>recent closes</h3>
          <span className="badge">{session.label}</span>
        </header>
        {tradesError ? (
          <p className="empty tone-warn">
            Could not load trade history. The Today card still uses engine data.{" "}
            <button
              type="button"
              className="btn btn-ghost"
              data-retry-trades
              onClick={() => {
                setTradesError(false);
                setTradesReload((count) => count + 1);
              }}
            >
              Try again
            </button>
          </p>
        ) : trades.length === 0 ? (
          <div className="simple-empty" data-empty-closes>
            <svg
              className="simple-empty-icon"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M4 17l5-5 4 3 7-8" />
              <path d="M4 21h16" />
            </svg>
            <div className="simple-empty-copy">
              <p className="simple-empty-title">
                {tradesLoaded ? "No trades closed yet." : "Reading the latest trades…"}
              </p>
              {tradesLoaded ? (
                <p className="simple-empty-hint">
                  {status === "running"
                    ? "The bot is watching the market. The first paper trade will show up here when the rule fires."
                    : "Press Start and the bot will open its first trade when the rule fires."}
                </p>
              ) : null}
            </div>
            {tradesLoaded && status !== "running" ? (
              <DispatchButton action="start" label="Start" />
            ) : null}
          </div>
        ) : (
          <ul className="simple-list">
            {trades.slice(0, 3).map((trade) => {
              const pnl = toFinite(trade.pnl_net);
              const measured = pnl !== null;
              const side =
                trade.side === null || trade.side === undefined ? "—" : sideLabel(String(trade.side));
              const reasonWord = exitWord(trade.exit_reason);
              const tradeKey = String(trade.id ?? "");
              const hasId = trade.id !== null && trade.id !== undefined && tradeKey !== "";
              const tradeId = hasId ? Number(trade.id) : null;
              const entry = journal[tradeKey];
              const hasJournal = Boolean(entry && ((entry.tags?.length ?? 0) > 0 || entry.note));
              const editing = journalEditId === tradeKey;
              const replayOpen = tradeId !== null && replayId === tradeId;
              return (
                <li key={String(trade.id ?? `${trade.side}-${trade.closed_ts}-${trade.pnl_net}`)}>
                  <span className="simple-list-side">{side}</span>
                  <span className="simple-list-when">{formatDateTime(String(trade.closed_ts))}</span>
                  <span className="simple-list-why">{reasonWord}</span>
                  <strong
                    className={
                      measured ? (pnl > 0 ? "tone-good" : pnl < 0 ? "tone-bad" : "") : "muted"
                    }
                  >
                    {pnl === null ? "—" : `${pnl > 0 ? "+" : ""}${money(pnl)}`}
                  </strong>
                  {hasJournal && entry ? (
                    <span className="simple-list-journal" data-recent-journal={tradeKey}>
                      {entry.tags?.length ? (
                        <span className="simple-list-tags">
                          {entry.tags.map((tag) => (
                            <span key={tag} className="simple-list-tag" data-recent-tag={tag}>
                              {tag}
                            </span>
                          ))}
                        </span>
                      ) : null}
                      {entry.note ? <span className="simple-list-note">{entry.note}</span> : null}
                      <button
                        type="button"
                        className="simple-list-edit"
                        data-recent-edit={tradeKey}
                        onClick={() => openJournalEditor(tradeKey, entry)}
                      >
                        edit note
                      </button>
                      {tradeId !== null ? (
                        <button
                          type="button"
                          className="simple-list-edit"
                          data-recent-replay={tradeKey}
                          onClick={() =>
                            setReplayId((current) => (current === tradeId ? null : tradeId))
                          }
                        >
                          {replayOpen ? "hide replay" : "replay"}
                        </button>
                      ) : null}
                    </span>
                  ) : (
                    <span className="simple-list-journal">
                      <button
                        type="button"
                        className="simple-list-edit"
                        data-recent-edit={tradeKey}
                        onClick={() => openJournalEditor(tradeKey, entry)}
                      >
                        add note
                      </button>
                      {tradeId !== null ? (
                        <button
                          type="button"
                          className="simple-list-edit"
                          data-recent-replay={tradeKey}
                          onClick={() =>
                            setReplayId((current) => (current === tradeId ? null : tradeId))
                          }
                        >
                          {replayOpen ? "hide replay" : "replay"}
                        </button>
                      ) : null}
                    </span>
                  )}
                  {editing ? (
                    <form
                      className="simple-list-editor"
                      data-recent-editor={tradeKey}
                      onSubmit={(event) => {
                        event.preventDefault();
                        void saveJournalEntry(tradeKey);
                      }}
                    >
                      <label className="simple-list-field">
                        <span>note</span>
                        <textarea
                          data-recent-note
                          value={journalNote}
                          maxLength={600}
                          rows={2}
                          placeholder="what happened and why"
                          onChange={(event) => setJournalNote(event.target.value)}
                        />
                      </label>
                      <label className="simple-list-field">
                        <span>tags</span>
                        <input
                          data-recent-tags
                          value={journalTagsText}
                          placeholder="comma separated, up to 5"
                          onChange={(event) => setJournalTagsText(event.target.value)}
                        />
                      </label>
                      {journalError ? (
                        <p className="tone-bad small" data-recent-error>
                          {journalError}
                        </p>
                      ) : null}
                      <div className="simple-list-editor-actions">
                        <button type="submit" className="btn" data-recent-save disabled={journalSaving}>
                          {journalSaving ? "saving…" : "save note"}
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost"
                          data-recent-clear
                          disabled={journalSaving}
                          onClick={() => void clearJournalEntry(tradeKey)}
                        >
                          clear
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost"
                          data-recent-cancel
                          onClick={() => {
                            setJournalEditId(null);
                            setJournalError(null);
                          }}
                        >
                          cancel
                        </button>
                      </div>
                    </form>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
        {oldClosesNote ? (
          <p className="simple-hint" data-old-closes-note>
            {oldClosesNote}
          </p>
        ) : null}
        {replayId !== null ? (
          <TradeReplayPanel tradeId={replayId} onClose={() => setReplayId(null)} />
        ) : null}
        {trades.length > 0 ? (
          dayTrades.length > 0 ? (
            <RecapLine recap={summarize(dayTrades)} />
          ) : (
            <p className="simple-recap" data-recap-today>
              No trades have closed today.
            </p>
          )
        ) : null}
        <footer className="simple-footer">
          {trades.length > 0 ? (
            <button
              type="button"
              className="btn btn-ghost"
              data-daily-report
              onClick={() => downloadDailyReport(summarize(dayTrades), reportDay, reportSession)}
            >
              Download today's report
            </button>
          ) : null}
          <button
            type="button"
            className="btn btn-ghost"
            data-session-report
            onClick={() => {
              // The journal is saved from another screen: read it fresh before
              // the report is built so a slow first load never drops the notes.
              void (async () => {
                let latest = journal;
                if (typeof api.journal === "function") {
                  try {
                    const data = await api.journal();
                    latest = data?.entries ?? latest;
                    setJournal(latest);
                  } catch {
                    /* keep the last known entries */
                  }
                }
                downloadSessionReport({
                  day: reportDay,
                  session: reportSession,
                  mode: snapshot.mode,
                  status: snapshot.status,
                  recap: summarize(dayTrades),
                  risk,
                  position,
                  trades: dayTrades,
                  journal: latest,
                });
              })();
            }}
          >
            download full report
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => setMode("advanced")}>
            View all in Advanced
          </button>
          <DataSource />
          <span className="maker">made by ezur</span>
        </footer>
      </section>

      <details
        className="card simple-more"
        data-simple-more
        onToggle={(event) => setMoreOpen(event.currentTarget.open)}
      >
        <summary>
          <span>More details</span>
          <small>Risk, performance, strategy and alerts</small>
        </summary>
        {moreOpen ? (
        <div className="simple-more-body">
          <section className="simple-more-section">
            <h4>Risk today</h4>
            <div className="simple-budget-grid" data-start-budget-grid>
              <RiskBudgetCard
                dailyPnl={risk.daily_pnl}
                dailyTrades={risk.daily_trades}
                equity={risk.equity}
                limits={risk.limits}
              />
              <SessionClock
                position={position}
                session={session}
                now={now.getTime()}
                lastUpdate={lastUpdate}
              />
            </div>
            <RiskDrawdownCard />
            <article className="simple-card" data-risk-card>
              <RiskGuard
                openRisk={risk.open_risk}
                equity={risk.equity}
                configuredPct={risk.limits.risk_per_trade_pct}
                dailyLossLimit={dailyLossLimit}
              />
            </article>
          </section>
          <section className="simple-more-section">
            <h4>Performance</h4>
            <div className="simple-cards">
              <ClosureChart trades={trades} />
              <DailyResults trades={trades} />
              <PairPerformance trades={trades} />
              <PositionSizer
                equity={risk.equity}
                riskPct={risk.limits.risk_per_trade_pct ?? null}
                price={price}
                symbol={primarySymbol ?? null}
              />
            </div>
            <ResultTape trades={trades} loading={!tradesLoaded && !tradesError} />
          </section>
          <section className="simple-more-section">
            <h4>Strategy</h4>
            <BrainPanel />
            <AutoPresetStrip />
            <BacktestCard />
            <AnnualBacktestCard />
            <StrategyCompareCard />
          </section>
          <section className="simple-more-section">
            <h4>Alerts</h4>
            <SystemAlertsCard />
          </section>
        </div>
        ) : null}
      </details>
    </div>
  );
}

/**
 * The book this dashboard reads, straight from `/api/health`. The exe and the
 * browser tab show the same line when they share the same database; if they
 * ever differ, the path is right here in the footer.
 */
function DataSource() {
  const [db, setDb] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    const load = () => {
      // Older test doubles mock `api` without `health`: the line is optional.
      if (typeof api.health !== "function") return;
      void api
        .health()
        .then((payload) => {
          if (alive) setDb(payload?.storage?.db ?? null);
        })
        .catch(() => {
          /* the footer simply omits the line */
        });
    };
    load();
    const timer = window.setInterval(load, 60_000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);
  if (!db) return null;
  // The profile folder and the file name are enough; the full path stays in the tooltip.
  const shown = db.replace(/\\/g, "/").split("/").slice(-2).join("/");
  return (
    <span className="muted small" data-db-source title={db}>
      book: {shown}
    </span>
  );
}

export function RecapLine({ recap }: { recap: Recap }) {
  const reason = recap.mainReason ? exitWord(recap.mainReason) : null;
  return (
    <p className="simple-recap" data-recap>
      Today: <b>{recap.total}</b> {recap.total === 1 ? "operation" : "operations"},{" "}
      {/* A zero in green is read as a profit and a zero in red as a loss. */}
      <b className={recap.wins > 0 ? "tone-good" : undefined}>{recap.wins}</b>{" "}
      {recap.wins === 1 ? "win" : "wins"},{" "}
      <b className={recap.losses > 0 ? "tone-bad" : undefined}>{recap.losses}</b>{" "}
      {recap.losses === 1 ? "loss" : "losses"}.
      {recap.unmeasured > 0 ? (
        <>
          {" "}
          <b>{recap.unmeasured}</b> unmeasured.
        </>
      ) : null}
      {recap.losses > 0 ? <> Worst: <b className="tone-bad">{money(recap.worst)}</b>.</> : null}
      {recap.total > 0 ? (
        <>
          {" "}
          Net:{" "}
          <b className={recap.net > 0 ? "tone-good" : recap.net < 0 ? "tone-bad" : undefined}>
            {recap.net > 0 ? "+" : ""}
            {money(recap.net)}
          </b>
          .{" "}
          PF: <b>{recap.profitFactor === null ? "\u221e" : recap.profitFactor.toFixed(2)}</b>.
          {recap.worstStreak > 0 ? (
            <>
              {" "}
              Worst streak: <b className="tone-bad">{recap.worstStreak}</b>.
            </>
          ) : null}
          {recap.maxDrawdown > 0 ? (
            <>
              {" "}
              Max drawdown: <b className="tone-bad">{money(recap.maxDrawdown)}</b>.
            </>
          ) : null}
        </>
      ) : null}
      {reason ? <> Most common: {reason}.</> : null}
      {recap.fees > 0 ? (
        <>
          {" "}
          Fees took <b className="tone-cost">{money(recap.fees)}</b>; without them the day would be{" "}
          <b className={recap.gross > 0 ? "tone-good" : recap.gross < 0 ? "tone-bad" : ""}>
            {recap.gross > 0 ? "+" : ""}
            {money(recap.gross)}
          </b>
          .
        </>
      ) : null}
    </p>
  );
}
