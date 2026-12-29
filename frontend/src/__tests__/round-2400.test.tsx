import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  familyCagr,
  familyStatus,
  filterRounds,
  roundDetailLine,
  roundMatches,
  uniqueFamilies,
} from "../researchHistory";
import { ResearchHistoryPanel } from "../components/ResearchHistoryPanel";
import type { ResearchHistoryInfo, ResearchHistoryRound } from "../types";

const ROUNDS: ResearchHistoryRound[] = [
  {
    round: "0.23.0",
    tested: 12,
    passed: 0,
    ship: false,
    decision: "baseline",
    reason: "no proposal passed every bar; the strategy stays as in round 0.6.0",
    baseline_cagr7: 58.13,
    best: { family: "moon", name: "Moon phase", source: "probe", passes: false, cagr7: 37.34, why: "failed cagr7" },
    families: [
      { family: "moon", name: "Moon phase", source: "probe", passes: false, cagr7: 37.34, why: "failed cagr7" },
      { family: "pivot", name: "Daily pivot", source: "probe", passes: false, cagr7: 35.87, why: "failed cagr7" },
    ],
    prior_trials: 270,
    seeded: 218,
  },
  {
    round: "0.24.0",
    tested: 12,
    passed: 0,
    ship: false,
    decision: "baseline",
    reason: "research only: no proposal passed every bar; the paper test strategy stays as it is",
    baseline_cagr7: 58.13,
    best: { family: "frama", name: "FRAMA slope", source: "probe", passes: false, cagr7: 36.12, why: "failed cagr7" },
    families: [
      { family: "frama", name: "FRAMA slope", source: "probe", passes: false, cagr7: 36.12, why: "failed cagr7" },
      { family: "opex", name: "Options expiration week", source: "probe", passes: false, cagr7: 34.5, why: "failed closed_dd" },
    ],
    prior_trials: 282,
    seeded: 230,
  },
];

const api = vi.hoisted(() => ({
  researchHistory: vi.fn(async (): Promise<ResearchHistoryInfo> => ({
    available: true,
    count: 2,
    tested: 24,
    passed: 0,
    best_round: "0.24.0",
    best_family: { family: "frama", name: "FRAMA slope", source: "probe", passes: false, cagr7: 36.12, why: "x" },
    rounds: ROUNDS,
    note: "In-sample research, not a promise. The forward test stays the gate.",
  })),
}));

vi.mock("../api", () => ({ api }));

beforeEach(() => {
  vi.clearAllMocks();
});

describe("research history helpers", () => {
  it("filters rounds by family, name, source, decision or round", () => {
    expect(filterRounds(ROUNDS, "").length).toBe(2);
    expect(filterRounds(ROUNDS, "frama").map((item) => item.round)).toEqual(["0.24.0"]);
    expect(filterRounds(ROUNDS, "moon").map((item) => item.round)).toEqual(["0.23.0"]);
    expect(filterRounds(ROUNDS, "0.23").map((item) => item.round)).toEqual(["0.23.0"]);
    expect(filterRounds(ROUNDS, "probe").length).toBe(2);
    expect(filterRounds(ROUNDS, "zzz")).toEqual([]);
    expect(roundMatches(ROUNDS[0], "  PIVOT ")).toBe(true);
  });

  it("lists the unique families across rounds", () => {
    expect(uniqueFamilies(ROUNDS)).toEqual(["frama", "moon", "opex", "pivot"]);
    expect(uniqueFamilies([])).toEqual([]);
  });

  it("formats the family status, CAGR and round detail line", () => {
    expect(familyStatus(ROUNDS[0].families[0])).toBe("Failed");
    expect(familyStatus({ ...ROUNDS[0].families[0], passes: true })).toBe("Passed");
    expect(familyCagr(ROUNDS[1].families[0])).toBe("36.12%");
    expect(roundDetailLine(ROUNDS[1])).toBe("12 tested · 0 passed · 282 prior trials · 230 ideas in memory");
    expect(roundDetailLine({ ...ROUNDS[1], prior_trials: 0, seeded: 0 })).toBe("12 tested · 0 passed");
  });
});

describe("research history drill-down", () => {
  it("opens a round to show every family it tested", async () => {
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.querySelector("[data-research-round='0.24.0']")).not.toBeNull());
    expect(view.container.querySelector("[data-research-unique]")?.textContent).toContain(
      "4 unique families tested across 2 rounds",
    );
    expect(view.container.querySelector("[data-research-detail='0.24.0']")).toBeNull();
    const toggle = view.container.querySelector("[data-research-toggle='0.24.0']") as HTMLElement;
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(toggle);
    const detail = view.container.querySelector("[data-research-detail='0.24.0']");
    expect(detail).not.toBeNull();
    expect(detail?.textContent).toContain("12 tested · 0 passed · 282 prior trials · 230 ideas in memory");
    expect(detail?.textContent).toContain("research only");
    expect(detail?.textContent).toContain("FRAMA slope");
    expect(detail?.textContent).toContain("Failed");
    expect(detail?.textContent).toContain("36.12%");
    expect(detail?.textContent).toContain("failed cagr7");
    expect(detail?.querySelectorAll("[data-research-family]").length).toBe(2);
    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(toggle);
    expect(view.container.querySelector("[data-research-detail='0.24.0']")).toBeNull();
  });

  it("expands and collapses every visible round", async () => {
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.querySelector("[data-research-toggle-all]")).not.toBeNull());
    const all = view.container.querySelector("[data-research-toggle-all]") as HTMLElement;
    expect(all.textContent).toBe("Expand all");
    fireEvent.click(all);
    expect(view.container.querySelectorAll("[data-research-detail]").length).toBe(2);
    expect(all.textContent).toBe("Collapse all");
    fireEvent.click(all);
    expect(view.container.querySelectorAll("[data-research-detail]").length).toBe(0);
    expect(all.textContent).toBe("Expand all");
  });

  it("filters the rounds and says when nothing matches", async () => {
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.querySelector("[data-research-filter]")).not.toBeNull());
    const input = view.container.querySelector("[data-research-filter]") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "opex" } });
    expect(view.container.querySelector("[data-research-round='0.24.0']")).not.toBeNull();
    expect(view.container.querySelector("[data-research-round='0.23.0']")).toBeNull();
    fireEvent.click(view.container.querySelector("[data-research-toggle='0.24.0']") as HTMLElement);
    expect(view.container.querySelector("[data-research-detail='0.24.0']")?.textContent).toContain(
      "Options expiration week",
    );
    fireEvent.change(input, { target: { value: "zzz" } });
    expect(view.container.querySelector("[data-research-empty]")?.textContent).toContain("No round matches");
    expect(view.container.querySelector("[data-research-round='0.24.0']")).toBeNull();
  });

  it("says when a round has no family detail", async () => {
    api.researchHistory.mockResolvedValueOnce({
      available: true,
      count: 1,
      tested: 1,
      passed: 0,
      best_round: "0.4.0",
      best_family: null,
      rounds: [
        {
          round: "0.4.0",
          tested: 1,
          passed: 0,
          ship: false,
          decision: "baseline",
          reason: "no proposal passed every bar",
          baseline_cagr7: 40.0,
          best: null,
          families: [],
          prior_trials: 0,
          seeded: 0,
        },
      ],
    });
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.querySelector("[data-research-toggle='0.4.0']")).not.toBeNull());
    expect(view.container.querySelector("[data-research-unique]")).toBeNull();
    fireEvent.click(view.container.querySelector("[data-research-toggle='0.4.0']") as HTMLElement);
    expect(view.container.querySelector("[data-research-detail='0.4.0']")?.textContent).toContain(
      "No family detail in this report.",
    );
  });
});
