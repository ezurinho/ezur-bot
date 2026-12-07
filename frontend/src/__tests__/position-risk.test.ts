import { describe, expect, it } from "vitest";
import { positionRiskView } from "../position-risk";

describe("positionRiskView", () => {
  it("calculates the actual percentage and compares it with the configured one", () => {
    const view = positionRiskView(2.4071, 24315.43, 1.0625);

    expect(view.pct).toBeCloseTo(0.0099, 4);
    expect(view.configuredPct).toBe(1.0625);
    expect(view.comparison).toBe("below");
    expect(view.tone).toBe("warn");
  });

  it("mark online when the real risk matches the profile", () => {
    const view = positionRiskView(258.35, 24315.43, 1.0625);

    expect(view.pct).toBeCloseTo(1.0625, 3);
    expect(view.comparison).toBe("aligned");
    expect(view.tone).toBe("good");
  });

  it("mark above when the stop risks more than configured", () => {
    const view = positionRiskView(400, 24315.43, 1.0625);

    expect(view.comparison).toBe("above");
    expect(view.tone).toBe("bad");
  });

  it("does not invent a percentage without position or without equity", () => {
    expect(positionRiskView(null, 24315.43, 1.0625).pct).toBeNull();
    expect(positionRiskView(undefined, 24315.43, 1.0625).pct).toBeNull();
    expect(positionRiskView(10, 0, 1.0625).pct).toBeNull();
  });

  it("shows the percentage even if the profile does not declare risk", () => {
    const view = positionRiskView(100, 10_000, null);

    expect(view.pct).toBeCloseTo(1);
    expect(view.configuredPct).toBeNull();
    expect(view.comparison).toBeNull();
  });
});