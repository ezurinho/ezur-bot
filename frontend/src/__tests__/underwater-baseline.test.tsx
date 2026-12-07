import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Underwater, drawdownCurve } from "../components/Underwater";

describe("underwater against initial capital", () => {
  it("The fall of the first operation counts even if the first close is already below", () => {
    const series = drawdownCurve(
      [{ equity: 990 }, { equity: 960 }, { equity: 980 }],
      1000,
    );
    expect(series[0]).toBeCloseTo(-1, 6);
    expect(series[1]).toBeCloseTo(-4, 6);
    expect(series[2]).toBeCloseTo(-2, 6);
  });

  it("without capital you do not invent a peak: the first closure is the reference", () => {
    const series = drawdownCurve([{ equity: 100 }, { equity: 90 }], null);
    expect(series[0]).toBeCloseTo(0, 6);
    expect(series[1]).toBeCloseTo(-10, 6);
  });

  it("The view shows the worst fall from capital, not from the first closure", () => {
    const { container } = render(
      <Underwater
        points={[{ equity: 990 }, { equity: 960 }, { equity: 980 }]}
        baseline={1000}
      />,
    );
    expect(container.textContent).toContain("worst drawdown -4.00 %now -2.00 %");
    expect(container.textContent).toContain("-4.00 %");
    expect(container.textContent).not.toContain("-3.03 %");
  });
});