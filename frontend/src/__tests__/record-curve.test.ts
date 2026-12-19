import { describe, expect, it } from "vitest";
import { buildRecordCurve, closeDay, scaleSeries } from "../recordCurve";

const ROWS = [
  { id: 1, pnl_net: 187.1, closed_ts: "2026-12-18T16:26:00+00:00" },
  { id: 2, pnl_net: -60, closed_ts: "2026-12-18T20:00:00+00:00" },
  { id: 3, pnl_net: 40.5, closed_ts: "2026-12-19T09:00:00+00:00" },
  { id: 4, pnl_net: null, closed_ts: "2026-12-19T10:00:00+00:00" },
];

describe("buildRecordCurve", () => {
  it("builds the cumulative curve from zero in close order, skipping unmeasured rows", () => {
    const curve = buildRecordCurve([ROWS[2], ROWS[0], ROWS[1], ROWS[3]]);
    expect(curve.points.map((point) => Math.round(point.equity * 10) / 10)).toEqual([187.1, 127.1, 167.6]);
    expect(curve.points.map((point) => point.id)).toEqual([1, 2, 3]);
    expect(curve.stats.measured).toBe(3);
    expect(curve.stats.trades).toBe(4);
    expect(curve.stats.wins).toBe(2);
    expect(curve.stats.losses).toBe(1);
    expect(curve.stats.winRate).toBeCloseTo(66.67, 1);
    expect(Math.round(curve.stats.net * 10) / 10).toBe(167.6);
    expect(curve.stats.best).toBeCloseTo(187.1);
    expect(curve.stats.worst).toBeCloseTo(-60);
  });

  it("groups the daily result by UTC day and computes the drawdown from the peak", () => {
    const curve = buildRecordCurve(ROWS);
    expect(curve.daily).toEqual([
      { day: "2026-12-18", pnl: 127.1, trades: 2 },
      { day: "2026-12-19", pnl: 40.5, trades: 1 },
    ]);
    // Peak 187.1, trough 127.1 -> 60 drawdown, 32.1% of the peak.
    expect(curve.stats.maxDrawdown).toBeCloseTo(60);
    expect(curve.stats.maxDrawdownPct).toBeCloseTo((60 / 187.1) * 100, 3);
  });

  it("returns an empty curve for no rows and keeps flat trades counted apart", () => {
    expect(buildRecordCurve([]).points).toEqual([]);
    expect(buildRecordCurve([]).stats.winRate).toBeNull();
    const flat = buildRecordCurve([{ id: 9, pnl_net: 0, closed_ts: "2026-12-19T00:00:00Z" }]);
    expect(flat.stats.flats).toBe(1);
    expect(flat.stats.winRate).toBe(0);
    expect(flat.stats.best).toBe(0);
  });

  it("closeDay handles missing and short timestamps", () => {
    expect(closeDay("2026-12-19T01:02:03Z")).toBe("2026-12-19");
    expect(closeDay(undefined)).toBe("unknown");
    expect(closeDay("nope")).toBe("unknown");
  });

  it("scaleSeries maps the zero line inside the box", () => {
    const points = scaleSeries([-50, 0, 100], 100, 100, 10);
    expect(points).toHaveLength(3);
    expect(points[0].x).toBe(0);
    expect(points[2].x).toBe(100);
    // SVG y grows downward: the lowest value sits lowest on screen.
    expect(points[0].y).toBeGreaterThan(points[1].y);
    expect(points[1].y).toBeGreaterThan(points[2].y);
    expect(scaleSeries([], 100, 100)).toEqual([]);
  });

  it("groups the monthly result and averages the hold time from real timestamps", () => {
    const rows = [
      { id: 1, pnl_net: 100, opened_ts: "2026-11-30T20:00:00+00:00", closed_ts: "2026-11-30T22:00:00+00:00" },
      { id: 2, pnl_net: -40, opened_ts: "2026-12-01T00:00:00+00:00", closed_ts: "2026-12-01T01:00:00+00:00" },
      { id: 3, pnl_net: 60, opened_ts: "2026-12-02T00:00:00+00:00", closed_ts: "2026-12-02T07:00:00+00:00" },
      { id: 4, pnl_net: 10, closed_ts: "2026-12-03T00:00:00+00:00" },
    ];
    const curve = buildRecordCurve(rows);
    expect(curve.stats.monthly).toEqual([
      { month: "2026-11", pnl: 100, trades: 1, wins: 1 },
      { month: "2026-12", pnl: 30, trades: 3, wins: 2 },
    ]);
    // (120 + 60 + 420) / 3 = 207.5 minutes
    expect(curve.stats.avgHoldMinutes).toBeCloseTo(200, 0);
    expect(buildRecordCurve([{ pnl_net: 5, closed_ts: "2026-12-03T00:00:00Z" }]).stats.avgHoldMinutes).toBeNull();
  });
});
