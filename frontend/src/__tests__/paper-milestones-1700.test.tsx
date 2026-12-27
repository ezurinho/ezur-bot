import { describe, expect, it } from "vitest";
import {
  lastReachedMilestone,
  milestoneLine,
  paperMilestones,
} from "../paperMilestones";
import type { PaperGoalInfo } from "../types";

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  const base: PaperGoalInfo = {
    start: "2026-12-23T00:00:00Z",
    target_trades: 40,
    target_pf: 1.335,
    trades: 17,
    wins: 4,
    losses: 13,
    flat: 0,
    gross_profit: 600,
    gross_loss: 953,
    profit_factor: 0.63,
    has_losses: true,
    has_wins: true,
    win_rate: 0.235,
    avg_r: -0.63,
    avg_win: 150,
    avg_loss: 73,
    payoff_ratio: 2.05,
    breakeven_win_rate: 0.33,
    beats_breakeven: false,
    expectancy: -20.7,
    net: -352.83,
    max_drawdown: 400,
    max_drawdown_days: 2,
    drawdown_days: 2,
    longest_loss_streak: 4,
    longest_loss_streak_pnl: -300,
    longest_win_streak: 2,
    longest_win_streak_pnl: 200,
    recovery_factor: null,
    avg_hold_hours: 5,
    avg_win_hold_hours: 4,
    avg_loss_hold_hours: 5,
    days: 4,
    trades_to_go: 23,
    status: "waiting",
  } as unknown as PaperGoalInfo;
  return { ...base, ...overrides };
}

describe("the paper test milestones", () => {
  it("marks the steps the record already reached", () => {
    const steps = paperMilestones(goal());
    const reached = steps.filter((item) => item.reached).map((item) => item.key);
    expect(reached).toEqual(["first-trade", "ten-trades"]);
    expect(steps.find((item) => item.key === "profit-factor")?.detail).toBe("profit factor 0.63");
    expect(steps.find((item) => item.key === "full-test")?.detail).toBe("17 of 40");
  });

  it("writes the line with the next step", () => {
    expect(milestoneLine(goal())).toBe("2 of 7 steps reached · next: net above zero (-352.83)");
    expect(milestoneLine(null)).toBeNull();
  });

  it("reports the last reached step", () => {
    expect(lastReachedMilestone(goal())?.key).toBe("ten-trades");
    expect(lastReachedMilestone(goal({ trades: 0 }))).toBeNull();
  });

  it("says when the whole test is done", () => {
    const done = goal({
      trades: 40,
      net: 900,
      profit_factor: 2.1,
      trades_to_go: 0,
    });
    expect(milestoneLine(done)).toContain("All 7 steps reached");
    expect(paperMilestones(done).every((item) => item.reached)).toBe(true);
  });

  it("leaves out the full-test step when the target is the small one", () => {
    const steps = paperMilestones(goal({ target_trades: 20 }));
    expect(steps.some((item) => item.key === "full-test")).toBe(false);
  });
});
