import { describe, expect, it } from "vitest";

import type { JournalEntry } from "../api";
import { normalizeTag, renameTagInEntries, renameTagInList, TAG_MAX } from "../journalTags";

function entry(trade_id: number, tags: string[]): JournalEntry {
  return { trade_id, note: "", tags, updated_ts: "2026-12-15T10:00:00Z" };
}

describe("journal tag rename helpers", () => {
  it("normalizes like the server: trims and lowercases", () => {
    expect(normalizeTag("  FOMO ")).toBe("fomo");
    expect(normalizeTag("Break Out")).toBe("break out");
    expect(normalizeTag("   ")).toBe("");
    expect(TAG_MAX).toBe(24);
  });

  it("renames in place and keeps the other tags in order", () => {
    expect(renameTagInList(["fomo", "late"], "fomo", "fear")).toEqual(["fear", "late"]);
  });

  it("merges into a tag already present instead of repeating it", () => {
    expect(renameTagInList(["fomo", "late"], "fomo", "late")).toEqual(["late"]);
    expect(renameTagInList(["late", "fomo"], "fomo", "late")).toEqual(["late"]);
    expect(renameTagInList(["fomo"], "fomo", "fomo")).toEqual(["fomo"]);
  });

  it("leaves a list without the old tag untouched", () => {
    expect(renameTagInList(["plan"], "fomo", "fear")).toEqual(["plan"]);
    expect(renameTagInList([], "fomo", "fear")).toEqual([]);
  });

  it("rewrites only the entries that carry the old tag", () => {
    const journal = {
      "1": entry(1, ["fomo", "late"]),
      "2": entry(2, ["plan"]),
      "3": entry(3, ["fomo"]),
    };
    const { entries, changed } = renameTagInEntries(journal, "fomo", "fear");
    expect(changed).toBe(2);
    expect(entries["1"].tags).toEqual(["fear", "late"]);
    expect(entries["3"].tags).toEqual(["fear"]);
    // The untouched entry keeps the same object, so React sees no change.
    expect(entries["2"]).toBe(journal["2"]);
    expect(journal["1"].tags).toEqual(["fomo", "late"]);
  });

  it("reports zero changes when the tag is absent", () => {
    const journal = { "1": entry(1, ["plan"]) };
    const { entries, changed } = renameTagInEntries(journal, "ghost", "fear");
    expect(changed).toBe(0);
    expect(entries["1"]).toEqual(journal["1"]);
  });
});
