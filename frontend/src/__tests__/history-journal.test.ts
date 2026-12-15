import { describe, expect, it } from "vitest";

import type { JournalEntry } from "../api";
import { filterBySearch, filterByTag } from "../pages/History";

const rows = [
  { id: 1, pnl_net: 12 },
  { id: 2, pnl_net: -4 },
  { id: 3, pnl_net: 6 },
];

function entry(trade_id: number, tags: string[]): JournalEntry {
  return { trade_id, note: "", tags, updated_ts: "2026-12-15T10:00:00Z" };
}

describe("record journal tag filter", () => {
  it("returns every row when no tag is chosen", () => {
    expect(filterByTag(rows, {}, null)).toHaveLength(3);
  });

  it("keeps only rows whose journal entry has the tag", () => {
    const journal = { "1": entry(1, ["fomo", "late"]), "3": entry(3, ["fomo"]) };
    expect(filterByTag(rows, journal, "fomo").map((row) => row.id)).toEqual([1, 3]);
    expect(filterByTag(rows, journal, "late").map((row) => row.id)).toEqual([1]);
  });

  it("returns nothing for a tag that no row carries or missing journal", () => {
    expect(filterByTag(rows, {}, "fomo")).toEqual([]);
    expect(filterByTag(rows, { "2": entry(2, ["stop"]) }, "fomo")).toEqual([]);
  });
});

describe("record search", () => {
  const table = [
    { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 12 },
    { id: 2, symbol: "ETH", side: "short", exit_reason: "stop", pnl_net: -4 },
    { id: 3, symbol: "SOL", side: "long", exit_reason: "manual", pnl_net: 6 },
  ];
  const journal = { "1": { ...entry(1, ["fomo", "late"]), note: "late entry" } };

  it("returns all rows for an empty or blank query", () => {
    expect(filterBySearch(table, journal, "")).toHaveLength(3);
    expect(filterBySearch(table, journal, "   ")).toHaveLength(3);
  });

  it("matches symbol, side, reason and number, case-insensitive", () => {
    expect(filterBySearch(table, journal, "eth").map((row) => row.id)).toEqual([2]);
    expect(filterBySearch(table, journal, "SHORT").map((row) => row.id)).toEqual([2]);
    expect(filterBySearch(table, journal, "manual").map((row) => row.id)).toEqual([3]);
    expect(filterBySearch(table, journal, "-4").map((row) => row.id)).toEqual([2]);
  });

  it("matches the journal note and tags, and needs every word typed", () => {
    expect(filterBySearch(table, journal, "late entry").map((row) => row.id)).toEqual([1]);
    expect(filterBySearch(table, journal, "fomo").map((row) => row.id)).toEqual([1]);
    expect(filterBySearch(table, journal, "late target").map((row) => row.id)).toEqual([1]);
    expect(filterBySearch(table, journal, "late eth")).toEqual([]);
    expect(filterBySearch(table, journal, "nothing")).toEqual([]);
  });
});
