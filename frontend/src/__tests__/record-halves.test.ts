import { describe, expect, it } from "vitest";
import { MIN_HALF_SAMPLE, halvesNote, splitHalves } from "../components/RecordHalves";

function trade(closed_ts: string, pnl_net: number | null) {
  return { closed_ts, pnl_net };
}

const TEN = [
  trade("2026-01-01T10:00:00Z", 10),
  trade("2026-01-01T11:00:00Z", 20),
  trade("2026-01-01T12:00:00Z", -5),
  trade("2026-01-01T13:00:00Z", 10),
  trade("2026-01-01T14:00:00Z", 15),
  trade("2026-01-02T10:00:00Z", 5),
  trade("2026-01-02T11:00:00Z", -10),
  trade("2026-01-02T12:00:00Z", 10),
  trade("2026-01-02T13:00:00Z", -5),
  trade("2026-01-02T14:00:00Z", 5),
];

describe("splitHalves", () => {
  it("splits by close time and keeps each half's real numbers", () => {
    const halves = splitHalves([...TEN].reverse());

    expect(halves).not.toBeNull();
    expect(halves?.measured).toBe(10);
    expect(halves?.enough).toBe(true);
    expect(halves?.first.trades).toBe(5);
    expect(halves?.second.trades).toBe(5);
    expect(halves?.first.net).toBe(50);
    expect(halves?.second.net).toBe(5);
    expect(halves?.first.wins).toBe(4);
    expect(halves?.first.losses).toBe(1);
    expect(halves?.first.winRate).toBeCloseTo(0.8);
    expect(halves?.second.winRate).toBeCloseTo(0.6);
    expect(halves?.first.from).toBe("2026-01-01T10:00:00.000Z");
    expect(halves?.second.to).toBe("2026-01-02T14:00:00.000Z");
  });

  it("keeps unmeasured and undated rows out and counts them", () => {
    const halves = splitHalves([
      ...TEN,
      trade("bad date", 99),
      trade("2026-01-03T10:00:00Z", null),
      { closed_ts: "2026-01-03T11:00:00Z" },
    ]);

    expect(halves?.measured).toBe(10);
    expect(halves?.skipped).toBe(3);
    expect(halves?.second.net).toBe(5);
  });

  it("needs two closes before it draws a split", () => {
    expect(splitHalves([trade("2026-01-01T10:00:00Z", 10)])).toBeNull();
    expect(splitHalves([])).toBeNull();
  });

  it("marks a sample under the minimum as not enough", () => {
    const six = TEN.slice(0, 6);
    const halves = splitHalves(six);

    expect(halves?.measured).toBe(6);
    expect(halves?.enough).toBe(false);
    expect(halvesNote(halves)).toContain("6 measured closes");
    expect(halvesNote(halves)).toContain(String(MIN_HALF_SAMPLE));
  });

  it("names a sign flip as unstable, not as an edge", () => {
    const flipped = TEN.map((row, index) => ({
      ...row,
      pnl_net: index < 5 ? (row.pnl_net as number) : -Math.abs(row.pnl_net as number),
    }));
    const halves = splitHalves(flipped);

    expect(halvesNote(halves)).toBe(
      "The sign flipped between halves. Do not treat the result as stable.",
    );
  });

  it("names two losing halves as no stable edge", () => {
    const losing = TEN.map((row) => ({ ...row, pnl_net: -Math.abs(row.pnl_net as number) }));
    expect(halvesNote(splitHalves(losing))).toBe(
      "Both halves are negative. This record does not show a stable edge.",
    );
  });

  it("reports how much of the first half the second half keeps", () => {
    expect(halvesNote(splitHalves(TEN))).toBe(
      "Both halves are positive. The second half is 10% of the first half's net result.",
    );
  });

  it("does not turn a flat half into a win", () => {
    const flat = TEN.map((row, index) => ({ ...row, pnl_net: index < 5 ? 0 : 5 }));
    expect(halvesNote(splitHalves(flat))).toBe(
      "One half is flat. The split does not show a stable result.",
    );
  });
});
