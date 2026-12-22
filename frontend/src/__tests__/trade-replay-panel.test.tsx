import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { TradeReplaySummary } from "../api";

const api = vi.hoisted(() => ({
  tradeReplay: vi.fn(),
}));

vi.mock("../api", () => ({ api }));

import {
  REPLAY_HEIGHT,
  REPLAY_PAD,
  REPLAY_WIDTH,
  TradeReplayPanel,
  replayBestWorst,
  replayPrice,
  replayR,
  replayRange,
  replayReasonText,
  replayStepR,
  replayStepText,
  replayY,
} from "../components/TradeReplayPanel";

function bar(index: number, overrides: Partial<TradeReplaySummary["bars"][number]> = {}) {
  const base = 100 + index;
  return {
    t: `2026-01-15T${String(10 + index).padStart(2, "0")}:00:00+00:00`,
    o: base,
    h: base + 2,
    l: base - 2,
    c: base + 1,
    v: 1,
    r_close: 0.2 * index,
    r_high: 0.2 * index + 0.4,
    r_low: -0.2,
    in_trade: index >= 1 && index <= 3,
    ...overrides,
  };
}

function replay(overrides: Partial<TradeReplaySummary> = {}): TradeReplaySummary {
  return {
    available: true,
    reason: null,
    trade: {
      id: 7,
      symbol: "BTC",
      side: "long",
      units: 10,
      entry_price: 101,
      exit_price: 104,
      stop_price: 99,
      target_price: 110,
      opened_ts: "2026-01-15T11:00:00+00:00",
      closed_ts: "2026-01-15T13:00:00+00:00",
      pnl_net: 30,
      r_multiple: 1.5,
      exit_reason: "target",
    },
    bars: [bar(0), bar(1), bar(2), bar(3), bar(4)],
    open_index: 1,
    close_index: 3,
    padding: 1,
    risk_distance: 2,
    realized_r: 1.5,
    best_r: 2.4,
    worst_r: -0.4,
    bars_total: 5,
    trade_bars: 3,
    note: "The replay uses the candles while the trade was open.",
    source: "cache",
    timeframe: "4h",
    symbol: "BTC",
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("replay words", () => {
  it("prints a dash for a missing number and keeps the sign on R", () => {
    expect(replayR(1.5)).toBe("+1.50R");
    expect(replayR(-0.4)).toBe("-0.40R");
    expect(replayR(null)).toBe("—");
    expect(replayPrice(101.25)).toBe("101.25");
    expect(replayPrice(undefined)).toBe("—");
  });

  it("maps every server reason to a plain sentence", () => {
    expect(replayReasonText("no candles available")).toContain("No candles yet");
    expect(replayReasonText("uncovered")).toContain("do not reach this trade");
    expect(replayReasonText("misaligned")).toContain("different timeframe");
    expect(replayReasonText("candles are for another symbol")).toContain("another symbol");
    expect(replayReasonText("invalid trade")).toContain("cannot be replayed");
    expect(replayReasonText("something else")).toContain("cannot be replayed yet");
  });

  it("builds a padded price range and maps prices to the chart", () => {
    const bars = [bar(0), bar(1)];
    const range = replayRange(bars, [null, 120]);
    expect(range).not.toBeNull();
    expect(range!.max).toBeGreaterThan(120);
    expect(range!.min).toBeLessThan(98);
    expect(replayRange([], [])).toBeNull();
    const flat = replayRange([], [100]);
    expect(flat).toEqual({ min: 99, max: 101 });
    const yTop = replayY(range!.max, range!);
    const yBottom = replayY(range!.min, range!);
    expect(yTop).toBeCloseTo(REPLAY_PAD, 5);
    expect(yBottom).toBeCloseTo(REPLAY_HEIGHT - REPLAY_PAD, 5);
    expect(replayY(999, range!)).toBeCloseTo(REPLAY_PAD, 5);
    expect(replayY(0, range!)).toBeCloseTo(REPLAY_HEIGHT - REPLAY_PAD, 5);
  });

  it("names the step and reads the R of the current candle", () => {
    const summary = replay();
    expect(replayStepText(summary, 0)).toBe("Candle 1 of 5 · before entry · close 101.00");
    expect(replayStepText(summary, 2)).toBe("Candle 3 of 5 · in trade · close 103.00");
    expect(replayStepText(summary, 4)).toBe("Candle 5 of 5 · after exit · close 105.00");
    expect(replayStepR(summary, 2)).toBeCloseTo(0.4, 5);
    expect(replayStepR(summary, 99)).toBeCloseTo(0.8, 5);
    expect(replayStepR(replay({ bars: [] }), 0)).toBeNull();
    expect(replayBestWorst(summary)).toBe("Best +2.40R · worst -0.40R");
    expect(replayBestWorst(replay({ best_r: null, worst_r: null }))).toBe("—");
  });
});

describe("TradeReplayPanel", () => {
  it("renders nothing without a trade id", () => {
    const { container } = render(<TradeReplayPanel tradeId={null} />);
    expect(container.querySelector("[data-trade-replay]")).toBeNull();
  });

  it("shows the loading line and then the replay chart", async () => {
    api.tradeReplay.mockResolvedValue(replay());
    render(<TradeReplayPanel tradeId={7} />);
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    await waitFor(() =>
      expect(document.querySelector("[data-trade-replay] svg")).not.toBeNull(),
    );
    expect(api.tradeReplay).toHaveBeenCalledWith(7);
    expect(document.querySelectorAll("[data-replay-bar]").length).toBe(5);
    expect(document.querySelector("[data-replay-step]")?.textContent).toContain(
      "Candle 2 of 5 · in trade",
    );
    expect(document.querySelector("[data-replay-r]")?.textContent).toBe("+0.20R");
    expect(document.querySelector("[data-replay-best-worst]")?.textContent).toContain(
      "Best +2.40R",
    );
    expect(document.querySelector("[data-replay-trade]")?.textContent).toContain("entry 101.00");
  });

  it("steps with prev, next and the slider", async () => {
    api.tradeReplay.mockResolvedValue(replay());
    render(<TradeReplayPanel tradeId={7} />);
    await waitFor(() => expect(document.querySelector("[data-replay-step]")).not.toBeNull());
    const prev = document.querySelector("[data-replay-prev]") as HTMLButtonElement;
    const next = document.querySelector("[data-replay-next]") as HTMLButtonElement;
    const slider = document.querySelector("[data-replay-slider]") as HTMLInputElement;
    expect(prev.disabled).toBe(false);
    fireEvent.click(next);
    expect(document.querySelector("[data-replay-step]")?.textContent).toContain("Candle 3 of 5");
    fireEvent.click(prev);
    expect(document.querySelector("[data-replay-step]")?.textContent).toContain("Candle 2 of 5");
    fireEvent.change(slider, { target: { value: "4" } });
    expect(document.querySelector("[data-replay-step]")?.textContent).toContain(
      "Candle 5 of 5 · after exit",
    );
    expect(next.disabled).toBe(true);
  });

  it("plays through the candles and stops at the exit", async () => {
    vi.useFakeTimers();
    try {
      api.tradeReplay.mockResolvedValue(replay());
      render(<TradeReplayPanel tradeId={7} />);
      await act(async () => {
        await Promise.resolve();
      });
      const play = document.querySelector("[data-replay-play]") as HTMLButtonElement;
      fireEvent.click(play);
      expect(play.textContent).toBe("pause");
      act(() => {
        vi.advanceTimersByTime(700);
      });
      expect(document.querySelector("[data-replay-step]")?.textContent).toContain("Candle 3 of 5");
      act(() => {
        vi.advanceTimersByTime(700);
      });
      expect(document.querySelector("[data-replay-step]")?.textContent).toContain("Candle 4 of 5");
      expect(play.textContent).toBe("play");
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows the reason when the trade has no candles", async () => {
    api.tradeReplay.mockResolvedValue(
      replay({ available: false, reason: "uncovered", bars: [], open_index: null, close_index: null }),
    );
    render(<TradeReplayPanel tradeId={7} />);
    await waitFor(() =>
      expect(document.querySelector("[data-replay-unavailable]")?.textContent).toContain(
        "do not reach this trade",
      ),
    );
    expect(document.querySelector("[data-trade-replay] svg")).toBeNull();
  });

  it("shows an error line when the request fails", async () => {
    api.tradeReplay.mockRejectedValue(new Error("boom"));
    render(<TradeReplayPanel tradeId={7} />);
    await waitFor(() =>
      expect(screen.getByText("The replay could not be loaded.")).toBeInTheDocument(),
    );
  });

  it("calls onClose from the close button", async () => {
    api.tradeReplay.mockResolvedValue(replay());
    const onClose = vi.fn();
    render(<TradeReplayPanel tradeId={7} onClose={onClose} />);
    await waitFor(() => expect(document.querySelector("[data-replay-close]")).not.toBeNull());
    fireEvent.click(document.querySelector("[data-replay-close]")!);
    expect(onClose).toHaveBeenCalled();
  });

  it("keeps the chart width from the shared constants", () => {
    expect(REPLAY_WIDTH).toBeGreaterThan(REPLAY_HEIGHT);
  });
});
