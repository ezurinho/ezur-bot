import { describe, expect, it } from "vitest";

import type { ResearchInfo } from "../types";
import { researchClosest, researchHeadline } from "../research";

function info(overrides: Partial<ResearchInfo> = {}): ResearchInfo {
  return {
    available: true,
    round: "0.3.6",
    hypotheses: { rules: 0, strategy: 22, ensemble: 6, crowd: 8, combo: 14 },
    labels: {
      rules: "coin rules",
      strategy: "strategy and risk variants",
      ensemble: "channel ensemble variants",
      crowd: "funding crowding filters",
      combo: "combinations",
    },
    tested: 50,
    passed: 0,
    decision: {
      ship: false,
      reason: "no variant passed the pre-registered bars; the strategy stays as in round 0.3.1",
      name: "baseline",
      stage: "baseline",
      engine_match: true,
    },
    baseline: {
      trades: 998,
      profit_factor: 2.062,
      win_rate: 0.3006,
      net: 470941.61,
      max_drawdown_pct: 16.91,
      marked_max_drawdown_pct: 17.24,
      losing_years: [],
      cagr7: 53.23,
    },
    rules: [],
    strategy: [
      { name: "pyramid_2", passes: false, cagr7: 65.53, why: "closed drawdown 17.69% deeper than 16.91%" },
      { name: "reentry_1", passes: false, cagr7: 52.53, why: "7-year CAGR 52.53% not above 53.23%" },
    ],
    crowd: [
      { name: "crowd_abs_50", passes: false, cagr7: 51.82, why: "7-year CAGR 51.82% not above 53.23%" },
    ],
    combo: [
      { name: "vol_target_060_crowd_long_95", passes: false, cagr7: 55.19, why: "closed drawdown 19.91% deeper than 16.91%" },
    ],
    ...overrides,
  };
}

describe("research 0.3.6 helpers", () => {
  it("writes the headline with every tested family", () => {
    expect(researchHeadline(info())).toBe(
      "Tested 50 ideas: 22 strategy and risk variants, 6 channel ensemble variants, 8 funding crowding filters and 14 combinations. None passed every bar, so the rules stay the same.",
    );
  });

  it("keeps the old two-family headline when the report has only rules and strategy", () => {
    const old = info({
      hypotheses: { rules: 8, strategy: 34 },
      labels: { rules: "coin rules", strategy: "strategy variants" },
      tested: 42,
    });
    expect(researchHeadline(old)).toBe(
      "Tested 42 ideas: 8 coin rules and 34 strategy variants. None passed every bar, so the rules stay the same.",
    );
  });

  it("lists the closest ideas across strategy, crowd and combo variants", () => {
    const rows = researchClosest(info());
    expect(rows.map((row) => row.name)).toEqual([
      "pyramid_2",
      "vol_target_060_crowd_long_95",
      "reentry_1",
    ]);
    expect(rows[0].text).toBe("CAGR 65.53% — closed drawdown 17.69% deeper than 16.91%");
  });
});
