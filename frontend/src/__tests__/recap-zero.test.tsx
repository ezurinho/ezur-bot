import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { RecapLine, type Recap } from "../pages/SimpleDashboard";

function recap(overrides: Partial<Recap>): Recap {
  return {
    total: 0,
    wins: 0,
    losses: 0,
    unmeasured: 0,
    worst: 0,
    best: 0,
    mainReason: null,
    fees: 0,
    gross: 0,
    net: 0,
    profitFactor: null,
    worstStreak: 0,
    maxDrawdown: 0,
    ...overrides,
  };
}

function boldOf(container: HTMLElement, text: string) {
  return Array.from(container.querySelectorAll("b")).filter(
    (node) => node.textContent === text,
  );
}

describe("summary of the day: a zero has no tone", () => {
  it("0 in favor it is not painted green", () => {
    const { container } = render(
      <RecapLine recap={recap({ total: 2, wins: 0, losses: 2, worst: -4, gross: -8 })} />,
    );
    expect(boldOf(container, "0").every((node) => node.className !== "tone-good")).toBe(true);
    expect(boldOf(container, "0").every((node) => node.className !== "tone-bad")).toBe(true);
    expect(boldOf(container, "2").map((node) => node.className)).toContain("tone-bad");
  });

  it("0 against is not painted red, and 1 in favor remains green", () => {
    const { container } = render(
      <RecapLine recap={recap({ total: 1, wins: 1, losses: 0, best: 6, gross: 6 })} />,
    );
    expect(boldOf(container, "0").every((node) => node.className !== "tone-good")).toBe(true);
    expect(boldOf(container, "0").every((node) => node.className !== "tone-bad")).toBe(true);
    expect(boldOf(container, "1").map((node) => node.className)).toContain("tone-good");
  });
});