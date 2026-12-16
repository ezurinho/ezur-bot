import type { JournalEntry } from "./api";

/** Same cap the server enforces on a journal tag. */
export const TAG_MAX = 24;

/** A tag as the server stores it: trimmed, lowercase. */
export function normalizeTag(raw: string): string {
  return raw.trim().toLowerCase();
}

/**
 * Replace `from` with `to` in one tag list, keeping order and dropping
 * repeats. Renaming into a tag the entry already carries merges the two: the
 * list only stays the same length or shrinks, so the five-tag cap still holds.
 */
export function renameTagInList(tags: string[], from: string, to: string): string[] {
  const renamed: string[] = [];
  for (const tag of tags) {
    const value = tag === from ? to : tag;
    if (value && !renamed.includes(value)) renamed.push(value);
  }
  return renamed;
}

/**
 * Rewrite the journal map after a tag rename. An entry whose tags did not
 * change keeps its object, so React sees the same reference for it.
 */
export function renameTagInEntries(
  journal: Record<string, JournalEntry>,
  from: string,
  to: string,
): { entries: Record<string, JournalEntry>; changed: number } {
  let changed = 0;
  const entries: Record<string, JournalEntry> = {};
  for (const [id, entry] of Object.entries(journal)) {
    const tags = entry.tags ?? [];
    const renamed = renameTagInList(tags, from, to);
    const same = renamed.length === tags.length && renamed.every((tag, index) => tag === tags[index]);
    if (same) {
      entries[id] = entry;
      continue;
    }
    entries[id] = { ...entry, tags: renamed };
    changed += 1;
  }
  return { entries, changed };
}
