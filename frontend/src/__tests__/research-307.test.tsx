import { describe, expect, it } from "vitest";

import type { ResearchInfo } from "../types";
import { researchClosest, researchHeadline } from "../research";

function info(overrides: Partial<ResearchInfo> = {}): ResearchInfo {
  return {
    available: true,
    round: "0.3.7",
    hypotheses: { rules: 0, strategy: 16, overlay: 12, combo: 24 },
    labels: {
      rules: "coin rules",
      strategy: "near-miss refinements",
      overlay: "market de-risk overlays",
      combo: "combinations",
    },
    tested: 52,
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
      { name: "stop_275", passes: false, cagr7: 55.5, why: "closed drawdown 17.1% deeper than 16.91%" },
    ],
    overlay: [
      { name: "derisk_btc_15_05", passes: false, cagr7: 43.06, why: "7-year CAGR 43.06% not above 53.23%" },
    ],
    combo: [
      { name: "pyramid_2_derisk_btc_15_05", passes: false, cagr7: 52.85, why: "7-year CAGR 52.85% not above 53.23%" },
    ],
    ...overrides,
  };
}

describe("research 0.3.7 helpers", () => {
  it("writes the headline with the overlay family", () => {
    expect(researchHeadline(info())).toBe(
      "Tested 52 ideas: 16 near-miss refinements, 12 market de-risk overlays and 24 combinations. None passed every bar, so the rules stay the same.",
    );
  });

  it("lists the closest ideas across strategy, overlay and combo variants", () => {
    const rows = researchClosest(info());
    expect(rows.map((row) => row.name)).toEqual([
      "stop_275",
      "pyramid_2_derisk_btc_15_05",
      "derisk_btc_15_05",
    ]);
    expect(rows[0].text).toBe("CAGR 55.50% — closed drawdown 17.1% deeper than 16.91%");
  });
});
