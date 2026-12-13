import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { formatSpan, RecoveryPanel, recoverySummary, type EquityPoint } from "../components/RecoveryPanel";

const point = (ts: string, equity: number): EquityPoint => ({ ts, equity });

describe("recoverySummary", () => {
  const curve = [
    point("2026-01-01T00:00:00Z", 1000),
    point("2026-01-02T00:00:00Z", 900),
    point("2026-01-03T00:00:00Z", 950),
    point("2026-01-04T00:00:00Z", 1010),
    point("2026-01-05T00:00:00Z", 800),
    point("2026-01-06T00:00:00Z", 850),
    point("2026-01-07T00:00:00Z", 900),
    point("2026-01-08T00:00:00Z", 1020),
  ];

  it("finds the deepest drawdown, the factor and the longest time underwater", () => {
    const result = recoverySummary(curve, 1000);
    expect(result).not.toBeNull();
    expect(result).toMatchObject({
      baseline: 1000,
      baselineSource: "initial",
      netProfit: 20,
      maxDrawdown: 210,
      currentDrawdownPct: 0,
    });
    expect(result?.episodes).toHaveLength(2);
    expect(result?.maxDrawdownPct).toBeCloseTo(20.79, 2);
    expect(result?.recoveryFactor).toBeCloseTo(20 / 210, 5);
    expect(result?.longest?.durationMs).toBe(4 * 86_400_000);
    expect(result?.longest?.recovered).toBe(true);
  });

  it("keeps the last dip open when the peak is not recovered", () => {
    const result = recoverySummary([
      point("2026-01-01T00:00:00Z", 1000),
      point("2026-01-02T00:00:00Z", 900),
      point("2026-01-03T00:00:00Z", 950),
    ], 1000);
    expect(result?.episodes).toHaveLength(1);
    expect(result?.episodes[0]).toMatchObject({ recovered: false, depth: 100 });
    expect(result?.episodes[0].durationMs).toBe(2 * 86_400_000);
    expect(result?.currentDrawdownPct).toBe(-5);
    expect(result?.recoveryFactor).toBe(-0.5);
  });

  it("does not invent a factor when there was no drawdown", () => {
    const result = recoverySummary([
      point("2026-01-01T00:00:00Z", 1000),
      point("2026-01-02T00:00:00Z", 1010),
    ], 1000);
    expect(result?.episodes).toEqual([]);
    expect(result?.maxDrawdown).toBe(0);
    expect(result?.recoveryFactor).toBeNull();
  });

  it("uses the first close when initial capital is absent and ignores broken rows", () => {
    const result = recoverySummary([
      point("bad", 1),
      point("2026-01-01T00:00:00Z", 500),
      point("2026-01-02T00:00:00Z", 450),
      point("2026-01-03T00:00:00Z", 520),
    ], null);
    expect(result?.baseline).toBe(500);
    expect(result?.baselineSource).toBe("first");
    expect(result?.maxDrawdown).toBe(50);
    expect(result?.episodes).toHaveLength(1);
  });
});

describe("formatSpan", () => {
  it("uses minutes, hours and days without fake precision", () => {
    expect(formatSpan(30 * 60_000)).toBe("30m");
    expect(formatSpan(90 * 60_000)).toBe("1h 30m");
    expect(formatSpan(36 * 3_600_000)).toBe("1d 12h");
    expect(formatSpan(0)).toBe("0m");
  });
});

describe("RecoveryPanel", () => {
  it("renders the factor, the deepest dip and one bar per episode", () => {
    const { container } = render(<RecoveryPanel points={[
      point("2026-01-01T00:00:00Z", 1000),
      point("2026-01-02T00:00:00Z", 900),
      point("2026-01-03T00:00:00Z", 1010),
    ]} baseline={1000} />);
    expect(container.querySelector("[data-recovery-factor] b")?.textContent).toBe("0.1×");
    expect(container.querySelectorAll("[data-recovery-episode]")).toHaveLength(1);
    expect(container.textContent).toContain("Deepest drawdown");
    expect(container.textContent).toContain("made by ezur");
    expect(container.querySelector("[data-recovery-badge]")?.textContent).toContain("1 dip");
  });

  it("says there is no drawdown instead of drawing a zero bar", () => {
    const { container } = render(<RecoveryPanel points={[
      point("2026-01-01T00:00:00Z", 1000),
      point("2026-01-02T00:00:00Z", 1010),
    ]} baseline={1000} />);
    expect(container.textContent).toContain("No drawdown in this record.");
    expect(container.querySelectorAll("[data-recovery-episode]")).toHaveLength(0);
    expect(container.querySelector("[data-recovery-factor] b")?.textContent).toBe("—");
  });

  it("waits for two closes", () => {
    const { container } = render(<RecoveryPanel points={[point("2026-01-01T00:00:00Z", 1000)]} />);
    expect(container.textContent).toContain("At least two closed operations");
  });
});
