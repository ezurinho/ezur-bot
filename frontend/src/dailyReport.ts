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
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

/** A plain-text copy of the day, for the user's own records. */
export function dailyReportText(recap: DailyReportRecap, day: string): string {
  const net = recap.gross - recap.fees;
  return [
    "ezur bot daily report",
    `Day: ${day}`,
    `Operations: ${recap.total}`,
    `Wins: ${recap.wins}`,
    `Losses: ${recap.losses}`,
    `Unmeasured: ${recap.unmeasured}`,
    `Best: ${recap.best}`,
    `Worst: ${recap.worst}`,
    `Gross: ${recap.gross}`,
    `Fees: ${recap.fees}`,
    `Net: ${net}`,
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
): { blob: Blob; filename: string } {
  return {
    blob: new Blob([dailyReportText(recap, day)], {
      type: "text/plain;charset=utf-8",
    }),
    filename: `ezur-daily-${day}.txt`,
  };
}

/** Download the report through one temporary link. */
export function downloadDailyReport(
  recap: DailyReportRecap,
  day: string,
): void {
  const { blob, filename } = dailyReportFile(recap, day);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
