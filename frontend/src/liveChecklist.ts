import type { GoalInfo, PaperGoalInfo } from "./types";
import { paperVsTest } from "./paperGoal";

export interface LiveCheckLimits {
  max_order_notional_usd?: number;
  max_daily_loss_usd?: number;
}

export interface LiveCheckInput {
  goal: GoalInfo;
  paper: PaperGoalInfo;
  /** Safety limits from the live status; null when they were not read. */
  limits: LiveCheckLimits | null | undefined;
  /** True when the kill switch file is present: real orders are blocked. */
  killSwitch: boolean;
  /** True when the engine answers. */
  online: boolean;
  /** True when fresh candles are arriving. */
  fresh: boolean;
}

export interface LiveCheckItem {
  key: "test" | "match" | "limits" | "live";
  title: string;
  line: string;
  done: boolean;
}

export interface LiveChecklist {
  items: LiveCheckItem[];
  done: number;
  total: number;
  ready: boolean;
}

function amount(value: number | undefined): string {
  if (value === undefined || value === null || !Number.isFinite(value)) return "—";
  return Math.round(value).toLocaleString("en-US");
}

function pfText(paper: PaperGoalInfo): string {
  if (paper.profit_factor !== null && Number.isFinite(paper.profit_factor)) {
    return paper.profit_factor.toFixed(2);
  }
  return paper.has_wins ? "no losses yet" : "no winning trade";
}

/**
 * The gate before real money: four checks the bot can answer from its own
 * numbers. Public go-live checklists ask for a passed forward test, a result
 * that still looks like the backtest, the safety limits in place and a live
 * connection with fresh data. A gate, not a promise.
 */
export function liveChecklist(input: LiveCheckInput): LiveChecklist {
  const { goal, paper, limits, killSwitch, online, fresh } = input;
  const vs = paperVsTest(goal, paper);
  const target = paper.target_pf;
  const passed = Boolean(paper.reached) || paper.status === "passed";
  const testLine = passed
    ? `${paper.trades} trades closed and profit factor ${pfText(paper)} is above ${target}.`
    : paper.trades >= paper.target_trades
      ? paper.profit_factor !== null && Number.isFinite(paper.profit_factor)
        ? `${paper.trades} trades closed; profit factor ${pfText(paper)} is not above ${target} yet.`
        : `${paper.trades} trades closed; the profit factor is not above ${target} yet.`
      : `${paper.target_trades} trades must close with profit factor above ${target}.`;
  const matchDone = vs.ready && vs.pf?.inside === true && vs.winRate?.inside === true;
  const matchLine = matchDone
    ? "Profit factor and win rate are inside the 20% band of the 2024-2026 test."
    : vs.ready
      ? "Profit factor or win rate is outside the 20% band of the 2024-2026 test."
      : "Needs one win and one loss to compare with the 2024-2026 test.";
  const limitsDone = Boolean(limits) && !killSwitch;
  const limitsLine = killSwitch
    ? "The kill switch file is there: real orders are blocked."
    : limits
      ? `Max ${amount(limits.max_order_notional_usd)} per order and a stop after ${amount(limits.max_daily_loss_usd)} lost in a day.`
      : "The safety limits were not read from the server yet.";
  const liveDone = online && fresh;
  const liveLine = !online
    ? "The bot is not answering right now."
    : !fresh
      ? "No new candles are arriving right now."
      : "The bot is answering and new candles are arriving.";
  const items: LiveCheckItem[] = [
    { key: "test", title: "The paper test passed", line: testLine, done: passed },
    {
      key: "match",
      title: "The paper test looks like the old test",
      line: matchLine,
      done: matchDone,
    },
    { key: "limits", title: "The safety limits are on", line: limitsLine, done: limitsDone },
    { key: "live", title: "The bot is online with fresh data", line: liveLine, done: liveDone },
  ];
  const done = items.filter((item) => item.done).length;
  return { items, done, total: items.length, ready: done === items.length };
}
