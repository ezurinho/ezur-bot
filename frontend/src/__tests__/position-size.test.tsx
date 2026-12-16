import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PositionSizer } from "../components/PositionSizer";
import { moneyText, positionSize, ratioText, unitsText } from "../positionSize";

describe("position size rules", () => {
  it("sizes from the risk budget and the stop distance", () => {
    const result = positionSize({ equity: 10000, riskPct: 1, entry: 100, stop: 95 });
    expect(result.valid).toBe(true);
    expect(result.riskMoney).toBe(100);
    expect(result.stopDistance).toBe(5);
    expect(result.stopPct).toBe(5);
    expect(result.units).toBe(20);
    expect(result.notional).toBe(2000);
    expect(result.rewardMoney).toBeNull();
    expect(result.rewardRisk).toBeNull();
  });

  it("works for a short: the stop sits above the entry", () => {
    const result = positionSize({ equity: 10000, riskPct: 1, entry: 100, stop: 105 });
    expect(result.valid).toBe(true);
    expect(result.units).toBe(20);
    expect(result.stopPct).toBe(5);
  });

  it("adds the reward and the R:R when a target is given", () => {
    const result = positionSize({ equity: 10000, riskPct: 1, entry: 100, stop: 95, target: 110 });
    expect(result.valid).toBe(true);
    expect(result.rewardMoney).toBe(200);
    expect(result.rewardRisk).toBe(2);
    // A target at the wrong side of the entry still measures the distance.
    const short = positionSize({ equity: 10000, riskPct: 1, entry: 100, stop: 105, target: 90 });
    expect(short.rewardRisk).toBe(2);
    expect(short.rewardMoney).toBe(200);
  });

  it("refuses impossible inputs instead of guessing a size", () => {
    expect(positionSize({ equity: 0, riskPct: 1, entry: 100, stop: 95 }).reason).toBe(
      "equity must be above zero",
    );
    expect(positionSize({ equity: 1000, riskPct: 0, entry: 100, stop: 95 }).reason).toBe(
      "risk must be between 0 and 100%",
    );
    expect(positionSize({ equity: 1000, riskPct: 101, entry: 100, stop: 95 }).valid).toBe(false);
    expect(positionSize({ equity: 1000, riskPct: 1, entry: 0, stop: 95 }).reason).toBe(
      "entry must be above zero",
    );
    expect(positionSize({ equity: 1000, riskPct: 1, entry: 100, stop: null }).reason).toBe(
      "stop must be above zero",
    );
    expect(positionSize({ equity: 1000, riskPct: 1, entry: 100, stop: 100 }).reason).toBe(
      "stop equals entry",
    );
    expect(positionSize({ equity: Number.NaN, riskPct: 1, entry: 100, stop: 95 }).valid).toBe(false);
  });

  it("formats units, money and ratio without NaN or Infinity", () => {
    expect(unitsText(20)).toBe("20");
    expect(unitsText(0.123456)).toBe("0.123456");
    expect(unitsText(null)).toBe("—");
    expect(moneyText(1234.5)).toContain("1,234.50");
    expect(moneyText(null)).toBe("—");
    expect(ratioText(2)).toBe("2.00R");
    expect(ratioText(null)).toBe("—");
  });
});

describe("position sizer card", () => {
  it("asks for a stop first and then shows the size", () => {
    render(<PositionSizer equity={10000} riskPct={1} price={100} symbol="BTC" />);
    expect(screen.getByText(/Enter a stop price/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Stop/), { target: { value: "95" } });
    const card = document.querySelector("[data-position-sizer]") as HTMLElement;
    expect(card.textContent).toContain("20 u");
    expect(card.textContent).toContain("100.00");
    expect(card.textContent).toContain("2,000.00");
    expect(document.querySelector("[data-sizer-cell='units']")?.textContent).toContain("20 u");
  });

  it("shows the reward cell only with a target", () => {
    render(<PositionSizer equity={10000} riskPct={1} price={100} />);
    fireEvent.change(screen.getByLabelText(/Stop/), { target: { value: "95" } });
    expect(document.querySelector("[data-sizer-cell='reward']")).toBeNull();
    fireEvent.change(screen.getByLabelText(/Target/), { target: { value: "110" } });
    expect(document.querySelector("[data-sizer-cell='reward']")?.textContent).toContain("2.00R");
  });

  it("shows the reason when the stop equals the entry", () => {
    render(<PositionSizer equity={10000} riskPct={1} price={100} />);
    fireEvent.change(screen.getByLabelText(/Stop/), { target: { value: "100" } });
    expect(screen.getByText("stop equals entry")).toBeTruthy();
  });

  it("formats the risk in the header from the snapshot figures", () => {
    render(<PositionSizer equity={25008} riskPct={1.06} price={null} />);
    const badge = screen.getByText(/risk 1.06% of/);
    expect(badge.textContent).toContain("25,008.00");
  });
});
