import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));

const ROW = { id: 5, symbol: "BTC", side: "long", closed_ts: "2026-12-15T10:01:00Z", pnl_net: 10, exit_reason: "target" };

const api = vi.hoisted(() => ({
  trades: vi.fn(() => Promise.resolve([ROW])),
  tradesCsvUrl: vi.fn(() => "/api/trades/export.csv"),
  journal: vi.fn(() =>
    Promise.resolve({
      entries: {
        "5": { trade_id: 5, note: "late entry", tags: ["fomo", "late"], updated_ts: "2026-12-15T11:00:00Z" },
      },
    }),
  ),
  journalInsights: vi.fn(() =>
    Promise.resolve({
      journaled: 1,
      groups: [
        {
          tag: "fomo",
          trades: 1,
          measured: 1,
          wins: 1,
          losses: 0,
          flats: 0,
          win_rate: 1,
          net_pnl: 10,
          avg_r: 1,
          expectancy: 10,
        },
        {
          tag: "late",
          trades: 1,
          measured: 1,
          wins: 1,
          losses: 0,
          flats: 0,
          win_rate: 1,
          net_pnl: 10,
          avg_r: 1,
          expectancy: 10,
        },
      ],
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
  renameJournalTag: vi.fn((from: string, to: string) => Promise.resolve({ from, to, updated: 1 })),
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

async function renderPage() {
  const view = render(
    <UiModeProvider>
      <HistoryPage />
    </UiModeProvider>,
  );
  await waitFor(() =>
    expect(view.container.querySelector("[data-insight-rename='fomo']")).not.toBeNull(),
  );
  return view;
}

describe("journal tag rename", () => {
  it("renames a tag through the API and reports how many trades moved", async () => {
    const view = await renderPage();
    const insightsCalls = api.journalInsights.mock.calls.length;

    fireEvent.click(view.container.querySelector("[data-insight-rename='fomo']")!);
    const input = view.container.querySelector("[data-tag-rename-input]") as HTMLInputElement;
    expect(input).not.toBeNull();
    // Nothing typed yet: saving is disabled instead of sending an empty tag.
    expect((view.container.querySelector("[data-tag-rename-save]") as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(input, { target: { value: " Fear " } });
    const save = view.container.querySelector("[data-tag-rename-save]") as HTMLButtonElement;
    expect(save.disabled).toBe(false);
    fireEvent.click(save);

    await waitFor(() => expect(api.renameJournalTag).toHaveBeenCalledWith("fomo", "fear"));
    await waitFor(() =>
      expect(view.container.querySelector("[data-tag-rename-note]")?.textContent).toBe(
        "renamed fomo to fear on 1 trade",
      ),
    );
    expect(view.container.querySelector("[data-tag-rename]")).toBeNull();
    // The insights table reloads with the new tag name.
    expect(api.journalInsights.mock.calls.length).toBeGreaterThan(insightsCalls);
  });

  it("keeps the save disabled when the name does not change", async () => {
    const view = await renderPage();
    fireEvent.click(view.container.querySelector("[data-insight-rename='fomo']")!);
    const input = view.container.querySelector("[data-tag-rename-input]") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "FOMO" } });
    expect((view.container.querySelector("[data-tag-rename-save]") as HTMLButtonElement).disabled).toBe(true);
    expect(api.renameJournalTag).not.toHaveBeenCalled();
  });

  it("cancels with Escape without touching the server", async () => {
    const view = await renderPage();
    fireEvent.click(view.container.querySelector("[data-insight-rename='fomo']")!);
    const input = view.container.querySelector("[data-tag-rename-input]") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "fear" } });
    fireEvent.keyDown(input, { key: "Escape" });
    expect(view.container.querySelector("[data-tag-rename]")).toBeNull();
    expect(api.renameJournalTag).not.toHaveBeenCalled();
  });

  it("shows the server error and keeps the editor open", async () => {
    api.renameJournalTag.mockRejectedValueOnce(new Error("422: the new tag must differ from the old one"));
    const view = await renderPage();
    fireEvent.click(view.container.querySelector("[data-insight-rename='fomo']")!);
    const input = view.container.querySelector("[data-tag-rename-input]") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "fear" } });
    fireEvent.click(view.container.querySelector("[data-tag-rename-save]")!);
    await waitFor(() =>
      expect(view.container.querySelector("[data-tag-rename-error]")?.textContent).toBe(
        "422: the new tag must differ from the old one",
      ),
    );
    expect(view.container.querySelector("[data-tag-rename]")).not.toBeNull();
  });
});
