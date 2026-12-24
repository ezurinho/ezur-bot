import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { JournalDigest } from "../api";
import type { SnapshotData as StoreSnapshot } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));

const ROWS = [
  {
    id: 5,
    symbol: "BTC",
    side: "long",
    closed_ts: "2026-12-24T10:01:00Z",
    pnl_net: 575,
    r_multiple: 2.3,
    exit_reason: "target",
  },
  {
    id: 4,
    symbol: "ETH",
    side: "short",
    closed_ts: "2026-12-24T08:00:00Z",
    pnl_net: -250,
    r_multiple: -1,
    exit_reason: "stop",
  },
  {
    id: 3,
    symbol: "SOL",
    side: "long",
    closed_ts: "2026-12-22T12:00:00Z",
    pnl_net: 300,
    r_multiple: 1.5,
    exit_reason: "target",
  },
];

const ENTRY_5 = {
  trade_id: 5,
  symbol: "BTC",
  side: "long",
  opened_ts: "2026-12-24T06:00:00Z",
  closed_ts: "2026-12-24T10:01:00Z",
  r_multiple: 2.3,
  pnl_net: 575,
  exit_reason: "target",
  note: "clean breakout, held to target",
  tags: ["breakout"],
};

const ENTRY_4 = {
  trade_id: 4,
  symbol: "ETH",
  side: "short",
  opened_ts: "2026-12-24T05:00:00Z",
  closed_ts: "2026-12-24T08:00:00Z",
  r_multiple: -1,
  pnl_net: -250,
  exit_reason: "stop",
  note: "entered too early",
  tags: ["early", "mistake"],
};

const ENTRY_3 = {
  trade_id: 3,
  symbol: "SOL",
  side: "long",
  opened_ts: "2026-12-22T09:00:00Z",
  closed_ts: "2026-12-22T12:00:00Z",
  r_multiple: 1.5,
  pnl_net: 300,
  exit_reason: "target",
  note: "",
  tags: ["breakout"],
};

const GROUP_BREAKOUT = {
  tag: "breakout",
  trades: 2,
  measured: 2,
  wins: 2,
  losses: 0,
  flats: 0,
  win_rate: 1,
  net_pnl: 875,
  avg_r: 1.9,
  expectancy: 437.5,
};

const GROUP_EARLY = {
  tag: "early",
  trades: 1,
  measured: 1,
  wins: 0,
  losses: 1,
  flats: 0,
  win_rate: 0,
  net_pnl: -250,
  avg_r: -1,
  expectancy: -250,
};

const DIGEST: JournalDigest = {
  entries: [ENTRY_5, ENTRY_4, ENTRY_3],
  days: [
    {
      date: "2026-12-24",
      trades: 2,
      measured: 2,
      wins: 1,
      losses: 1,
      flats: 0,
      win_rate: 0.5,
      net_pnl: 325,
      avg_r: 0.65,
      notes: 2,
      entries: [ENTRY_5, ENTRY_4],
    },
    {
      date: "2026-12-22",
      trades: 1,
      measured: 1,
      wins: 1,
      losses: 0,
      flats: 0,
      win_rate: 1,
      net_pnl: 300,
      avg_r: 1.5,
      notes: 1,
      entries: [ENTRY_3],
    },
  ],
  weeks: [
    {
      week_start: "2026-12-21",
      week_end: "2026-12-27",
      trades: 3,
      measured: 3,
      wins: 2,
      losses: 1,
      flats: 0,
      win_rate: 0.6667,
      net_pnl: 625,
      avg_r: 0.9333,
      notes: 3,
    },
  ],
  totals: {
    trades: 3,
    measured: 3,
    wins: 2,
    losses: 1,
    flats: 0,
    win_rate: 0.6667,
    net_pnl: 625,
    avg_r: 0.9333,
    journaled: 3,
    notes: 2,
  },
  tags: [GROUP_BREAKOUT, GROUP_EARLY],
};

const EMPTY_DIGEST: JournalDigest = {
  entries: [],
  days: [],
  weeks: [],
  totals: {
    trades: 0,
    measured: 0,
    wins: 0,
    losses: 0,
    flats: 0,
    win_rate: null,
    net_pnl: null,
    avg_r: null,
    journaled: 0,
    notes: 0,
  },
  tags: [],
};

const api = vi.hoisted(() => ({
  trades: vi.fn(() => Promise.resolve(ROWS)),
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
  journalDigest: vi.fn(() => Promise.resolve(DIGEST)),
  statsCalendar: vi.fn(() => Promise.resolve({ month: "2026-12", days: [] })),
  journalExportUrl: vi.fn(() => "/api/journal/export.md"),
  saveJournal: vi.fn((tradeId: number, entry: { note: string; tags: string[] }) =>
    Promise.resolve({
      trade_id: tradeId,
      note: entry.note,
      tags: entry.tags,
      updated_ts: "2026-12-24T11:00:00Z",
    }),
  ),
  clearJournal: vi.fn((tradeId: number) =>
    Promise.resolve({ trade_id: tradeId, note: "", tags: [], updated_ts: "2026-12-24T11:00:00Z" }),
  ),
  renameJournalTag: vi.fn((from: string, to: string) => Promise.resolve({ from, to, updated: 1 })),
}));

vi.mock("../store", () => ({ useStore: () => ({ snapshot: store.snapshot }) }));
vi.mock("../api", () => ({ api }));

import { UiModeProvider } from "../mode";
import { HistoryPage } from "../pages/History";
import {
  digestDayLabel,
  digestDayLine,
  digestEmptyText,
  digestEntryLine,
  digestHeadline,
  digestMoney,
  digestNoteCount,
  digestR,
  digestTagChip,
  digestTotalsLine,
  digestWeekLine,
  digestWeekRange,
} from "../journalDigest";

function snapshot(): StoreSnapshot {
  return {
    session: {
      id: "2026-12-24:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-24T00:00:00Z",
      close_ts: "2026-12-24T23:59:00Z",
      phase: "open",
    },
    stats: { closed: { trades: 3 } },
    risk: { daily_trades: 0, limits: { initial_capital: 25000 } },
  } as unknown as StoreSnapshot;
}

beforeEach(() => {
  window.localStorage.clear();
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.journalDigest.mockImplementation(() => Promise.resolve(DIGEST));
});

async function openJournalTab() {
  const view = render(
    <UiModeProvider>
      <HistoryPage />
    </UiModeProvider>,
  );
  const tab = Array.from(view.container.querySelectorAll("[role='tab']")).find(
    (button) => button.textContent === "Journal",
  ) as HTMLButtonElement;
  expect(tab).toBeTruthy();
  fireEvent.click(tab);
  await waitFor(() => expect(view.container.querySelector("[data-journal-digest]")).not.toBeNull());
  return view;
}

describe("journal digest helpers", () => {
  it("labels days and weeks in UTC", () => {
    expect(digestDayLabel("2026-12-24")).toBe("Thu, Dec 24");
    expect(digestDayLabel("2026-12-21")).toBe("Mon, Dec 21");
    expect(digestWeekRange("2026-12-21", "2026-12-27")).toBe("Dec 21 to Dec 27");
    expect(digestWeekRange("2026-12-28", "2027-01-03")).toBe("Dec 28 to Jan 3");
    expect(digestDayLabel("not-a-day")).toBe("not-a-day");
  });

  it("formats money, R and counts with a sign only when positive", () => {
    expect(digestMoney(575)).toBe("+575.00");
    expect(digestMoney(-250)).toBe("-250.00");
    expect(digestMoney(0)).toBe("0.00");
    expect(digestMoney(null)).toBe("—");
    expect(digestR(2.3)).toBe("+2.30R");
    expect(digestR(-1)).toBe("-1.00R");
    expect(digestR(null)).toBe("—");
    expect(digestNoteCount(1)).toBe("1 note");
    expect(digestNoteCount(3)).toBe("3 notes");
  });

  it("writes the totals, day, week, entry and tag lines", () => {
    expect(digestHeadline(DIGEST.totals)).toBe("2 notes on 3 journaled trades");
    expect(digestHeadline({ ...DIGEST.totals, journaled: 0, notes: 0 })).toBe("no notes yet");
    expect(digestTotalsLine(DIGEST.totals)).toBe(
      "3 closed trades · net +625.00 · win rate 67% · avg +0.93R",
    );
    expect(digestTotalsLine(EMPTY_DIGEST.totals)).toBe("No closed trades in this period yet.");
    expect(digestDayLine(DIGEST.days[0])).toBe(
      "2 trades · 1 win · 1 loss · net +325.00 · avg +0.65R",
    );
    expect(digestDayLine({ ...DIGEST.days[1], measured: 0, win_rate: null, net_pnl: null, avg_r: null })).toBe(
      "1 trade · no result yet",
    );
    expect(digestWeekLine(DIGEST.weeks[0])).toBe(
      "Dec 21 to Dec 27 · 3 trades · net +625.00 · win rate 67% · 3 notes",
    );
    expect(digestEntryLine(ENTRY_5)).toBe("BTC buy · +2.30R · +575.00 · target");
    expect(digestEntryLine(ENTRY_4)).toBe("ETH sell · -1.00R · -250.00 · stop");
    expect(digestEntryLine({ ...ENTRY_3, exit_reason: "session_close" })).toBe(
      "SOL buy · +1.50R · +300.00 · end of the day",
    );
    expect(digestTagChip(GROUP_BREAKOUT)).toBe("breakout · 2 trades · +875.00");
    expect(digestEmptyText(DIGEST.totals)).toBe(
      "No notes in this period yet. Add a note to a trade in Trades and it shows up here.",
    );
    expect(digestEmptyText(EMPTY_DIGEST.totals)).toBe("No closed trades in this period yet.");
  });
});

describe("journal digest tab", () => {
  it("shows totals, tags, weeks, days, notes and tags from the digest", async () => {
    const view = await openJournalTab();
    expect(api.journalDigest).toHaveBeenCalledWith({ start: undefined });
    expect(view.container.querySelector("[data-journal-digest-count]")?.textContent).toBe(
      "2 notes on 3 journaled trades",
    );
    expect(view.container.querySelector("[data-journal-digest-totals]")?.textContent).toBe(
      "3 closed trades · net +625.00 · win rate 67% · avg +0.93R",
    );
    expect(view.container.querySelector("[data-journal-digest-tag='breakout']")?.textContent).toBe(
      "breakout · 2 trades · +875.00",
    );
    expect(view.container.querySelector("[data-journal-digest-week='2026-12-21']")?.textContent).toBe(
      "Dec 21 to Dec 27 · 3 trades · net +625.00 · win rate 67% · 3 notes",
    );
    const day = view.container.querySelector("[data-journal-digest-day='2026-12-24']");
    expect(day).not.toBeNull();
    expect(day?.querySelector("[data-journal-digest-day-line]")?.textContent).toBe(
      "2 trades · 1 win · 1 loss · net +325.00 · avg +0.65R",
    );
    expect(day?.querySelector("[data-journal-digest-day-notes]")?.textContent).toBe("2 notes");
    const entry5 = day?.querySelector("[data-journal-digest-entry='5']");
    expect(entry5?.querySelector("[data-journal-digest-entry-line]")?.textContent).toBe(
      "BTC buy · +2.30R · +575.00 · target",
    );
    expect(entry5?.querySelector("[data-journal-digest-note]")?.textContent).toBe(
      "clean breakout, held to target",
    );
    expect(entry5?.querySelector("[data-journal-digest-entry-tag='breakout']")?.textContent).toBe(
      "breakout",
    );
    const entry4 = day?.querySelector("[data-journal-digest-entry='4']");
    expect(entry4?.querySelector("[data-journal-digest-note]")?.textContent).toBe("entered too early");
    expect(
      Array.from(entry4?.querySelectorAll("[data-journal-digest-entry-tag]") ?? []).map(
        (tag) => tag.textContent,
      ),
    ).toEqual(["early", "mistake"]);
    // The third day has a tag but no note: the entry line shows and the note stays out.
    const entry3 = view.container.querySelector("[data-journal-digest-entry='3']");
    expect(entry3?.querySelector("[data-journal-digest-note]")).toBeNull();
    expect(entry3?.querySelector("[data-journal-digest-entry-tag='breakout']")).not.toBeNull();
    expect(view.container.querySelector("[data-journal-digest-empty]")).toBeNull();
  });

  it("jumps from a day to the Trades tab filtered by that day", async () => {
    const view = await openJournalTab();
    fireEvent.click(view.container.querySelector("[data-journal-digest-day-open='2026-12-24']")!);
    await waitFor(() => expect(view.container.querySelector("[data-journal-digest]")).toBeNull());
    await waitFor(() =>
      expect(view.container.querySelectorAll("table.dynamic-table tbody tr").length).toBe(2),
    );
    expect(view.container.querySelector("[data-journal-digest]")).toBeNull();
  });

  it("shows the empty text when the period has no closed trades", async () => {
    api.journalDigest.mockImplementation(() => Promise.resolve(EMPTY_DIGEST));
    const view = await openJournalTab();
    expect(view.container.querySelector("[data-journal-digest-empty]")?.textContent).toBe(
      "No closed trades in this period yet.",
    );
    expect(view.container.querySelector("[data-journal-digest-days]")).toBeNull();
    expect(view.container.querySelector("[data-journal-digest-weeks]")).toBeNull();
    expect(view.container.querySelector("[data-journal-digest-tags]")).toBeNull();
  });

  it("shows the hint when there are trades but no notes yet", async () => {
    const noNotes: JournalDigest = {
      ...DIGEST,
      entries: [],
      days: DIGEST.days.map((day) => ({ ...day, notes: 0, entries: [] })),
      weeks: DIGEST.weeks.map((week) => ({ ...week, notes: 0 })),
      totals: { ...DIGEST.totals, journaled: 0, notes: 0 },
      tags: [],
    };
    api.journalDigest.mockImplementation(() => Promise.resolve(noNotes));
    const view = await openJournalTab();
    expect(view.container.querySelector("[data-journal-digest-count]")?.textContent).toBe(
      "no notes yet",
    );
    expect(view.container.querySelector("[data-journal-digest-empty]")?.textContent).toBe(
      "No notes in this period yet. Add a note to a trade in Trades and it shows up here.",
    );
    // The day numbers still show without notes.
    expect(view.container.querySelector("[data-journal-digest-day='2026-12-24']")).not.toBeNull();
    expect(view.container.querySelector("[data-journal-digest-entry]")).toBeNull();
  });

  it("reloads the digest after a note is saved", async () => {
    const view = render(
      <UiModeProvider>
        <HistoryPage />
      </UiModeProvider>,
    );
    await waitFor(() =>
      expect(view.container.querySelector("[data-journal-open='5']")).not.toBeNull(),
    );
    const calls = api.journalDigest.mock.calls.length;
    fireEvent.click(view.container.querySelector("[data-journal-open='5']")!);
    fireEvent.change(view.container.querySelector("[data-journal-note]")!, {
      target: { value: "held to target" },
    });
    fireEvent.click(view.container.querySelector("[data-journal-save]")!);
    await waitFor(() => expect(api.saveJournal).toHaveBeenCalled());
    await waitFor(() => expect(api.journalDigest.mock.calls.length).toBeGreaterThan(calls));
  });

  it("caps the day list and says how many days are hidden", async () => {
    const manyDays = Array.from({ length: 35 }, (_, index) => {
      const date = new Date(Date.UTC(2026, 11, 24 - index)).toISOString().slice(0, 10);
      return { ...DIGEST.days[0], date, notes: 0, entries: [] };
    });
    api.journalDigest.mockImplementation(() => Promise.resolve({ ...DIGEST, days: manyDays }));
    const view = await openJournalTab();
    expect(view.container.querySelectorAll("[data-journal-digest-day]").length).toBe(30);
    expect(view.container.querySelector("[data-journal-digest-days-more]")?.textContent).toBe(
      "newest 30 of 35 days shown",
    );
  });
});
