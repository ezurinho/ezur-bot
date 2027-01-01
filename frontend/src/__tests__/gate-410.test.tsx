import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { GateInfo } from "../gate";
import {
  coinLine,
  holdoutCoins,
  holdoutFunding,
  nestedHeadline,
  nestedLine,
  nestedNote,
} from "../gate";
import { GateCard } from "../components/GateCard";

function gate(overrides: Partial<GateInfo> = {}): GateInfo {
  return {
    target_trades: 40,
    target_pf: 1.335,
    trades_done: 1,
    trades_left: 39,
    paper_profit_factor: 0,
    reached: false,
    pf_oos: 2.634,
    oos_trades: 223,
    holdout: {
      coins: ["ADA", "AVAX", "BNB", "DOGE", "DOT", "ETC", "LINK", "LTC", "NEAR"],
      window: { start: "2024-01-01", end: "2026-12-01", folds: ["2024", "2025", "2026"] },
      pf_oos: 1.421,
      trades: 328,
      net: 5321.5,
      max_drawdown_pct: 7.4,
      fees: 501.2,
      funding: -98.75,
      funding_files: ["ADA", "AVAX", "BNB", "DOGE", "DOT", "ETC", "LINK", "LTC", "NEAR"],
      by_coin: [
        { symbol: "ADA", trades: 40, profit_factor: 1.8, net: 1200.0, funding: -12.5 },
        { symbol: "AVAX", trades: 36, profit_factor: 0.9, net: -150.0, funding: 4.25 },
      ],
      baseline_pf_oos: 1.31,
      verdict: "confirmed",
      reason: "out-of-sample profit factor 1.421 above 1.335 and above the baseline 1.31",
    },
    nested: {
      pf_oos: 1.28,
      trades: 142,
      net: 2100.0,
      fees: 180.0,
      funding: -40.0,
      max_drawdown_pct: 9.5,
      baseline_pf_oos: 1.35,
      baseline_trades: 150,
      folds_passed: 1,
      folds_total: 3,
      verdict: "rejected",
      reason: "out-of-sample profit factor 1.28 below 1.335",
      folds: [
        { fold: "2024", chosen_id: "fast_channel", pf: 1.6, trades: 50, baseline_pf: 1.4, verdict: "accepted" },
        { fold: "2025", chosen_id: "shipped_base", pf: 0.95, trades: 48, baseline_pf: 1.3, verdict: "rejected" },
        { fold: "2026", chosen_id: "slow_wide", pf: 1.2, trades: 44, baseline_pf: 1.35, verdict: "rejected" },
      ],
    },
    verdict: "no real money: 1 of 40 paper trades closed",
    ...overrides,
  };
}

describe("round 0.41.0 holdout funding, per-coin and nested helpers", () => {
  it("writes the funding line and the per-coin lines", () => {
    const holdout = gate().holdout!;
    expect(holdoutFunding(holdout)).toBe("Funding -98.75 with 9 Binance funding files.");
    expect(holdoutFunding({ ...holdout, funding: 12.5, funding_files: [] })).toBe(
      "Funding +12.50 with no Binance funding files.",
    );
    expect(holdoutFunding({ ...holdout, funding: null, funding_files: null })).toBe(
      "Funding n/a with no Binance funding files.",
    );
    expect(holdoutCoins(holdout)).toHaveLength(2);
    expect(holdoutCoins({ ...holdout, by_coin: null })).toEqual([]);
    expect(coinLine(holdout.by_coin![0])).toBe("ADA: PF 1.80 · 40 trades · net +1,200.00 · funding -12.50");
    expect(coinLine({ symbol: "BNB", trades: null, profit_factor: null, net: null, funding: null })).toBe(
      "BNB: PF n/a · 0 trades · net n/a · funding n/a",
    );
  });

  it("writes the nested headline, numbers and note", () => {
    const nested = gate().nested!;
    expect(nestedHeadline(nested)).toBe("Nested walk-forward: rejected on 3 folds");
    expect(nestedHeadline({ ...nested, verdict: "accepted" })).toBe(
      "Nested walk-forward: accepted on 3 folds",
    );
    expect(nestedLine(nested)).toBe(
      "Profit factor 1.280 over 142 trades, net +2,100.00, baseline 1.350. 1 of 3 folds passed.",
    );
    expect(nestedNote(nested)).toContain("2024: chose fast_channel, PF 1.60 vs 1.40");
    expect(nestedNote(nested)).toContain("2025: chose shipped_base, PF 0.95 vs 1.30");
    expect(nestedNote(nested)).toContain("Base params chosen on train only");
    expect(nestedNote(nested)).toContain("No profile change.");
    expect(nestedNote(nested)).toContain("below 1.335.");
  });
});

describe("round 0.41.0 gate card with funding, per-coin breakdown and nested walk-forward", () => {
  it("shows the funding line, the per-coin list and the nested block", () => {
    const { container } = render(<GateCard gate={gate()} />);
    expect(container.querySelector("[data-gate-holdout-funding]")?.textContent).toBe(
      "Funding -98.75 with 9 Binance funding files.",
    );
    const coins = container.querySelectorAll("[data-gate-holdout-coin]");
    expect(coins).toHaveLength(2);
    expect(coins[0].getAttribute("data-gate-holdout-coin")).toBe("ADA");
    expect(coins[0].textContent).toContain("ADA: PF 1.80 · 40 trades");
    expect(container.querySelector("[data-gate-nested]")?.getAttribute("data-gate-nested-verdict")).toBe(
      "rejected",
    );
    expect(container.querySelector("[data-gate-nested-chip]")?.textContent).toBe(
      "Nested walk-forward: rejected on 3 folds",
    );
    expect(container.querySelector("[data-gate-nested-line]")?.textContent).toContain(
      "Profit factor 1.280 over 142 trades",
    );
    expect(container.querySelector("[data-gate-nested-note]")?.textContent).toContain(
      "2024: chose fast_channel",
    );
    expect(screen.getByText("The real-money gate")).toBeTruthy();
  });

  it("shows an accepted nested walk-forward and hides a missing one", () => {
    const accepted = gate();
    accepted.nested = { ...accepted.nested!, verdict: "accepted", folds_passed: 3 };
    const { container, rerender } = render(<GateCard gate={accepted} />);
    expect(container.querySelector("[data-gate-nested]")?.getAttribute("data-gate-nested-verdict")).toBe(
      "accepted",
    );
    expect(container.querySelector("[data-gate-nested-chip]")?.textContent).toBe(
      "Nested walk-forward: accepted on 3 folds",
    );
    expect(container.querySelector("[data-gate-nested-line]")?.textContent).toContain("3 of 3 folds passed");
    rerender(<GateCard gate={gate({ nested: null })} />);
    expect(container.querySelector("[data-gate-nested]")).toBeNull();
    const noCoins = gate();
    noCoins.holdout = { ...noCoins.holdout!, by_coin: [] };
    rerender(<GateCard gate={noCoins} />);
    expect(container.querySelector("[data-gate-holdout-coins]")).toBeNull();
  });
});
