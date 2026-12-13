import { describe, expect, it } from "vitest";

import { formatValue, phaseLabel, qualityLabel, sideLabel, toFinite } from "../utils";

describe("formatValue", () => {
  it("a broken number is not painted as if it were measured", () => {
    expect(formatValue(Number.NaN, "price")).toBe("—");
    expect(formatValue(Number.POSITIVE_INFINITY, "pct")).toBe("—");
    expect(formatValue(Number.NEGATIVE_INFINITY, "ratio")).toBe("—");
  });

  it("the zero is painted: it is a fact, not an absence", () => {
    expect(formatValue(0, "ratio")).toBe("0");
  });

  it("the percentage uses the same decimal separator as the price", () => {
    // With a fixed point, “0.43%” coexists with “60,371.20” in the same table.
    expect(formatValue(0.43, "pct")).toBe(`${formatValue(0.43, "price")}%`);
  });

  it("toFinite distingue ausente de cero", () => {
    // `Number(null)` is 0, and a null pnl_net would end up being painted as a tie.
    expect(toFinite(null)).toBeNull();
    expect(toFinite(undefined)).toBeNull();
    expect(toFinite("")).toBeNull();
    expect(toFinite("  ")).toBeNull();
    expect(toFinite("\n")).toBeNull();
    expect(toFinite("n/a")).toBeNull();
    expect(toFinite(0)).toBe(0);
    expect(toFinite("3.5")).toBe(3.5);
  });

  it("the side tells how the engine acted, not with its internal key", () => {
    expect(sideLabel("long")).toBe("buy");
    expect(sideLabel("short")).toBe("sell");
    expect(sideLabel("lateral")).toBe("lateral");
  });

  it("the quality of the feed is written in words and the unknown is preserved", () => {
    expect(qualityLabel("ok")).toBe("ok");
    expect(qualityLabel("degraded")).toBe("late");
    expect(qualityLabel("stale")).toBe("stale");
    expect(qualityLabel("unknown")).toBe("no data");
    expect(qualityLabel("raro")).toBe("raro");
  });

  it("The session phase is in English, and the unknown is preserved", () => {
    expect(phaseLabel("open")).toBe("open");
    expect(phaseLabel("closed")).toBe("closed");
    expect(phaseLabel("pre")).toBe("before open");
    expect(phaseLabel("close")).toBe("closing");
    expect(phaseLabel("overnight")).toBe("overnight");
  });
});