/**
 * When the update chip looks for a new release again.
 *
 * The check runs when the app opens, every ten minutes, and when the window
 * regains focus or the tab becomes visible — but a burst of focus events must
 * not hammer the GitHub API, so two checks are always at least one minute
 * apart. Pure so the timing is tested without timers.
 */
export const UPDATE_INTERVAL_MS = 10 * 60 * 1000;
export const UPDATE_MIN_GAP_MS = 60 * 1000;

export function shouldCheckUpdate(lastCheckAt: number | null, now: number, minGapMs = UPDATE_MIN_GAP_MS): boolean {
  if (lastCheckAt === null || !Number.isFinite(lastCheckAt)) return true;
  return now - lastCheckAt >= minGapMs;
}

/** True when the release tag is newer than the running version (x.y.z or vX.Y.Z). */
export function isNewerTag(latest: string | null | undefined, current: string | null | undefined): boolean {
  const parse = (value: string | null | undefined) =>
    String(value ?? "")
      .trim()
      .replace(/^v/i, "")
      .split(".")
      .map((part) => Number.parseInt(part, 10));
  const a = parse(latest);
  const b = parse(current);
  if (a.some((part) => !Number.isFinite(part)) || b.some((part) => !Number.isFinite(part))) return false;
  for (let index = 0; index < Math.max(a.length, b.length); index += 1) {
    const left = a[index] ?? 0;
    const right = b[index] ?? 0;
    if (left > right) return true;
    if (left < right) return false;
  }
  return false;
}
