import type { GoalInfo, PaperGoalInfo, RHistogramBucket } from "./types";

/**
 * The paper forward test: 40 closed paper trades with a profit factor above
 * 1.335. The server sends the same block in the snapshot; this copy keeps the
 * card working with an older server or a test snapshot.
 */
export const DEFAULT_PAPER_GOAL: PaperGoalInfo = {
  start: "2026-12-23T00:00:00+00:00",
  target_trades: 40,
  target_pf: 1.335,
  trades: 0,
  wins: 0,
  losses: 0,
  flat: 0,
  gross_profit: 0,
  gross_loss: 0,
  profit_factor: null,
  has_losses: false,
  has_wins: false,
  win_rate: 0,
  avg_r: 0,
  avg_win: 0,
  avg_loss: 0,
  payoff_ratio: null,
  breakeven_win_rate: null,
  beats_breakeven: null,
  expectancy: 0,
  net: 0,
  max_drawdown: 0,
  max_drawdown_days: 0,
  drawdown_days: 0,
  longest_loss_streak: 0,
  longest_loss_streak_pnl: 0,
  longest_win_streak: 0,
  longest_win_streak_pnl: 0,
  recovery_factor: null,
  r_histogram: [],
  pf_without_best: null,
  pf_without_top3: null,
  net_without_best: 0,
  net_without_top3: 0,
  cumulative_pf: [],
  r_std: null,
  t_stat: null,
  t_trades_needed: null,
  trades_per_day: null,
  eta_days: null,
  eta_date: null,
  avg_hold_hours: null,
  avg_win_hold_hours: null,
  avg_loss_hold_hours: null,
  days: 0,
  trades_to_go: 40,
  progress_pct: 0,
  on_track: false,
  reached: false,
  status: "empty",
};

export interface PaperGoalProgress {
  /** Bar width, 0 to 100. */
  pct: number;
  /** Trades still needed to close the test; 0 once 40 are done. */
  tradesToGo: number;
  done: boolean;
}

export function paperGoalProgress(goal: PaperGoalInfo): PaperGoalProgress {
  const target =
    Number.isFinite(goal.target_trades) && goal.target_trades > 0 ? goal.target_trades : 0;
  const trades = Number.isFinite(goal.trades) ? Math.max(0, goal.trades) : 0;
  const pct = target > 0 ? Math.max(0, Math.min(100, (trades / target) * 100)) : 0;
  return { pct, tradesToGo: Math.max(0, target - trades), done: target > 0 && trades >= target };
}

export type PaperGoalStatusKey = "empty" | "on_track" | "below" | "passed";

export function paperGoalStatus(goal: PaperGoalInfo): { key: PaperGoalStatusKey; word: string } {
  if (goal.reached || goal.status === "passed") return { key: "passed", word: "Passed" };
  if (goal.status === "empty" || goal.trades <= 0) return { key: "empty", word: "Just started" };
  if (goal.on_track || goal.status === "on_track") return { key: "on_track", word: "On track" };
  return { key: "below", word: "Below target" };
}

export function paperGoalPfLabel(goal: PaperGoalInfo): string {
  if (goal.profit_factor !== null && Number.isFinite(goal.profit_factor)) {
    return goal.profit_factor.toFixed(2);
  }
  if (goal.has_wins) return "no losses yet";
  return "—";
}

export function paperGoalStartDate(goal: PaperGoalInfo): string {
  const parsed = Date.parse(goal.start ?? "");
  if (!Number.isFinite(parsed)) return "2026-12-23";
  return new Date(parsed).toISOString().slice(0, 10);
}

export function paperGoalCount(goal: PaperGoalInfo): string {
  const target = goal.target_trades;
  const trades = Math.max(0, goal.trades);
  return trades > target ? `${trades} trades closed` : `${trades} of ${target} trades`;
}

export function paperGoalLine(goal: PaperGoalInfo): string {
  const status = paperGoalStatus(goal);
  const target = goal.target_pf;
  const pf = paperGoalPfLabel(goal);
  const left = paperGoalProgress(goal).tradesToGo;
  const leftWord = left === 1 ? "trade" : "trades";
  if (status.key === "passed") {
    return `Goal reached: ${goal.trades} trades closed and profit factor ${pf} is above ${target}.`;
  }
  if (status.key === "empty") {
    return `No trades closed since ${paperGoalStartDate(goal)} yet. The test needs ${goal.target_trades} closed trades.`;
  }
  if (status.key === "on_track") {
    const head =
      goal.profit_factor === null
        ? "On track: no losses yet."
        : `On track: profit factor ${pf} is above ${target}.`;
    return `${head} ${left} more ${leftWord} to close the test.`;
  }
  const head =
    goal.profit_factor === null
      ? "Below target: no winning trade yet."
      : `Below target: profit factor ${pf} is under ${target}.`;
  if (left === 0) {
    return `${head} ${goal.trades} trades closed; the test is not passed.`;
  }
  return `${head} ${left} ${leftWord} left to turn it around.`;
}

export function paperGoalRule(goal: PaperGoalInfo): string {
  return `The test passes when ${goal.target_trades} trades close and the profit factor is above ${goal.target_pf}.`;
}

export function paperGoalHint(goal: PaperGoalInfo, nowMs?: number): string {
  const left = paperGoalProgress(goal).tradesToGo;
  const tail = left > 0 ? `${left} ${left === 1 ? "trade" : "trades"} to go` : "All trades closed";
  const startMs = Date.parse(goal.start ?? "");
  let started = paperGoalStartDate(goal);
  if (typeof nowMs === "number" && Number.isFinite(nowMs) && Number.isFinite(startMs)) {
    const days = Math.floor((nowMs - startMs) / 86_400_000);
    if (days >= 1) started = `${started} (${days} ${days === 1 ? "day" : "days"} ago)`;
    else if (days === 0) started = `${started} (today)`;
  }
  return `Started ${started}, ${tail}. Paper money only. No real order is placed.`;
}

/** How long the test usually takes, from the 7-year backtest pace (922 trades in 7 years). */
export function paperGoalPaceExpectation(goal: PaperGoalInfo): string | null {
  if (goal.trades > 0 || goal.reached) return null;
  const target = Math.max(1, goal.target_trades);
  const weeks = Math.ceil(target / 2.5);
  const months = Math.max(1, Math.round(weeks / 4.33));
  return `The backtest averages about 2.5 trades a week, so ${target} trades take about ${months} months.`;
}

/**
 * The UTC date the test is expected to close, as a short word ("Apr 14, 2027").
 * With trades it uses the pace so far; with no trades yet it uses the 7-year
 * backtest pace (2.5 trades a week). Null once the test is full.
 */
export function paperGoalExpectedClose(goal: PaperGoalInfo, nowMs: number): string | null {
  if (goal.reached || goal.status === "passed") return null;
  const target = Math.max(1, Math.round(goal.target_trades));
  const trades = Math.max(0, goal.trades);
  const toGo = Math.max(0, target - trades);
  if (toGo <= 0) return null;
  const todayKey = new Date(nowMs).toISOString().slice(0, 10);
  let etaKey: string | null = null;
  if (trades > 0) {
    const pace =
      typeof goal.trades_per_day === "number" &&
      Number.isFinite(goal.trades_per_day) &&
      goal.trades_per_day > 0
        ? goal.trades_per_day
        : null;
    if (pace !== null) {
      const etaDays =
        typeof goal.eta_days === "number" && Number.isFinite(goal.eta_days) && goal.eta_days >= 0
          ? goal.eta_days
          : toGo / pace;
      etaKey =
        typeof goal.eta_date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(goal.eta_date)
          ? goal.eta_date
          : new Date(nowMs + etaDays * 86_400_000).toISOString().slice(0, 10);
    }
  }
  if (etaKey === null) {
    const startMs = Date.parse(goal.start);
    const base = Number.isFinite(startMs) ? startMs : nowMs;
    const days = Math.ceil((toGo / 2.5) * 7);
    etaKey = new Date(base + days * 86_400_000).toISOString().slice(0, 10);
  }
  return etaWord(etaKey, todayKey, nowMs);
}

/** When the paper test is expected to close, in one sentence. */
export function paperGoalCloseExpectation(goal: PaperGoalInfo, nowMs: number): string | null {
  const word = paperGoalExpectedClose(goal, nowMs);
  if (word === null) return null;
  const paceWord =
    goal.trades > 0 ? "At this pace" : "At the backtest pace (about 2.5 trades a week)";
  return word === "today"
    ? `${paceWord}, the test closes today.`
    : `${paceWord}, the test closes around ${word}.`;
}

/** One line with the four numbers the home asks for: trades of 40, PF, left and the close date. */
export function paperGoalSummaryLine(goal: PaperGoalInfo, nowMs: number): string {
  const target = Math.max(1, Math.round(goal.target_trades));
  const trades = Math.max(0, goal.trades);
  const left = Math.max(0, target - trades);
  const parts = [`${Math.min(trades, target)} of ${target} trades`, `PF ${paperGoalPfLabel(goal)}`];
  if (goal.reached || goal.status === "passed") {
    parts.push("test passed");
  } else if (left > 0) {
    parts.push(`${left} ${left === 1 ? "trade" : "trades"} to go`);
  }
  const close = paperGoalExpectedClose(goal, nowMs);
  if (close) parts.push(close === "today" ? "expected to close today" : `expected to close around ${close}`);
  return parts.join(" · ");
}

/** Closes made before the paper test started do not count for the test. */
export function paperGoalOldCloses(
  trades: Array<Record<string, unknown>>,
  goal: PaperGoalInfo,
): number {
  const startMs = Date.parse(goal.start ?? "");
  if (!Number.isFinite(startMs)) return 0;
  let count = 0;
  for (const trade of trades) {
    const ts = Date.parse(String(trade.closed_ts ?? ""));
    if (Number.isFinite(ts) && ts < startMs) count += 1;
  }
  return count;
}

export function paperGoalOldClosesNote(
  trades: Array<Record<string, unknown>>,
  goal: PaperGoalInfo,
): string | null {
  const old = paperGoalOldCloses(trades, goal);
  if (old <= 0) return null;
  const word = old === 1 ? "close is" : "closes are";
  return `${old} ${word} from before the paper test started (${paperGoalStartDate(goal)}). The test counts only closes after that date.`;
}

function money2(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  return Math.abs(safe).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function signedMoney2(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  const sign = safe > 0 ? "+" : safe < 0 ? "-" : "";
  return `${sign}${money2(safe)}`;
}

function signedR(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  return `${safe > 0 ? "+" : ""}${safe.toFixed(2)} R`;
}

/** Average win, average loss and payoff at this point of the test. */
export function paperGoalEdgeLine(goal: PaperGoalInfo): string {
  if (goal.trades <= 0) return "No trades yet.";
  const parts: string[] = [];
  if (goal.has_wins) parts.push(`Average win +${money2(goal.avg_win)}`);
  if (goal.has_losses) parts.push(`Average loss -${money2(goal.avg_loss)}`);
  if (goal.payoff_ratio !== null && Number.isFinite(goal.payoff_ratio)) {
    parts.push(`Payoff ${goal.payoff_ratio.toFixed(2)}`);
  }
  if (parts.length === 0) return "All trades were flat.";
  return parts.join(", ");
}

export function paperGoalBreakevenTone(goal: PaperGoalInfo): "good" | "bad" | "none" {
  if (goal.beats_breakeven === true) return "good";
  if (goal.beats_breakeven === false) return "bad";
  return "none";
}

/** The win rate that breaks even at this average win and loss, next to the real one. */
export function paperGoalBreakevenLine(goal: PaperGoalInfo): string {
  if (goal.trades <= 0) return "No trades yet.";
  if (
    goal.breakeven_win_rate === null ||
    !Number.isFinite(goal.breakeven_win_rate) ||
    goal.beats_breakeven === null
  ) {
    if (goal.has_wins) return "No losing trade yet, so the win rate is above breakeven.";
    return "No winning trade yet, so the breakeven win rate is not set.";
  }
  const need = Math.round(goal.breakeven_win_rate * 100);
  const have = Math.round(goal.win_rate * 100);
  const side = goal.beats_breakeven ? "above breakeven" : "below breakeven";
  return `Breakeven win rate ${need}%. The test wins ${have}%, ${side}.`;
}

/** What one closed trade made on average, in money and in R. */
export function paperGoalExpectancyLine(goal: PaperGoalInfo): string {
  if (goal.trades <= 0) return "No trades yet.";
  const value = Number.isFinite(goal.expectancy) ? goal.expectancy : 0;
  if (value > 0) return `Each trade made ${signedMoney2(value)} on average (${signedR(goal.avg_r)}).`;
  if (value < 0) return `Each trade lost ${money2(value)} on average (${signedR(goal.avg_r)}).`;
  return `Each trade broke even on average (${signedR(goal.avg_r)}).`;
}

export function formatHoldHours(hours: number): string {
  if (!Number.isFinite(hours) || hours <= 0) return "0m";
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))}m`;
  if (hours < 48) return `${Math.round(hours)}h`;
  return `${(hours / 24).toFixed(1)} days`;
}

/** How long winners and losers stay in a trade; null when there is no data. */
export function paperGoalHoldLine(goal: PaperGoalInfo): string | null {
  if (goal.trades <= 0) return null;
  const win = goal.avg_win_hold_hours;
  const loss = goal.avg_loss_hold_hours;
  if (win !== null && loss !== null && Number.isFinite(win) && Number.isFinite(loss)) {
    return `Winners stay ${formatHoldHours(win)} in a trade. Losers stay ${formatHoldHours(loss)}.`;
  }
  if (goal.avg_hold_hours !== null && Number.isFinite(goal.avg_hold_hours)) {
    return `Average time in a trade: ${formatHoldHours(goal.avg_hold_hours)}.`;
  }
  return null;
}

/** How far a number can be from the old test and still count as the same. */
export const PAPER_TEST_BAND_PCT = 20;

/** The guides say 30 closed trades before win rate and profit factor mean something. */
export const PAPER_TEST_ENOUGH_TRADES = 30;

export interface PaperVsTestMetric {
  /** The paper test number, rounded as it is shown. */
  live: number;
  /** The 2020-2026 test number, rounded as it is shown. */
  test: number;
  /** Signed distance from the old test in percent of the old test number. */
  diffPct: number;
  /** True when the distance is inside the 20% band. */
  inside: boolean;
}

export interface PaperVsTest {
  /** False until the paper test has a profit factor (a win and a loss). */
  ready: boolean;
  bandPct: number;
  pf: PaperVsTestMetric | null;
  winRate: PaperVsTestMetric | null;
  tone: "good" | "watch" | "bad" | "none";
  pfLine: string;
  winRateLine: string;
  /** Small-sample warning while the test has fewer than 30 trades. */
  note: string | null;
}

function bandDiff(diffPct: number): string {
  const pct = Math.abs(Math.round(diffPct));
  if (pct === 0) return "the same";
  return `${pct}% ${diffPct > 0 ? "above" : "below"}`;
}

function vsMetric(live: number, test: number, bandPct: number): PaperVsTestMetric {
  const diffPct = test > 0 ? ((live - test) / test) * 100 : 0;
  return { live, test, diffPct, inside: Math.abs(diffPct) <= bandPct };
}

/**
 * The paper forward test against the 2020-2026 test it is meant to repeat.
 * Public guides say paper results should stay within about 20% of the backtest
 * on the size-free numbers: profit factor and win rate. Both lines compare the
 * numbers as they are shown on the card, so the percent matches the reader's
 * own math. Below the band on profit factor is bad; any other miss is a watch.
 */
export function paperVsTest(goal: GoalInfo, paper: PaperGoalInfo): PaperVsTest {
  const bandPct = PAPER_TEST_BAND_PCT;
  const none: PaperVsTest = {
    ready: false,
    bandPct,
    pf: null,
    winRate: null,
    tone: "none",
    pfLine: "",
    winRateLine: "",
    note: null,
  };
  const pfRaw = paper.profit_factor;
  const testPfRaw = goal.profit_factor;
  const testWinRaw = goal.win_rate;
  if (
    paper.trades <= 0 ||
    pfRaw === null ||
    !Number.isFinite(pfRaw) ||
    !Number.isFinite(testPfRaw) ||
    testPfRaw <= 0 ||
    !Number.isFinite(testWinRaw) ||
    testWinRaw <= 0
  ) {
    return none;
  }
  const pf = vsMetric(Math.round(pfRaw * 100) / 100, Math.round(testPfRaw * 100) / 100, bandPct);
  const liveWinPct = Math.round(paper.win_rate * 100);
  const testWinPct = Math.round(testWinRaw * 100);
  const winRate = vsMetric(liveWinPct, testWinPct, bandPct);
  const pfLine = `Profit factor ${pf.live.toFixed(2)} vs ${pf.test.toFixed(2)} in the test: ${bandDiff(pf.diffPct)}, ${pf.inside ? "inside" : "outside"} the ${bandPct}% band.`;
  const winRateLine = `Win rate ${winRate.live}% vs ${winRate.test}% in the test: ${bandDiff(winRate.diffPct)}, ${winRate.inside ? "inside" : "outside"} the ${bandPct}% band.`;
  const tone: PaperVsTest["tone"] =
    !pf.inside && pf.diffPct < 0 ? "bad" : !pf.inside || !winRate.inside ? "watch" : "good";
  const note =
    paper.trades < PAPER_TEST_ENOUGH_TRADES
      ? `Only ${paper.trades} ${paper.trades === 1 ? "trade" : "trades"} so far: the band is a guide, not a verdict.`
      : null;
  return { ready: true, bandPct, pf, winRate, tone, pfLine, winRateLine, note };
}

/**
 * The deepest fall and how long the money stayed under its best day. Null
 * without closed trades; the duration part is left out when the server does
 * not send it.
 */
export function paperGoalDrawdownLine(goal: PaperGoalInfo): string | null {
  if (goal.trades <= 0) return null;
  const depth = Number.isFinite(goal.max_drawdown) ? Math.max(0, goal.max_drawdown) : 0;
  if (depth <= 0) return "No drawdown yet: the money is at its best day.";
  const parts = [`Deepest fall ${money2(depth)}.`];
  const maxDays = goal.max_drawdown_days;
  if (maxDays !== undefined && maxDays !== null && Number.isFinite(maxDays) && maxDays > 0) {
    parts.push(
      `Money stayed under its best day for ${formatHoldHours(maxDays * 24)} at the longest.`,
    );
    const nowDays = goal.drawdown_days;
    if (
      nowDays !== undefined &&
      nowDays !== null &&
      Number.isFinite(nowDays) &&
      nowDays > 0 &&
      nowDays < maxDays - 0.01
    ) {
      parts.push(`Right now it is ${formatHoldHours(nowDays * 24)} under its best day.`);
    }
  }
  return parts.join(" ");
}

function streakWord(count: number): string {
  return count === 1 ? "trade" : "trades";
}

/**
 * The longest losing and winning runs in the paper test, with the money of
 * each run. A flat trade breaks both runs. Null without closed trades.
 */
export function paperGoalStreaksLine(goal: PaperGoalInfo): string | null {
  if (goal.trades <= 0) return null;
  const lossCount = Number.isFinite(goal.longest_loss_streak)
    ? Math.max(0, Math.round(goal.longest_loss_streak))
    : 0;
  const winCount = Number.isFinite(goal.longest_win_streak)
    ? Math.max(0, Math.round(goal.longest_win_streak))
    : 0;
  const lossPnl = Number.isFinite(goal.longest_loss_streak_pnl) ? goal.longest_loss_streak_pnl : 0;
  const winPnl = Number.isFinite(goal.longest_win_streak_pnl) ? goal.longest_win_streak_pnl : 0;
  const lossPart =
    lossCount > 0
      ? `Longest losing streak: ${lossCount} ${streakWord(lossCount)} in a row (${signedMoney2(lossPnl)}).`
      : "No losing streak yet.";
  const winPart =
    winCount > 0
      ? `Longest winning streak: ${winCount} ${streakWord(winCount)} in a row (${signedMoney2(winPnl)}).`
      : "No winning streak yet.";
  return `${lossPart} ${winPart}`;
}

/**
 * Net money divided by the deepest fall. Null without closed trades; when the
 * money never fell there is nothing to divide by and the line says so.
 */
export function paperGoalRecoveryLine(goal: PaperGoalInfo): string | null {
  if (goal.trades <= 0) return null;
  const depth = Number.isFinite(goal.max_drawdown) ? Math.max(0, goal.max_drawdown) : 0;
  const raw = goal.recovery_factor;
  const factor =
    raw !== undefined && raw !== null && Number.isFinite(raw)
      ? raw
      : depth > 0 && Number.isFinite(goal.net)
        ? goal.net / depth
        : null;
  if (factor === null) return "Recovery factor: no fall yet, so there is nothing to divide by.";
  return `Recovery factor ${factor.toFixed(2)}: net money divided by the deepest fall.`;
}

const MONTH_SHORT = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

function etaWord(etaKey: string, todayKey: string, nowMs: number): string {
  if (etaKey <= todayKey) return "today";
  const [yearText, monthText, dayText] = etaKey.split("-");
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  if (!Number.isInteger(year) || !Number.isInteger(month) || !Number.isInteger(day)) return etaKey;
  const word = `${MONTH_SHORT[month - 1] ?? monthText} ${day}`;
  return year === new Date(nowMs).getUTCFullYear() ? word : `${word}, ${year}`;
}

/**
 * How fast the paper test is filling and when it should close at this pace.
 * Null without trades, without a start, or once the test is full. The pace is
 * a projection from a small sample, not a promise.
 */
export function paperGoalPaceLine(goal: PaperGoalInfo, nowMs: number): string | null {
  if (goal.trades <= 0) return null;
  const toGo = Number.isFinite(goal.trades_to_go) ? Math.max(0, Math.round(goal.trades_to_go)) : 0;
  if (toGo <= 0) return null;
  const startMs = Date.parse(goal.start);
  if (!Number.isFinite(startMs) || nowMs <= startMs) return null;
  const elapsedHours = (nowMs - startMs) / 3_600_000;
  const elapsedDays = elapsedHours / 24;
  const pace =
    typeof goal.trades_per_day === "number" &&
    Number.isFinite(goal.trades_per_day) &&
    goal.trades_per_day > 0
      ? goal.trades_per_day
      : goal.trades / elapsedDays;
  if (!(pace > 0)) return null;
  const etaDays =
    typeof goal.eta_days === "number" && Number.isFinite(goal.eta_days) && goal.eta_days >= 0
      ? goal.eta_days
      : toGo / pace;
  const todayKey = new Date(nowMs).toISOString().slice(0, 10);
  const etaKey =
    typeof goal.eta_date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(goal.eta_date)
      ? goal.eta_date
      : new Date(nowMs + etaDays * 86_400_000).toISOString().slice(0, 10);
  const word = etaWord(etaKey, todayKey, nowMs);
  const target =
    Number.isFinite(goal.target_trades) && goal.target_trades > 0
      ? Math.round(goal.target_trades)
      : 40;
  const hours = Math.max(1, Math.round(elapsedHours));
  const elapsedWord =
    elapsedHours < 1
      ? "the first hour"
      : elapsedHours < 48
        ? `${hours} ${hours === 1 ? "hour" : "hours"}`
        : `${Math.round(elapsedDays)} ${Math.round(elapsedDays) === 1 ? "day" : "days"}`;
  const closePart =
    word === "today" ? `${target} trades close today.` : `${target} trades close around ${word}.`;
  return `${goal.trades} ${goal.trades === 1 ? "trade" : "trades"} in ${elapsedWord}. At this pace, ${closePart}`;
}

/**
 * Profit dependence: what the profit factor would be without the best trade
 * and without the 3 best trades. Under 1.00 means the best trades carry the
 * test. Null without a winning and a losing trade, or under two trades.
 */
export function paperGoalDependenceLine(goal: PaperGoalInfo): string | null {
  if (goal.trades < 2) return null;
  const pf = goal.profit_factor;
  if (pf === null || pf === undefined || !Number.isFinite(pf) || pf <= 0) return null;
  const best = goal.pf_without_best;
  if (best === null || best === undefined || !Number.isFinite(best)) return null;
  const parts = [
    `Without the best trade, profit factor would be ${best.toFixed(2)} (now ${pf.toFixed(2)}).`,
  ];
  const top3 = goal.pf_without_top3;
  const hasTop3 = goal.trades > 3 && top3 !== null && top3 !== undefined && Number.isFinite(top3);
  if (hasTop3) parts.push(`Without the 3 best trades, ${(top3 as number).toFixed(2)}.`);
  if (best < 1) parts.push("One trade carries the test.");
  else if (hasTop3 && (top3 as number) < 1) parts.push("A few big trades carry the test.");
  return parts.join(" ");
}

/**
 * Is the edge real yet? The t-statistic of the average trade in R: the
 * average divided by its standard error. Around 2.0 or more is the usual
 * line; under it, luck can still explain the result. Null under two trades
 * or without a spread.
 */
export function paperGoalEdgeTLine(goal: PaperGoalInfo): string | null {
  if (goal.trades < 2) return null;
  const avg = goal.avg_r;
  if (avg === undefined || avg === null || !Number.isFinite(avg)) return null;
  const t = goal.t_stat;
  if (t === undefined || t === null || !Number.isFinite(t)) return null;
  const avgText = `${avg > 0 ? "+" : ""}${avg.toFixed(2)}R`;
  const head = `The average trade is ${avgText}. With ${goal.trades} ${goal.trades === 1 ? "trade" : "trades"} the t-statistic is ${t.toFixed(2)}:`;
  if (t >= 2) return `${head} above the usual 2.0 line, so the edge is likely real.`;
  if (avg <= 0) return `${head} the test is not in profit yet.`;
  const needed = goal.t_trades_needed;
  if (needed !== undefined && needed !== null && Number.isFinite(needed) && needed > 0) {
    if (needed >= 1000) {
      return `${head} not enough to say the edge is real yet (2.0 is the usual line). At this spread it would take many more trades to reach it.`;
    }
    return `${head} not enough to say the edge is real yet (2.0 is the usual line). At this spread, about ${Math.round(needed)} trades are needed to reach it.`;
  }
  return `${head} not enough to say the edge is real yet (2.0 is the usual line).`;
}

export interface PfCurveGeometry {
  /** SVG path of the profit factor line in a `width` x `height` box. */
  d: string;
  /** Closed area between the line and the bottom edge. */
  area: string;
  /** Y of the 1.00 break-even line. */
  oneY: number;
  /** Y of the target line. */
  targetY: number;
  lastX: number;
  lastY: number;
  /** Profit factor after the last trade. */
  lastPf: number;
  /** Highest profit factor in the curve. */
  maxPf: number;
  /** Trades drawn (points with a profit factor). */
  points: number;
}

/**
 * Profit factor after each trade, mapped onto a small SVG box. Points before
 * the first loss have no profit factor and stay out; fewer than two points
 * returns null. The top of the box is the highest factor or the target plus a
 * half, whichever is higher, so the target line always sits inside the box.
 */
export function paperGoalPfCurve(
  goal: PaperGoalInfo,
  width = 640,
  height = 56,
  pad = 6,
): PfCurveGeometry | null {
  const rows = (goal.cumulative_pf ?? []).filter(
    (row) => row && typeof row.pf === "number" && Number.isFinite(row.pf),
  );
  if (rows.length < 2) return null;
  const w = Math.max(20, width);
  const h = Math.max(20, height);
  const p = Math.max(0, Math.min(pad, h / 2 - 1));
  const values = rows.map((row) => row.pf as number);
  const target = Number.isFinite(goal.target_pf) && goal.target_pf > 0 ? goal.target_pf : 1.335;
  const top = Math.max(target + 0.5, ...values);
  const inner = h - p * 2;
  const xOf = (index: number) => (index / (rows.length - 1)) * w;
  const yOf = (value: number) => p + ((top - value) / top) * inner;
  const xy = values.map((value, index) => [xOf(index), yOf(value)] as const);
  const d = xy
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");
  const bottom = h.toFixed(1);
  const area = `${d} L${w.toFixed(1)} ${bottom} L0 ${bottom} Z`;
  return {
    d,
    area,
    oneY: yOf(1),
    targetY: yOf(target),
    lastX: xy[xy.length - 1][0],
    lastY: xy[xy.length - 1][1],
    lastPf: values[values.length - 1],
    maxPf: Math.max(...values),
    points: rows.length,
  };
}

/** Plain note under the profit factor strip: what the two dashed lines mean. */
export function paperGoalPfCurveNote(goal: PaperGoalInfo): string {
  const target = Number.isFinite(goal.target_pf) && goal.target_pf > 0 ? goal.target_pf : 1.335;
  return `Dashed lines: 1.00 break-even and ${target} target.`;
}

export const R_BUCKET_ORDER = ["under_-1", "m1_to_0", "0_to_1", "1_to_2", "over_2"];
export const R_BUCKET_LABELS: Record<string, string> = {
  "under_-1": "under -1R",
  m1_to_0: "-1R to 0",
  "0_to_1": "0 to 1R",
  "1_to_2": "1R to 2R",
  over_2: "over 2R",
};

/**
 * The shape of the paper test in R: five buckets in order, with the number of
 * trades in each. Empty when the server sends no histogram or no trade has a
 * usable R.
 */
export function paperGoalRHistogram(goal: PaperGoalInfo): RHistogramBucket[] {
  const raw = goal.r_histogram;
  if (!Array.isArray(raw) || raw.length === 0) return [];
  const byKey = new Map<string, RHistogramBucket>();
  for (const bucket of raw) {
    if (!bucket || typeof bucket !== "object") continue;
    const key = String(bucket.key ?? "");
    if (!key) continue;
    const count = Number(bucket.count);
    byKey.set(key, {
      key,
      label: String(bucket.label ?? R_BUCKET_LABELS[key] ?? key),
      count: Number.isFinite(count) ? Math.max(0, Math.round(count)) : 0,
    });
  }
  const ordered = R_BUCKET_ORDER.map((key) => {
    const found = byKey.get(key);
    return {
      key,
      label: found?.label ?? R_BUCKET_LABELS[key],
      count: found?.count ?? 0,
    };
  });
  return ordered.some((bucket) => bucket.count > 0) ? ordered : [];
}

export interface PaperGoalPath {
  /** Trades still needed to reach the target count. */
  remaining: number;
  /** Wins needed among the trades left to reach the target profit factor. */
  winsNeeded: number;
  /** Share of the trades left that must win, 0 to 1. */
  shareNeeded: number;
  /** True when the test stays above the target even if every trade left loses. */
  safe: boolean;
  /** True when even winning every trade left is not enough. */
  impossible: boolean;
}

/**
 * What the trades left need to pass the paper test, at the current average
 * win and average loss. Null when there is nothing to project: no trades yet,
 * the test is done, or there is no win or no loss to average.
 */
export function paperGoalPath(goal: PaperGoalInfo): PaperGoalPath | null {
  const targetTrades = Math.round(goal.target_trades);
  const targetPf = goal.target_pf;
  if (!Number.isFinite(targetTrades) || targetTrades <= 0) return null;
  if (!Number.isFinite(targetPf) || targetPf <= 0) return null;
  if (!Number.isFinite(goal.trades) || goal.trades <= 0) return null;
  if (goal.trades >= targetTrades) return null;
  if (goal.reached || goal.status === "passed") return null;
  if (!goal.has_wins || !goal.has_losses) return null;
  const avgWin = goal.avg_win;
  const avgLoss = goal.avg_loss;
  if (!Number.isFinite(avgWin) || avgWin <= 0) return null;
  if (!Number.isFinite(avgLoss) || avgLoss <= 0) return null;
  const remaining = targetTrades - goal.trades;
  const grossProfit = Number.isFinite(goal.gross_profit) ? goal.gross_profit : 0;
  const grossLoss = Number.isFinite(goal.gross_loss) ? goal.gross_loss : 0;
  const ratio =
    (targetPf * (grossLoss + remaining * avgLoss) - grossProfit) / (avgWin + targetPf * avgLoss);
  if (!Number.isFinite(ratio)) return null;
  if (ratio <= 0) {
    return { remaining, winsNeeded: 0, shareNeeded: 0, safe: true, impossible: false };
  }
  const winsNeeded = Math.floor(ratio + 1e-9) + 1;
  if (winsNeeded > remaining) {
    return { remaining, winsNeeded, shareNeeded: 1, safe: false, impossible: true };
  }
  return {
    remaining,
    winsNeeded,
    shareNeeded: winsNeeded / remaining,
    safe: false,
    impossible: false,
  };
}

/** Chance of at least `k` wins in `n` trades when each trade wins with chance `p`. */
export function binomialTail(n: number, k: number, p: number): number {
  const trials = Math.round(n);
  const need = Math.round(k);
  if (!Number.isFinite(trials) || trials <= 0) return 0;
  if (!Number.isFinite(need) || need <= 0) return 1;
  if (need > trials) return 0;
  if (!Number.isFinite(p) || p <= 0) return 0;
  if (p >= 1) return 1;
  const q = 1 - p;
  let prob = Math.pow(q, trials);
  let sum = 0;
  for (let w = 0; w <= trials; w += 1) {
    if (w >= need) sum += prob;
    if (w < trials) prob = (prob * ((trials - w) / (w + 1)) * p) / q;
  }
  return Math.min(1, Math.max(0, sum));
}

/** Plain line: how many wins the trades left need to pass the test. */
export function paperGoalNeedLine(goal: PaperGoalInfo): string | null {
  const path = paperGoalPath(goal);
  if (!path) return null;
  const targetTrades = Math.round(goal.target_trades);
  const targetPf = goal.target_pf;
  const left = `${path.remaining} ${path.remaining === 1 ? "trade" : "trades"}`;
  if (path.safe) {
    return `Even if every trade left loses, the test stays above ${targetPf}.`;
  }
  if (path.impossible) {
    if (path.remaining === 1) {
      return "Even winning the last trade is not enough at this average win and loss: the test needs bigger wins or smaller losses.";
    }
    return `Even winning all ${left} left is not enough at this average win and loss: the test needs bigger wins or smaller losses.`;
  }
  const wins = `${path.winsNeeded} ${path.winsNeeded === 1 ? "win" : "wins"}`;
  const pct = Math.round(path.shareNeeded * 100);
  const rate = Math.round(goal.win_rate * 100);
  const verb = path.remaining === 1 ? "needs" : "need";
  return `To pass at ${targetTrades} trades, the next ${left} ${verb} at least ${wins} at the current average win and loss. That is ${pct}% of the trades left; the test wins ${rate}% now.`;
}

/**
 * Plain line: chance to pass the test if the trades left win at the current
 * win rate. A projection from the trades closed so far, not a promise.
 */
export function paperGoalPassChanceLine(goal: PaperGoalInfo): string | null {
  const path = paperGoalPath(goal);
  if (!path || path.safe || path.impossible) return null;
  const rate = goal.win_rate;
  if (!Number.isFinite(rate) || rate <= 0 || rate >= 1) return null;
  const chance = binomialTail(path.remaining, path.winsNeeded, rate);
  if (!Number.isFinite(chance)) return null;
  let chanceText: string;
  if (chance >= 0.995) chanceText = "over 99%";
  else if (chance <= 0.005) chanceText = "under 1%";
  else chanceText = `about ${Math.round(chance * 100)}%`;
  const targetTrades = Math.round(goal.target_trades);
  const trades = `${goal.trades} ${goal.trades === 1 ? "trade" : "trades"}`;
  return `At the current win rate, the chance to pass at ${targetTrades} trades is ${chanceText} (a projection from ${trades}).`;
}

/** The 2020-2026 test numbers: the bigger sample behind the paper test. */
export interface PaperGoalTestNumbers {
  profit_factor: number;
  win_rate: number;
}

/**
 * Plain line: chance to pass if the trades left match the 2020-2026 test
 * numbers (its win rate and its payoff, at the current average loss). A
 * second projection next to the current win rate one, from a bigger sample.
 */
export function paperGoalTestChanceLine(
  goal: PaperGoalInfo,
  test: PaperGoalTestNumbers | null | undefined,
): string | null {
  if (!test) return null;
  const testPf = test.profit_factor;
  const testWr = test.win_rate;
  if (!Number.isFinite(testPf) || testPf <= 0) return null;
  if (!Number.isFinite(testWr) || testWr <= 0 || testWr >= 1) return null;
  const path = paperGoalPath(goal);
  if (!path) return null;
  const avgLoss = goal.avg_loss;
  if (!Number.isFinite(avgLoss) || avgLoss <= 0) return null;
  const payoff = (testPf * (1 - testWr)) / testWr;
  if (!Number.isFinite(payoff) || payoff <= 0) return null;
  const testWin = payoff * avgLoss;
  const grossProfit = Number.isFinite(goal.gross_profit) ? goal.gross_profit : 0;
  const grossLoss = Number.isFinite(goal.gross_loss) ? goal.gross_loss : 0;
  const targetPf = goal.target_pf;
  const remaining = path.remaining;
  let winsNeeded: number | null = null;
  for (let w = 0; w <= remaining; w += 1) {
    const pf = (grossProfit + w * testWin) / (grossLoss + (remaining - w) * avgLoss);
    if (pf > targetPf) {
      winsNeeded = w;
      break;
    }
  }
  const head = `At the 2020-2026 test numbers (won ${Math.round(testWr * 100)}%, payoff ${payoff.toFixed(2)})`;
  if (winsNeeded === null) {
    return `${head}, even winning every trade left would not be enough.`;
  }
  if (winsNeeded === 0) {
    return `${head}, the test would pass even if every trade left loses.`;
  }
  const chance = binomialTail(remaining, winsNeeded, testWr);
  let chanceText: string;
  if (chance >= 0.995) chanceText = "over 99%";
  else if (chance <= 0.005) chanceText = "under 1%";
  else chanceText = `about ${Math.round(chance * 100)}%`;
  return `${head}, the chance to pass is ${chanceText}.`;
}

/** Short plain-text summary of the paper test, for the copy button. */
export function paperGoalSummaryText(
  goal: PaperGoalInfo,
  test?: PaperGoalTestNumbers | null,
): string {
  const lines = [
    "ezur bot paper test",
    `${paperGoalCount(goal)} · profit factor ${paperGoalPfLabel(goal)} · win rate ${Math.round(goal.win_rate * 100)}%`,
    `Net ${signedMoney2(goal.net)} · average ${signedR(goal.avg_r)}`,
  ];
  const need = paperGoalNeedLine(goal);
  if (need) lines.push(need);
  const chance = paperGoalPassChanceLine(goal);
  if (chance) lines.push(chance);
  const testChance = paperGoalTestChanceLine(goal, test);
  if (testChance) lines.push(testChance);
  lines.push("Paper money only. Not a promise.");
  return lines.join("\n");
}

/** The paper test pace from the 7-year backtest: about 2.5 closed trades a week. */
export const PAPER_TEST_BACKTEST_TRADES_PER_WEEK = 2.5;

/**
 * Days left to reach the trade target: the server's eta_days when there is a
 * pace, else the pace so far, else the 7-year backtest pace (2.5 trades a
 * week). 0 once the test is full.
 */
export function paperGoalEtaDays(goal: PaperGoalInfo, _nowMs?: number): number {
  const target = Math.max(1, Math.round(goal.target_trades));
  const trades = Math.max(0, goal.trades);
  const toGo = Math.max(0, target - trades);
  if (toGo <= 0 || goal.reached || goal.status === "passed") return 0;
  if (typeof goal.eta_days === "number" && Number.isFinite(goal.eta_days) && goal.eta_days >= 0) {
    return Math.round(goal.eta_days);
  }
  if (trades > 0) {
    const pace =
      typeof goal.trades_per_day === "number" &&
      Number.isFinite(goal.trades_per_day) &&
      goal.trades_per_day > 0
        ? goal.trades_per_day
        : null;
    if (pace !== null) return Math.ceil(toGo / pace);
  }
  return Math.ceil((toGo / PAPER_TEST_BACKTEST_TRADES_PER_WEEK) * 7);
}

/** One line: how many days the paper test still needs, and at which pace. */
export function paperGoalEtaLine(goal: PaperGoalInfo, nowMs?: number): string {
  const days = paperGoalEtaDays(goal, nowMs);
  if (days <= 0) return "All trades closed.";
  const word = days === 1 ? "day" : "days";
  const atThisPace =
    goal.trades > 0 &&
    ((typeof goal.eta_days === "number" && Number.isFinite(goal.eta_days)) ||
      (typeof goal.trades_per_day === "number" &&
        Number.isFinite(goal.trades_per_day) &&
        goal.trades_per_day > 0));
  if (atThisPace) return `About ${days} ${word} to go at this pace.`;
  return `About ${days} ${word} to go at the backtest pace (about 2.5 trades a week).`;
}

export interface PaperGoalPfVsTarget {
  /** Profit factor as shown, or null while there is no losing trade. */
  pf: number | null;
  target: number;
  /** Signed distance from the target; null without a profit factor. */
  diff: number | null;
  tone: "good" | "bad" | "none";
  text: string;
}

/** Profit factor against the 1.335 target: the number the test must beat. */
export function paperGoalPfVsTarget(goal: PaperGoalInfo): PaperGoalPfVsTarget {
  const target = Number.isFinite(goal.target_pf) && goal.target_pf > 0 ? goal.target_pf : 1.335;
  const raw = goal.profit_factor;
  if (raw === null || raw === undefined || !Number.isFinite(raw)) {
    return {
      pf: null,
      target,
      diff: null,
      tone: "none",
      text: goal.has_wins
        ? `PF — vs ${target} target: no losing trade yet.`
        : `PF — vs ${target} target: no closed trade yet.`,
    };
  }
  const pf = Math.round(raw * 100) / 100;
  const diff = Math.round((pf - target) * 100) / 100;
  const tone = pf > target ? "good" : "bad";
  const side =
    diff > 0
      ? `${diff.toFixed(2)} above`
      : diff < 0
        ? `${Math.abs(diff).toFixed(2)} under`
        : "level with";
  return {
    pf,
    target,
    diff,
    tone,
    text: `PF ${pf.toFixed(2)} vs ${target} target: ${side}.`,
  };
}
