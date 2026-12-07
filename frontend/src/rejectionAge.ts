/** Readable age of a rejection, in ASCII and without inventing anything.
 *
 * The newest entry in the book already has its timestamp; this helper
 * Converts to minutes, hours or days. A mark that is illegible, absent, or too deep
 * future has no age: the notice shows the door alone.
 */
export function rejectionAge(
  ts: string | null | undefined,
  now = Date.now(),
): string | null {
  if (!ts) return null;
  const at = Date.parse(ts);
  if (Number.isNaN(at)) return null;
  if (at - now > 60_000) return null;
  const seconds = Math.max(0, Math.round((now - at) / 1000));
  if (seconds < 60) return "<1m";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h`;
  return `${Math.round(hours / 24)}d`;
}