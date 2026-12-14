import { describe, expect, it } from "vitest";
import { riskBudget } from "../riskBudget";

const limits = { initial_capital: 25000, daily_loss_limit: 500, max_trades_per_day: 8 };

describe("riskBudget", () => {
  it("reads the full loss budget after a green day", () => {
    const budget = riskBudget({ dailyPnl: 8, dailyTrades: 3, equity: 25008, limits });
    expect(budget.state).toBe("ok");
    expect(budget.loss).toEqual({ limit: 500, used: 0, left: 500, usedPct: 0 });
    expect(budget.trades).toEqual({ limit: 8, used: 3, left: 5, usedPct: 37.5 });
    expect(budget.headline).toBe("500 left to lose today. 5 trades left.");
    expect(budget.doctor).toBe("500 of 500 loss budget left; 5 of 8 trades left.");
  });

  it("counts the loss of the day and the room left", () => {
    const budget = riskBudget({ dailyPnl: -80, dailyTrades: 3, equity: 25008, limits });
    expect(budget.loss.left).toBe(420);
    expect(budget.loss.used).toBe(80);
    expect(budget.loss.usedPct).toBe(16);
    expect(budget.headline).toBe("420 left to lose today. 5 trades left.");
    expect(budget.detail).toBe("80 of 500 loss budget used. 3 of 8 trades used.");
  });

  it("blocks at the loss limit and says why", () => {
    const budget = riskBudget({ dailyPnl: -500, dailyTrades: 3, equity: 25000, limits });
    expect(budget.state).toBe("blocked");
    expect(budget.loss.left).toBe(0);
    expect(budget.loss.usedPct).toBe(100);
    expect(budget.headline).toBe("Daily loss limit reached.");
    expect(budget.detail).toContain("New entries are blocked.");
    expect(budget.doctor).toBe("Daily limit reached. New entries are blocked.");
  });

  it("uses the percent limit when the money limit is missing", () => {
    const budget = riskBudget({
      dailyPnl: -50,
      dailyTrades: 1,
      equity: 10000,
      limits: { initial_capital: 10000, max_daily_loss_pct: 2 },
    });
    expect(budget.loss.limit).toBe(200);
    expect(budget.loss.left).toBe(150);
    expect(budget.loss.usedPct).toBe(25);
  });

  it("blocks the trade cap even when the loss budget is clear", () => {
    const budget = riskBudget({ dailyPnl: 10, dailyTrades: 8, equity: 25000, limits });
    expect(budget.state).toBe("blocked");
    expect(budget.headline).toBe("Daily trade limit reached.");
    expect(budget.trades.left).toBe(0);
  });

  it("counts the full-risk losses that fit in the room left", () => {
    const budget = riskBudget({
      dailyPnl: -80,
      dailyTrades: 3,
      equity: 25000,
      limits: { ...limits, risk_per_trade_pct: 1 },
    });
    expect(budget.runway).toEqual({ count: 1, riskMoney: 250, pct: 1 });
    expect(budget.runwayLabel).toBe("1 full-risk loss fits today.");
    expect(budget.doctor).toContain("1 full-risk loss fits today.");
  });

  it("hides the runway when no risk per trade is saved", () => {
    const budget = riskBudget({ dailyPnl: -80, dailyTrades: 3, equity: 25008, limits });
    expect(budget.runway).toBeNull();
    expect(budget.runwayLabel).toBe("");
    expect(budget.doctor).not.toContain("full-risk");
  });

  it("says less than one loss when the room is under one risk unit", () => {
    const budget = riskBudget({
      dailyPnl: -450,
      dailyTrades: 1,
      equity: 25000,
      limits: { daily_loss_limit: 500, risk_per_trade_pct: 1 },
    });
    expect(budget.runway?.count).toBe(0);
    expect(budget.runwayLabel).toBe("Less than one full-risk loss fits today.");
  });

  it("does not invent a limit when the server sends none", () => {
    const budget = riskBudget({ dailyPnl: 0, dailyTrades: 0, equity: 25000, limits: {} });
    expect(budget.state).toBe("unknown");
    expect(budget.loss.limit).toBeNull();
    expect(budget.trades.limit).toBeNull();
    expect(budget.headline).toBe("No risk budget is set.");
    expect(budget.detail).toBe("No daily loss limit set. No daily trade cap set.");
    expect(budget.doctor).toBe("No daily loss limit or trade cap set.");
  });
});

describe("loss ladder", () => {
  it("shows the room after one, two and three full-risk losses", () => {
    const budget = riskBudget({
      dailyPnl: -80,
      dailyTrades: 3,
      equity: 25000,
      limits: { ...limits, risk_per_trade_pct: 1 },
    });
    expect(budget.ladder).toEqual([
      { step: 1, left: 170, blocked: false },
      { step: 2, left: 0, blocked: true },
      { step: 3, left: 0, blocked: true },
    ]);
    expect(budget.ladderLabel).toBe("loss 1: 170 left. loss 2: blocked. loss 3: blocked.");
    expect(budget.nextLossLabel).toBe("170 left after one full-risk loss.");
    expect(budget.doctor).toContain("170 left after one full-risk loss.");
  });

  it("hides the ladder without a risk percent or on a blocked budget", () => {
    const noPct = riskBudget({ dailyPnl: -80, dailyTrades: 3, equity: 25000, limits });
    expect(noPct.ladder).toEqual([]);
    expect(noPct.ladderLabel).toBe("");
    expect(noPct.nextLossLabel).toBe("");
    const blocked = riskBudget({
      dailyPnl: -500,
      dailyTrades: 3,
      equity: 25000,
      limits: { ...limits, risk_per_trade_pct: 1 },
    });
    expect(blocked.ladder).toEqual([]);
    expect(blocked.nextLossLabel).toBe("");
  });
});
