import { describe, expect, it } from "vitest";

import { researchClosest, researchCompare, researchHeadline, researchIdeasLine, researchVerdict } from "../research";
import { ACCENT_PRESETS, THEMES } from "../theme";
import type { ResearchInfo } from "../types";

const numbers = {
  trades: 922,
  profit_factor: 2.225,
  win_rate: 0.3015,
  net: 483584.25,
  max_drawdown_pct: 14.97,
  marked_max_drawdown_pct: 15.74,
  losing_years: [],
  cagr7: 53.79,
};

const report: ResearchInfo = {
  available: true,
  round: "0.3.9",
  hypotheses: { rules: 0, strategy: 6, regime: 8, month: 6, vol: 3, combo: 5 },
  labels: {
    rules: "coin rules",
    strategy: "breakout, RSI and ADX variants",
    regime: "regime risk scaling variants",
    month: "month-of-year entry filters",
    vol: "Bitcoin volatility regime filters",
    combo: "combinations",
  },
  tested: 28,
  passed: 0,
  tested_line:
    "What was tested: 8 regime risk scaling variants, 6 month-of-year entry filters, 3 Bitcoin volatility regime filters, 6 breakout, RSI and ADX variants and 5 pre-registered combinations.",
  baseline: numbers,
  chosen: { ...numbers, name: "baseline", stage: "baseline" },
  decision: {
    ship: false,
    reason: "no variant passed the pre-registered bars; the strategy stays as in round 0.3.8",
    name: "baseline",
    stage: "baseline",
    engine_match: true,
  },
  regime: [{ name: "regime_125_075", passes: false, cagr7: 57.0, why: "closed drawdown 17.17% deeper than 14.97%" }],
  month: [{ name: "skip_sep", passes: false, cagr7: 54.68, why: "closed drawdown 15.78% deeper than 14.97%" }],
  vol: [{ name: "btc_vol_gt_80", passes: false, cagr7: 54.57, why: "closed drawdown 15.78% deeper than 14.97%" }],
  strategy: [{ name: "max_breakout_20", passes: false, cagr7: 47.0, why: "7-year CAGR 47.00% not above 53.79%" }],
  combo: [
    {
      name: "regime_125_075_btc_vol_gt_80",
      passes: false,
      cagr7: 59.09,
      why: "closed drawdown 19.36% deeper than 14.97%",
    },
  ],
  engine_match: true,
};

describe("round 0.3.9 research card", () => {
  it("names the three new families in the headline", () => {
    expect(researchHeadline(report)).toBe(
      "Tested 28 ideas: 6 breakout, RSI and ADX variants, 8 regime risk scaling variants, 6 month-of-year entry filters, 3 Bitcoin volatility regime filters and 5 combinations. None passed every bar, so the rules stay the same.",
    );
    expect(researchVerdict(report)).toEqual({ tone: "wait", label: "no change" });
    expect(researchIdeasLine(report)).toContain("8 regime risk scaling variants");
    expect(researchCompare(report)).toContain("The rules stay the same.");
  });

  it("ranks the closest misses across every family", () => {
    const rows = researchClosest(report, 5);
    expect(rows.map((row) => row.name)).toEqual([
      "regime_125_075_btc_vol_gt_80",
      "regime_125_075",
      "skip_sep",
      "btc_vol_gt_80",
      "max_breakout_20",
    ]);
    expect(rows[0].text).toContain("CAGR 59.09%");
  });
});

describe("the Midnight Atelier theme list", () => {
  it("keeps the ids and order and gives every theme its own name", () => {
    expect(THEMES.map((item) => item.id)).toEqual(["wraith", "hud", "aurora", "ember", "matrix", "rgb", "daylight"]);
    expect(THEMES.map((item) => item.label)).toEqual([
      "Ledger",
      "Deep Sea",
      "Aurora",
      "Ember",
      "Phosphor",
      "RGB",
      "Day",
    ]);
    expect(THEMES[0].hint).toBe("midnight & brass · default");
    expect(THEMES[0].swatch).toEqual(["#0b0e17", "#e8b45a", "#f4ecd8"]);
    expect(THEMES[1].swatch).toEqual(["#06121c", "#ff8a5c", "#6fd3ff"]);
    expect(THEMES[4].swatch).toEqual(["#04100e", "#45e0b8", "#ffd166"]);
  });

  it("offers brass, violet and jade accents first", () => {
    expect(ACCENT_PRESETS.slice(0, 4).map((item) => item.value)).toEqual(["#e8b45a", "#9b8cff", "#5fd0a0", "#ff6b57"]);
    expect(ACCENT_PRESETS.every((item) => /^#[0-9a-f]{6}$/.test(item.value))).toBe(true);
  });
});
