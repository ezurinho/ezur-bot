/**
 * The daily paper-trading report.
 *
 * The dashboard only shows the button. The text and the download live here,
 * so the file format has one owner and the button can be tested.
 */

export interface DailyReportRecap {
  total: number;
  wins: number;
  losses: number;
  unmeasured: number;
  worst: number;
  best: number;
  mainReason: string | null;
  fees: number;
  gross: number;
}

/** The calendar day as the user sees it, not the UTC day. */
export function localDay(date = new Date()): string {
  // Kept for callers without a session: a session date comes from `sessionDay`.
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export interface DailyReportSession {
  label: string;
  utc: string;
  local: string;
}

/** The UTC day of the session start: the day the engine actually counts. */
export function sessionDay(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const at = Date.parse(iso);
  if (Number.isNaN(at)) return null;
  return new Date(at).toISOString().slice(0, 10);
}

/** Money in the report keeps cents but never float noise (0.30000000000000004). */
function moneyText(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return String(Math.round(value * 100) / 100);
}

/** Wins over the operations that measured a result; unmeasured ones do not count. */
function winRateText(recap: DailyReportRecap): string {
  const measured = recap.wins + recap.losses;
  if (!measured) return "—";
  return `${Math.round((recap.wins / measured) * 100)}% (${recap.wins} of ${measured} measured)`;
}

/** A plain-text copy of the day, for the user's own records. */
export function dailyReportText(
  recap: DailyReportRecap,
  day: string,
  session?: DailyReportSession | null,
): string {
  const net = recap.gross - recap.fees;
  return [
    "ezur bot daily report",
    `Day: ${day}`,
    ...(session
      ? [`Session: ${session.label}`, `Window: ${session.utc} UTC (${session.local} local)`]
      : []),
    `Operations: ${recap.total}`,
    `Wins: ${recap.wins}`,
    `Losses: ${recap.losses}`,
    `Unmeasured: ${recap.unmeasured}`,
    `Win rate: ${winRateText(recap)}`,
    `Best: ${moneyText(recap.best)}`,
    `Worst: ${moneyText(recap.worst)}`,
    `Gross: ${moneyText(recap.gross)}`,
    `Fees: ${moneyText(recap.fees)}`,
    `Net: ${moneyText(net)}`,
    `Most common close: ${recap.mainReason ?? "none"}`,
    "",
    "Paper trading only. This report is not a promise of future results.",
    "made by ezur",
  ].join("\n");
}

/** Build the file without touching the browser, so a test can read it. */
export function dailyReportFile(
  recap: DailyReportRecap,
  day: string,
  session?: DailyReportSession | null,
): { blob: Blob; filename: string } {
  return {
    blob: new Blob([dailyReportText(recap, day, session)], {
      type: "text/plain;charset=utf-8",
    }),
    filename: `ezur-daily-${day}.txt`,
  };
}

/** Download the report through one temporary link. */
export function downloadDailyReport(
  recap: DailyReportRecap,
  day: string,
  session?: DailyReportSession | null,
): void {
  const { blob, filename } = dailyReportFile(recap, day, session);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.hidden = true;
  // Firefox drops a download when the anchor is outside the document or its
  // blob URL dies in the same task as the click.
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
