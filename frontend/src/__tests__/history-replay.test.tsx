import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));

const ROW = {
  id: 5,
  symbol: "BTC",
  side: "long",
  closed_ts: "2026-12-15T10:01:00Z",
  pnl_net: 10,
  exit_reason: "target",
};

const api = vi.hoisted(() => ({
  trades: vi.fn(() => Promise.resolve([ROW])),
  tradesCsvUrl: vi.fn(() => "/api/trades/export.csv"),
  journal: vi.fn(() => Promise.resolve({ entries: {} })),
  journalInsights: vi.fn(() =>
    Promise.resolve({
      journaled: 0,
      groups: [],
      untagged: {
        tag: "untagged",
        trades: 0,
        measured: 0,
        wins: 0,
        losses: 0,
        flats: 0,
        win_rate: null,
        net_pnl: null,
        avg_r: null,
        expectancy: null,
      },
    }),
  ),
  statsCalendar: vi.fn(() => Promise.resolve({ month: "2026-12", days: [] })),
  journalExportUrl: vi.fn(() => "/api/journal/export.md"),
  tradeReplay: vi.fn(() =>
    Promise.resolve({
      available: true,
      reason: null,
      trade: {
        id: 5,
        symbol: "BTC",
        side: "long",
        units: 10,
        entry_price: 100,
        exit_price: 110,
        stop_price: 95,
        target_price: 120,
        opened_ts: "2026-12-15T08:00:00Z",
        closed_ts: "2026-12-15T10:00:00Z",
        pnl_net: 10,
        r_multiple: 2,
        exit_reason: "target",
      },
      bars: [
        {
          t: "2026-12-15T08:00:00Z",
          o: 100,
          h: 108,
          l: 98,
          c: 106,
          v: 1,
          r_close: 1.2,
          r_high: 1.6,
          r_low: -0.4,
          in_trade: true,
        },
        {
          t: "2026-12-15T09:00:00Z",
          o: 106,
          h: 112,
          l: 105,
          c: 110,
          v: 1,
          r_close: 2,
          r_high: 2.4,
          r_low: 0,
          in_trade: true,
        },
      ],
      open_index: 0,
      close_index: 1,
      padding: 0,
      risk_distance: 5,
      realized_r: 2,
      best_r: 2.4,
      worst_r: -0.4,
      bars_total: 2,
      trade_bars: 2,
      note: "The replay uses the candles while the trade was open.",
      source: "cache",
      timeframe: "4h",
      symbol: "BTC",
    }),
  ),
}));

vi.mock("../store", () => ({ useStore: () => ({ snapshot: store.snapshot }) }));
vi.mock("../api", () => ({ api }));

import { UiModeProvider } from "../mode";
import { HistoryPage } from "../pages/History";

function snapshot(): SnapshotData {
  return {
    session: {
      id: "2026-12-15:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-15T00:00:00Z",
      close_ts: "2026-12-15T23:59:00Z",
      phase: "open",
    },
    stats: { closed: { trades: 1 } },
    risk: { daily_trades: 0, limits: { initial_capital: 25000 } },
  } as unknown as SnapshotData;
}

beforeEach(() => {
  window.localStorage.clear();
  vi.clearAllMocks();
  store.snapshot = snapshot();
});

describe("History trade replay", () => {
  it("opens the replay from the journal editor and closes it again", async () => {
    const view = render(
      <UiModeProvider>
        <HistoryPage />
      </UiModeProvider>,
    );
    await waitFor(() =>
      expect(view.container.querySelector("[data-journal-open='5']")).not.toBeNull(),
    );
    fireEvent.click(view.container.querySelector("[data-journal-open='5']")!);
    const replayButton = view.container.querySelector("[data-replay-open]");
    expect(replayButton).not.toBeNull();
    expect(view.container.querySelector("[data-trade-replay]")).toBeNull();

    fireEvent.click(replayButton!);
    await waitFor(() => expect(api.tradeReplay).toHaveBeenCalledWith("5"));
    await waitFor(() =>
      expect(view.container.querySelector("[data-replay-step]")?.textContent).toContain(
        "Candle 1 of 2",
      ),
    );
    expect(view.container.querySelector("[data-trade-replay] svg")).not.toBeNull();

    fireEvent.click(view.container.querySelector("[data-replay-close]")!);
    expect(view.container.querySelector("[data-trade-replay]")).toBeNull();
  });
});
