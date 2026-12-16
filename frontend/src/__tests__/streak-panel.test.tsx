import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { StreakSummary } from "../api";
import {
  MIN_STREAK_SAMPLE,
  StreakPanel,
  currentStartNote,
  rateLines,
  rateText,
  spanText,
  streakText,
} from "../components/StreakPanel";

const api = vi.hoisted(() => ({
  stats: vi.fn(() => Promise.resolve({ closed: { trades: 0 }, equity: [] })),
  validation: vi.fn(() => Promise.resolve(null)),
  funnel: vi.fn(() => Promise.resolve(null)),
  trades: vi.fn(() => Promise.resolve([])),
  streaks: vi.fn(() =>
    Promise.resolve({
      trades: 6,
      measured: 6,
      flats: 0,
      unmeasured: 0,
      current: { kind: "loss", count: 2, started_ts: "2026-12-13T10:00:00Z" },
      longest_win: { count: 4, started_ts: "2026-12-10T10:00:00Z", ended_ts: "2026-12-13T10:00:00Z" },
      longest_loss: { count: 2, started_ts: "2026-12-13T10:00:00Z", ended_ts: "2026-12-14T10:00:00Z" },
      after_loss: { trades: 3, wins: 2, win_rate: 0.6667 },
      after_win: { trades: 2, wins: 1, win_rate: 0.5 },
      after_two_losses: { trades: 1, wins: 1, win_rate: 1.0 },
    }),
  ),
  statsSummaryCsvUrl: vi.fn(() => "/api/stats/summary.csv"),
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { StatsPage } from "../pages/Stats";
import { ThemeProvider } from "../theme";

function summary(overrides: Partial<StreakSummary> = {}): StreakSummary {
  return {
    trades: 0,
    measured: 0,
    flats: 0,
    unmeasured: 0,
    current: { kind: "none", count: 0, started_ts: null },
    longest_win: { count: 0, started_ts: null, ended_ts: null },
    longest_loss: { count: 0, started_ts: null, ended_ts: null },
    after_loss: { trades: 0, wins: 0, win_rate: null },
    after_win: { trades: 0, wins: 0, win_rate: null },
    after_two_losses: { trades: 0, wins: 0, win_rate: null },
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("streak words", () => {
  it("names the running streak and stays quiet without one", () => {
    expect(streakText({ kind: "loss", count: 2 })).toBe("2 losses in a row");
    expect(streakText({ kind: "win", count: 1 })).toBe("1 win in a row");
    expect(streakText({ kind: "win", count: 3 })).toBe("3 wins in a row");
    expect(streakText({ kind: "none", count: 0 })).toBe("no run");
    expect(streakText(undefined)).toBe("no run");
    expect(currentStartNote({ kind: "loss", count: 2, started_ts: "2026-12-13T10:00:00Z" })).toBe(
      "since 2026-12-13",
    );
    expect(currentStartNote({ kind: "none", count: 0, started_ts: null })).toBe(
      "no closed trades yet",
    );
  });

  it("prints a span with its dates and a dash without one", () => {
    expect(
      spanText({ count: 4, started_ts: "2026-12-10T10:00:00Z", ended_ts: "2026-12-13T10:00:00Z" }),
    ).toBe("4 in a row · 2026-12-10 to 2026-12-13");
    expect(spanText({ count: 1, started_ts: "2026-12-10T10:00:00Z", ended_ts: "2026-12-10T10:00:00Z" })).toBe(
      "1 in a row · 2026-12-10",
    );
    expect(spanText({ count: 0, started_ts: null, ended_ts: null })).toBe("—");
  });
});

describe("conditional rates", () => {
  it("never invents a rate or a win count from a missing sample", () => {
    const lines = rateLines(summary());
    expect(lines.map((line) => line.key)).toEqual(["after_loss", "after_two_losses", "after_win"]);
    for (const line of lines) {
      expect(line.trades).toBe(0);
      expect(line.rate).toBeNull();
      expect(line.ready).toBe(false);
      expect(rateText(line)).toBe("—");
    }
  });

  it("marks a rate below the sample floor as small", () => {
    const lines = rateLines(
      summary({
        after_loss: { trades: 3, wins: 1, win_rate: 0.3333 },
        after_two_losses: { trades: MIN_STREAK_SAMPLE, wins: 2, win_rate: 0.4 },
        after_win: { trades: 1, wins: 0, win_rate: 0 },
      }),
    );
    const loss = lines.find((line) => line.key === "after_loss");
    const two = lines.find((line) => line.key === "after_two_losses");
    const win = lines.find((line) => line.key === "after_win");
    expect(loss && rateText(loss)).toBe("33% · 3 closes · small sample");
    expect(two && rateText(two)).toBe("40% · 5 closes");
    expect(two?.ready).toBe(true);
    expect(win && rateText(win)).toBe("0% · 1 close · small sample");
  });
});

describe("StreakPanel", () => {
  it("renders the current run, the longest runs and the three rates", () => {
    render(
      <StreakPanel
        summary={summary({
          trades: 6,
          measured: 6,
          current: { kind: "loss", count: 2, started_ts: "2026-12-13T10:00:00Z" },
          longest_win: { count: 4, started_ts: "2026-12-10T10:00:00Z", ended_ts: "2026-12-13T10:00:00Z" },
          longest_loss: { count: 2, started_ts: "2026-12-13T10:00:00Z", ended_ts: "2026-12-14T10:00:00Z" },
          after_loss: { trades: 3, wins: 2, win_rate: 0.6667 },
        })}
      />,
    );
    expect(screen.getByText("Streaks and behaviour")).toBeInTheDocument();
    expect(screen.getByText("2 losses in a row")).toBeInTheDocument();
    expect(screen.getByText("since 2026-12-13")).toBeInTheDocument();
    expect(screen.getByText("4 in a row · 2026-12-10 to 2026-12-13")).toBeInTheDocument();
    expect(screen.getByText("2 in a row · 2026-12-13 to 2026-12-14")).toBeInTheDocument();
    expect(document.querySelector("[data-streak-rate='after_loss']")?.textContent).toContain(
      "67% · 3 closes · small sample",
    );
    expect(document.querySelector("[data-streak-measured]")?.textContent).toContain("6 measured");
  });

  it("says when the streaks could not be loaded", () => {
    render(<StreakPanel summary={null} error />);
    expect(screen.getByText("Streaks could not be loaded.")).toBeInTheDocument();
  });
});

describe("Statistics page wiring", () => {
  it("shows the export summary link and loads the streak card on Performance", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    const link = document.querySelector("[data-stats-summary-csv]");
    expect(link?.getAttribute("href")).toBe("/api/stats/summary.csv");
    expect(link?.getAttribute("download")).toBe("ezur-summary.csv");
    await waitFor(() => expect(api.streaks).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Performance" }));
    await waitFor(() => expect(document.querySelector("[data-streaks]")).not.toBeNull());
    expect(document.querySelector("[data-streaks]")?.textContent).toContain("2 losses in a row");
  });
});
