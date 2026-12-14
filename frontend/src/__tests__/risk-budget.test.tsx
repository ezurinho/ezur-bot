import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RiskBudgetCard } from "../components/RiskBudget";

const limits = { initial_capital: 25000, daily_loss_limit: 500, max_trades_per_day: 8 };

describe("RiskBudgetCard", () => {
  it("shows two labelled bars and the remaining room", () => {
    const { container } = render(
      <RiskBudgetCard dailyPnl={-80} dailyTrades={3} equity={25008} limits={limits} />,
    );
    expect(screen.getByText("420 left to lose today. 5 trades left.")).toBeInTheDocument();
    const bars = screen.getAllByRole("progressbar");
    expect(bars).toHaveLength(2);
    expect(bars[0].getAttribute("aria-valuenow")).toBe("16");
    expect(bars[0].getAttribute("aria-valuetext")).toBe("16 percent used. 420 left.");
    expect(bars[1].getAttribute("aria-valuenow")).toBe("38");
    expect(container.querySelector("[data-budget-state]")?.getAttribute("data-budget-state")).toBe("ok");
  });

  it("shows the loss runway as a big number and words", () => {
    const { container } = render(
      <RiskBudgetCard
        dailyPnl={-80}
        dailyTrades={3}
        equity={25000}
        limits={{ ...limits, risk_per_trade_pct: 1 }}
      />,
    );
    const runway = container.querySelector("[data-risk-runway]");
    expect(runway?.querySelector("b")?.textContent).toBe("1");
    expect(screen.getByText("full-risk loss fits today")).toBeInTheDocument();
    expect(screen.getByText("Each loss risks 250 at 1% of equity.")).toBeInTheDocument();
  });

  it("draws the three-step loss ladder with words", () => {
    const { container } = render(
      <RiskBudgetCard
        dailyPnl={-80}
        dailyTrades={3}
        equity={25000}
        limits={{ ...limits, risk_per_trade_pct: 1 }}
      />,
    );
    const ladder = container.querySelector("[data-risk-ladder]");
    expect(ladder?.tagName).toBe("OL");
    const steps = ladder?.querySelectorAll("li") ?? [];
    expect(steps).toHaveLength(3);
    expect(steps[0].textContent).toContain("1 loss");
    expect(steps[0].textContent).toContain("170 left");
    expect(steps[1].textContent).toContain("blocked");
    expect(steps[2].textContent).toContain("blocked");
    expect(ladder?.getAttribute("aria-label")).toContain("loss 1: 170 left");
  });

  it("names a blocked budget without colour", () => {
    const { container } = render(
      <RiskBudgetCard dailyPnl={-500} dailyTrades={3} equity={25000} limits={limits} />,
    );
    expect(screen.getByText("Daily loss limit reached.")).toBeInTheDocument();
    expect(screen.getByText("Blocked")).toBeInTheDocument();
    expect(container.querySelector("[data-budget-state]")?.getAttribute("data-budget-state")).toBe("blocked");
  });

  it("does not draw a bar without a limit", () => {
    render(<RiskBudgetCard dailyPnl={0} dailyTrades={0} equity={25000} limits={{}} />);
    expect(screen.getByText("No risk budget is set.")).toBeInTheDocument();
    expect(screen.getByText("Not set")).toBeInTheDocument();
    expect(screen.queryAllByRole("progressbar")).toHaveLength(0);
  });
});
