import { useEffect, useState } from "react";
import { usePrevious } from "../motion";
import { api, type JournalEntry } from "../api";
import { ClosureChart } from "../components/ClosureChart";
import { DailyResults } from "../components/DailyResults";
import { PairPerformance } from "../components/PairPerformance";
import { ResultTape } from "../components/ResultTape";
import { RiskBudgetCard } from "../components/RiskBudget";
import { SessionClock } from "../components/SessionClock";
import { RiskGuard } from "../components/RiskGuard";
import { AutoPresetStrip } from "../components/AutoPresetStrip";
import { BacktestCard } from "../components/BacktestCard";
import { BrainPanel } from "../components/BrainPanel";
import { StrategyCompareCard } from "../components/StrategyCompare";
import { SystemAlertsCard } from "../components/SystemAlerts";
import { PositionSizer } from "../components/PositionSizer";

import { RiskDrawdownCard } from "../components/RiskDrawdown";
import { DispatchButton } from "../components/Controls";
import { useClock } from "../components/Sparkline";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { plainReason, unblockHint } from "../reasons";
import { idleReason } from "../idle";
import { useUiMode } from "../mode";
import { useStore } from "../store";
import {
  formatDateTime,
  formatValue,
  marketFreshness,
  sessionWindow,
  sideLabel,
  toFinite,
} from "../utils";
import { downloadDailyReport, localDay, sessionDay } from "../dailyReport";
import { downloadSessionReport } from "../sessionReport";
import { dailyLossLimitOf } from "../riskGuard";

type Trade = Record<string, unknown>;

const EXIT_WORD: Record<string, string> = {
  stop: "the stop went off",
  target: "reached the target",
  manual: "closed manually",
  session_close: "closed at the end of the day",
  time_stop: "closed by the time stop",
  opposite: "closed on the opposite signal",
  cancel: "cancelled",
};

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
export function SimpleDashboard() {
  const { snapshot, error, connection, lastUpdate, refresh } = useStore();
  const { setMode } = useUiMode();
  const [trades, setTrades] = useState<Trade[]>([]);
  const [tradesLoaded, setTradesLoaded] = useState(false);
  const [tradesError, setTradesError] = useState(false);
  const [tradesReload, setTradesReload] = useState(0);
  const [journal, setJournal] = useState<Record<string, JournalEntry>>({});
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
      .trades({ limit: 200 })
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

  if (!snapshot) {
    // A broken link used to show the skeleton forever. Say what failed, give
    // the reader one action, and keep the promise clear: no order is placed.
    if (error || connection === "closed") {
      return (
        <div className="page simple">
          <section className="card simple-start-error" role="alert" data-start-error>
            <span className="simple-label">Start</span>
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
  // The engine counts a UTC session, which can start yesterday on a local
  // clock. The report names the session and takes its day from the start.
  const hours = sessionWindow(session.open_ts, session.close_ts);
  const reportDay = sessionDay(session.open_ts) ?? localDay();
  const reportSession = hours ? { label: session.label, ...hours } : null;

  // A bot "working" with a stopped feed is not working: the freshness of
  // The last candle is said next to the holder, not hidden in the console.
  const fresh = marketFreshness(snapshot.data.last_bar_ts, now.getTime());
  // Offline means offline: a cached "running" snapshot is not a live engine.
  const offline = connection !== "open";
  const live = status === "running" && fresh.tone === "live" && !offline;
  const lastBarLabel = snapshot.data.last_bar_ts
    ? new Date(snapshot.data.last_bar_ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : "without candle";
  const blocked = Boolean(risk.blocked || risk.block_reason);
  // "Blocked" by having an open position is not waiting: it is managing it.
  // With the stop and target set, the bot continues working on that sale.
  const managing = status === "running" && Boolean(position) && risk.block_reason === "position_open";
  const state = status === "running" ? (blocked && !managing ? "waiting" : "working") : status;
  // "Working" with the feed stopped is a white lie: without new candles
  // There is no possible decision, and the operator deserves to know it in the headline.
  const blind = status === "running" && (fresh.tone === "stale" || fresh.tone === "none");

  const headline = offline
    ? "ezur is offline"
    : blind
    ? "ezur cannot see the market"
    : state === "working"
      ? "ezur is working alone"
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
        : "It looks for an entry and enters on its own when it finds one."
      : state === "waiting"
        ? "New trades are blocked right now. The reason is below, in plain words."
        : state === "paused"
          ? "The bot is paused. It does not read the market. Press Resume to continue."
          : "The bot is stopped. Press Resume to let it trade on paper again.";

  const reasonContext = {
    lossStreakCooldownMin: risk.limits.loss_streak_cooldown_min ?? 0,
  };
  // The server already discards an "open position" that the snapshot itself
  // denies; here only the motive is translated into words. Managing the
  // open position there is nothing to explain that the headline does not say.
  const reason = risk.block_reason && !managing ? plainReason(risk.block_reason, reasonContext) : null;
  const idle = idleReason(snapshot, now.getTime());
  const unlock = risk.block_reason && !managing ? unblockHint(risk.block_reason, reasonContext) : null;
  const initialCapital = risk.limits.initial_capital ?? null;
  // The wall comes from the initial capital (what the engine does); the equity of
  // day is only the last backup if the snapshot does not include either of the two.
  // Without either figure there is no wall to show: 3% factory
  // It would be a policy that no one has configured.
  const dailyLossLimit = dailyLossLimitOf(risk.limits, risk.equity, risk.daily_pnl, initialCapital);
  const lossText = dailyLossText(dailyLossLimit, risk.limits.soft_brake_at, risk.daily_pnl);
  // A green day does not erase a red month: it is said how long it has been since the start
  // against the capital with which it started, not against today's equity.
  const sinceStart =
    initialCapital && initialCapital > 0 ? risk.equity - initialCapital : null;
  const sinceStartPct =
    sinceStart !== null && initialCapital ? (sinceStart / initialCapital) * 100 : null;
  return (
    <div className="page simple">
      <section
        className={`simple-hero state-${offline ? "stopped" : blind ? "waiting" : state}`}
        data-simple-hero
        data-live={live ? "true" : "false"}
      >
        <span className="simple-led" aria-hidden="true" />
        <div className="hero-copy">
          <span className="simple-kicker">Paper · {session.label}</span>
          <span
            className={`fresh-chip fresh-${fresh.tone}`}
            title="Age of the last candle received from the market"
            data-freshness={fresh.tone}
          >
            {fresh.label}
          </span>
          <h2>{headline}</h2>
          <p>{explanation}</p>
          {reason ? <p className="simple-reason">{reason}</p> : null}
          {unlock ? <p className="simple-unlock">{unlock}</p> : null}
          <div className="simple-hint" data-hero-hint>
            {primarySymbol ?? "—"} · {price !== null ? <LivePrice price={price} /> : "no price yet"}
            {dayChange ? (
              <>
                {" "}·{" "}
                <span
                  className={`day-change ${primaryQuote && primaryQuote.change_pct && primaryQuote.change_pct > 0 ? "tone-good" : primaryQuote && primaryQuote.change_pct && primaryQuote.change_pct < 0 ? "tone-bad" : "muted"}`}
                  data-day-change
                >
                  {dayChange}
                </span>
              </>
            ) : null}{" "}
            · last candle {lastBarLabel}
          </div>
          {state === "working" && !blind ? (
            <p className="simple-hint" data-next-step>
              <b>Next operation:</b> {nextStep}
            </p>
          ) : null}
          {state === "working" && !blind && idle ? (
            <p className="simple-hint" data-idle-reason={idle.code}>
              <b>Idle reason:</b> {idle.text}
            </p>
          ) : null}
          <div className="simple-hero-actions">
            {status === "running" ? null : <DispatchButton action="start" label="Resume" />}
            <DispatchButton action="stop" label="Stop engine" />
          </div>
        </div>
      </section>

      <BrainPanel />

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

      <SystemAlertsCard />

      <RiskDrawdownCard />

      <AutoPresetStrip />

      <BacktestCard />

      <ResultTape trades={trades} loading={!tradesLoaded && !tradesError} />

      <StrategyCompareCard />

      <div className="simple-cards">
        <article className="simple-card primary" data-simple-today>
          <span className="simple-card-index" aria-hidden="true">01</span>
          <span className="simple-label">today</span>
          <strong className={`simple-big ${risk.daily_pnl > 0 ? "tone-good" : risk.daily_pnl < 0 ? "tone-bad" : ""}`}>
            <AnimatedNumber value={risk.daily_pnl} format={(value) => `${value > 0 ? "+" : ""}${money(value)}`} />
          </strong>
          <span className="simple-foot">
            {dailyPercentLabel(dailyPct)} of account money
          </span>
          <span className="simple-hint">{lossText}</span>
        </article>

        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">02</span>
          <span className="simple-label">account balance</span>
          <strong className="simple-big">
            <AnimatedNumber value={risk.equity} format={money} />
          </strong>
          {sinceStart !== null ? (
            <span
              className={`simple-foot ${
                sinceStart > 0 ? "tone-good" : sinceStart < 0 ? "tone-bad" : ""
              }`}
              data-since-start
            >
              Since the start: {sinceStart > 0 ? "+" : ""}
              {money(sinceStart)}
              {sinceStartPct !== null
                ? ` (${sinceStartPct > 0 ? "+" : ""}${Math.round(sinceStartPct)}%)`
                : ""}
            </span>
          ) : null}
          <span className="simple-hint">
            {position
              ? "Only closed operations: the open one does not change this figure yet."
              : ""}
            {closedTodayLabel(risk.daily_trades)}
            {position ? " · 1 open" : ""} ·{" "}
            {price !== null ? <>price now <LivePrice price={price} /></> : "no price yet"}
          </span>
        </article>

        <article className="simple-card">
          <span className="simple-card-index" aria-hidden="true">03</span>
          <span className="simple-label">open position</span>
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
                Entered at {formatValue(position.entry_price, "price")} · stop{""}
                {formatValue(position.stop_price, "price")}
                {position.target_price !== null
                  ? ` · target ${formatValue(position.target_price, "price")}`
                  : ""}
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
          <RiskGuard
            openRisk={risk.open_risk}
            equity={risk.equity}
            configuredPct={risk.limits.risk_per_trade_pct}
            dailyLossLimit={dailyLossLimit}
          />
        </article>
      </div>

      <PositionSizer
        equity={risk.equity}
        riskPct={risk.limits.risk_per_trade_pct ?? null}
        price={price}
        symbol={primarySymbol ?? null}
      />

      <ClosureChart trades={trades} />

      <DailyResults trades={trades} />

      <PairPerformance trades={trades} />

      <section className="card simple-history">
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
          <p className="empty">
            {tradesLoaded ? "No transaction has been closed yet." : "Reading the latest closings…"}
          </p>
        ) : (
          <ul className="simple-list">
            {trades.slice(0, 5).map((trade) => {
              const pnl = toFinite(trade.pnl_net);
              const measured = pnl !== null;
              const side =
                trade.side === null || trade.side === undefined
                  ? "—"
                  : sideLabel(String(trade.side));
              const reason =
                trade.exit_reason === null || trade.exit_reason === undefined || trade.exit_reason === ""
                  ? "—"
                  : EXIT_WORD[String(trade.exit_reason)] ?? String(trade.exit_reason);
              return (
                <li key={String(trade.id ?? `${trade.side}-${trade.closed_ts}-${trade.pnl_net}`)}>
                  <span className="simple-list-side">{side}</span>
                  <span className="simple-list-when">{formatDateTime(String(trade.closed_ts))}</span>
                  <span className="simple-list-why">{reason}</span>
                  <strong
                    className={
                      measured ? (pnl > 0 ? "tone-good" : pnl < 0 ? "tone-bad" : "") : "muted"
                    }
                  >
                    {pnl === null ? "—" : `${pnl > 0 ? "+" : ""}${money(pnl)}`}
                  </strong>
                </li>
              );
            })}
          </ul>
        )}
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
          <span className="muted small">
            Here you only see the result and why it closed. The bot operates on paper when
            you resume.
          </span>
          <span className="maker">made by ezur</span>
        </footer>
      </section>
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
  const shown = db.replace(/\\/g, "/").replace(/^.*\/(ezur\/profiles\/)/, "$1");
  return (
    <span className="muted small" data-db-source title={db}>
      book: {shown}
    </span>
  );
}

export function RecapLine({ recap }: { recap: Recap }) {
  const reason = recap.mainReason ? EXIT_WORD[recap.mainReason] ?? recap.mainReason : null;
  return (
    <p className="simple-recap" data-recap>
      Today: <b>{recap.total}</b> {recap.total === 1 ? "operation" : "operations"} ·{" "}
      {/* A zero in green is read as a profit and a zero in red as a loss. */}
      <b className={recap.wins > 0 ? "tone-good" : undefined}>{recap.wins}</b>{" "}
      {recap.wins === 1 ? "win" : "wins"} ·{" "}
      <b className={recap.losses > 0 ? "tone-bad" : undefined}>{recap.losses}</b>{" "}
      {recap.losses === 1 ? "loss" : "losses"}.
      {recap.unmeasured > 0 ? (
        <>
          {""}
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
          {""}
          Fees took <b className="tone-cost">{money(recap.fees)}</b>; without them the day
          would be{" "}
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