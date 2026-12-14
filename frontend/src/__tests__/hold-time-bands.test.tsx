import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  HoldTimeBands,
  MIN_HOLD_BUCKET_TRADES,
  holdBucketRows,
  holdSummary,
  type HoldBucket,
} from "../components/HoldTimeBands";

const bucket = (key: string, label: string, trades: number, winRate: number, pnl: number): HoldBucket => ({
  key,
  label,
  trades,
  wins: Math.round(trades * winRate),
  losses: trades - Math.round(trades * winRate),
  win_rate: winRate,
  pnl_net: pnl,
  expectancy_r: pnl / 10,
});

describe("holdBucketRows", () => {
  it("drops rows without a label or a numeric count", () => {
    const rows = holdBucketRows([
      bucket("under_15m", "Under 15m", 3, 0.5, 10),
      { ...bucket("bad", "", 2, 0.5, 1) },
    ]);
    expect(rows).toHaveLength(1);
    expect(rows[0].key).toBe("under_15m");
  });
});

describe("holdSummary", () => {
  it("names the busiest band and does not call a small band strongest", () => {
    const rows = [
      bucket("under_15m", "Under 15m", 6, 0.5, 20),
      bucket("15m_1h", "15m to 1h", 2, 1, 50),
    ];
    const summary = holdSummary(rows);
    expect(summary.total).toBe(8);
    expect(summary.covered).toBe(2);
    expect(summary.busiest?.key).toBe("under_15m");
    expect(summary.strongest?.key).toBe("under_15m");
  });

  it("waits for five trades before naming the strongest band", () => {
    const rows = [bucket("under_15m", "Under 15m", MIN_HOLD_BUCKET_TRADES - 1, 1, 50)];
    const summary = holdSummary(rows);
    expect(summary.busiest?.key).toBe("under_15m");
    expect(summary.strongest).toBeNull();
  });

  it("does not call the least negative band strongest", () => {
    const rows = [bucket("under_15m", "Under 15m", 8, 0.25, -10)];
    expect(holdSummary(rows).strongest).toBeNull();
  });
});

describe("HoldTimeBands", () => {
  it("renders one bar per band and a screen-reader table", () => {
    const { container } = render(
      <HoldTimeBands
        buckets={[
          bucket("under_15m", "Under 15m", 6, 0.5, 20),
          bucket("15m_1h", "15m to 1h", 2, 1, 50),
        ]}
      />,
    );
    expect(container.querySelectorAll("[data-hold-band]")).toHaveLength(2);
    expect(container.querySelector("[data-hold-total]")?.textContent).toContain("8 trades");
    expect(container.querySelector("table caption")?.textContent).toContain("Time in trade");
    expect(container.querySelectorAll("table tbody tr")).toHaveLength(2);
    expect(container.textContent).toContain("Strongest net result");
    expect(container.textContent).toContain("Paper data only. made by ezur.");
  });

  it("does not name a strongest band with a short sample", () => {
    const { container } = render(
      <HoldTimeBands buckets={[bucket("under_15m", "Under 15m", 2, 1, 50)]} />,
    );
    expect(container.querySelector("[data-hold-note]")?.textContent).toContain(
      `No band has ${MIN_HOLD_BUCKET_TRADES} trades and a positive net result yet`,
    );
    expect(container.textContent).not.toContain("The strongest band by net result is");
  });

  it("shows a calm empty state", () => {
    const { container } = render(<HoldTimeBands buckets={[]} />);
    expect(container.textContent).toContain("No closed trade has a measured duration yet.");
    expect(container.querySelector("[data-hold-band]")).toBeNull();
  });
});
