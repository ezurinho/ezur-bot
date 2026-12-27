import type { PaperGoalInfo } from "./types";

export interface Milestone {
  key: string;
  label: string;
  detail: string;
  /** True when the paper record has already reached it. */
  reached: boolean;
}

/**
 * The steps of the paper test, in order.
 *
 * Each step is a plain fact about the closed paper trades: how many closed,
 * whether the money is positive, whether the profit factor cleared the gate,
 * and whether the test is complete. A step is reached when the record says
 * so; the next one stays as the target.
 */
export function paperMilestones(goal: PaperGoalInfo | null | undefined): Milestone[] {
  if (!goal) return [];
  const step = (count: number) => goal.trades >= count;
  const steps: Milestone[] = [
    {
      key: "first-trade",
      label: "First trade closed",
      detail: `${goal.trades} closed`,
      reached: step(1),
    },
    {
      key: "ten-trades",
      label: "10 trades closed",
      detail: `${Math.min(goal.trades, 10)} of 10`,
      reached: step(10),
    },
    {
      key: "in-profit",
      label: "Net above zero",
      detail: `${goal.net >= 0 ? "+" : ""}${goal.net.toFixed(2)}`,
      reached: goal.net > 0,
    },
    {
      key: "twenty-trades",
      label: "20 trades closed",
      detail: `${Math.min(goal.trades, 20)} of 20`,
      reached: step(20),
    },
    {
      key: "profit-factor",
      label: `Profit factor above ${goal.target_pf}`,
      detail:
        goal.profit_factor === null
          ? "no losing trade yet"
          : `profit factor ${goal.profit_factor.toFixed(2)}`,
      reached: goal.profit_factor !== null && goal.profit_factor > goal.target_pf,
    },
    {
      key: "thirty-trades",
      label: "30 trades closed",
      detail: `${Math.min(goal.trades, 30)} of 30`,
      reached: step(30),
    },
    {
      key: "full-test",
      label: `${goal.target_trades} trades closed`,
      detail: `${goal.trades} of ${goal.target_trades}`,
      reached: step(goal.target_trades),
    },
  ];
  return steps.filter((item) => item.key !== "full-test" || goal.target_trades > 30);
}

export function milestoneLine(goal: PaperGoalInfo | null | undefined): string | null {
  const steps = paperMilestones(goal);
  if (!steps.length) return null;
  const reached = steps.filter((item) => item.reached);
  const next = steps.find((item) => !item.reached);
  if (!next) return `All ${steps.length} steps reached. The paper test is complete.`;
  const count = `${reached.length} of ${steps.length} steps reached`;
  return `${count} · next: ${next.label.toLowerCase()} (${next.detail})`;
}

/** The last step reached, or null while the record is empty. */
export function lastReachedMilestone(goal: PaperGoalInfo | null | undefined): Milestone | null {
  const steps = paperMilestones(goal);
  const reached = steps.filter((item) => item.reached);
  return reached.length ? reached[reached.length - 1] : null;
}
