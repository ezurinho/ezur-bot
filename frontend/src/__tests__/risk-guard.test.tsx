import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { RiskGuard } from "../components/RiskGuard";
import { dailyLossLimitOf, riskGuardView } from "../riskGuard";

const base = { equity: 25_000, configuredPct: 1, dailyLossLimit: 500 };

describe("riskGuardView", () => {
  it("compares the open risk with the profile and the day budget", () => {
    const view = riskGuardView({ ...base, openRisk: 250 });
    expect(view.state).toBe("aligned");
    expect(view.pctEquity).toBe(1);
    expect(view.pctBudget).toBe(50);
    expect(view.headline).toBe("Aligned with the profile");
    expect(view.doctor).toContain("250 at risk");
    expect(view.doctor).toContain("1% of equity");
    expect(view.doctor).toContain("50% of today's loss budget");
    expect(view.ok).toBe(true);
  });

  it("flags a position above the profile risk", () => {
    const view = riskGuardView({ ...base, openRisk: 400 });
    expect(view.state).toBe("above");
    expect(view.ok).toBe(false);
    expect(view.headline).toBe("Above the profile risk");
  });

  it("names a much smaller position as below the profile", () => {
    const view = riskGuardView({ ...base, openRisk: 40 });
    expect(view.state).toBe("below");
    expect(view.ok).toBe(true);
  });

  it("gives the next-trade budget when the account is flat", () => {
    const view = riskGuardView({ ...base, openRisk: 0 });
    expect(view.state).toBe("flat");
    expect(view.nextTradeBudget).toBe(250);
    expect(view.detail).toContain("No money at risk");
    expect(view.detail).toContain("250");
    expect(view.detail).toContain("1% of equity");
  });

  it("does not invent a risk when the engine sends none", () => {
    const view = riskGuardView({ ...base, openRisk: null });
    expect(view.state).toBe("unknown");
    expect(view.ok).toBe(false);
    expect(view.doctor).toContain("not reported");
  });

  it("says so when the profile has no per-trade risk", () => {
    const view = riskGuardView({ ...base, configuredPct: null, openRisk: 250 });
    expect(view.state).toBe("set");
    expect(view.detail).toContain("250 at risk");
    expect(view.detail).not.toContain("allows");
  });
});

describe("dailyLossLimitOf", () => {
  it("uses the explicit limit first", () => {
    expect(dailyLossLimitOf({ daily_loss_limit: 500, max_daily_loss_pct: 3 }, 25_000, 0, 20_000)).toBe(500);
  });

  it("falls back to the percentage of the initial capital", () => {
    expect(dailyLossLimitOf({ max_daily_loss_pct: 3 }, 25_000, 100, 20_000)).toBe(600);
  });

  it("returns null when no limit is set", () => {
    expect(dailyLossLimitOf({}, 25_000, 0, 20_000)).toBeNull();
  });
});

describe("RiskGuard", () => {
  it("renders a meter with a text value for the budget share", () => {
    render(<RiskGuard {...base} openRisk={250} />);
    const guard = screen.getByText("Aligned with the profile").closest("[data-risk-guard]");
    expect(guard).not.toBeNull();
    const meter = screen.getByRole("progressbar", { name: /open risk/i });
    expect(meter).toHaveAttribute("aria-valuenow", "50");
    expect(meter).toHaveAttribute("aria-valuetext", "50 percent of today's loss budget at risk.");
  });

  it("shows the next-trade budget without a meter when flat", () => {
    render(<RiskGuard {...base} openRisk={0} />);
    expect(screen.getByText(/next trade can risk up to 250/i)).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });
});
