/**
 * The full session report.
 *
 * The daily report is the short receipt: results of the day. This one adds
 * what the operator needs to keep in a journal: risk limits, open position,
 * engine state and the recent closes with their reasons. It reads only what
 * the dashboard already has; nothing here places an order or saves a setting.
 */

import type { DailyReportRecap, DailyReportSession } from "./dailyReport";
import { formatDateTime, sideLabel } from "./utils";

export interface SessionReportTrade {
  id?: unknown;
  closed_ts?: unknown;
  side?: unknown;
  exit_reason?: unknown;
  pnl_net?: unknown;
}

export interface SessionReportJournalEntry {
  note?: string;
  tags?: string[];
}

export interface SessionReportRisk {
  equity?: unknown;
  daily_pnl?: unknown;
  daily_trades?: unknown;
  open_risk?: unknown;
  blocked?: unknown;
  block_reason?: unknown;
  limits?: Record<string, unknown>;
}

export interface SessionReportPosition {
  symbol?: unknown;
  side?: unknown;
  units?: unknown;
  entry_price?: unknown;
  stop_price?: unknown;
  target_price?: unknown;
  unrealized?: unknown;
  r_open?: unknown;
}

export interface SessionReportInput {
  day: string;
  session?: DailyReportSession | null;
  mode?: string | null;
  status?: string | null;
  recap: DailyReportRecap;
  risk?: SessionReportRisk | null;
  position?: SessionReportPosition | null;
  trades?: SessionReportTrade[];
  /** Notes and tags saved in the trade journal, keyed by trade id. */
  journal?: Record<string, SessionReportJournalEntry> | null;
  /** How many recent closes go in the list. Bounded so a long day is not a novel. */
  maxTrades?: number;
}

const MAX_REPORT_TRADES = 20;

function finite(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** Money keeps cents but never float noise (0.30000000000000004). */
function money(value: number | null): string {
  if (value === null) return "—";
  return String(Math.round(value * 100) / 100);
}

function signedMoney(value: number | null): string {
  if (value === null) return "—";
  const rounded = Math.round(value * 100) / 100;
  return `${rounded > 0 ? "+" : ""}${rounded}`;
}

function percent(value: number | null): string {
  if (value === null) return "—";
  return `${Math.round(value * 100) / 100}%`;
}

function limitNumber(limits: Record<string, unknown> | undefined, key: string): number | null {
  if (!limits) return null;
  const raw = limits[key];
  return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
}

function winRateText(recap: DailyReportRecap): string {
  const measured = recap.wins + recap.losses;
  if (!measured) return "—";
  return `${Math.round((recap.wins / measured) * 100)}% (${recap.wins} of ${measured} measured)`;
}

function tradeLine(
  trade: SessionReportTrade,
  journal?: Record<string, SessionReportJournalEntry> | null,
): string {
  const when = trade.closed_ts ? formatDateTime(String(trade.closed_ts)) : "—";
  const side =
    trade.side === null || trade.side === undefined || trade.side === ""
      ? "—"
      : sideLabel(String(trade.side));
  const reason =
    trade.exit_reason === null || trade.exit_reason === undefined || trade.exit_reason === ""
      ? "—"
      : String(trade.exit_reason);
  const pnl = finite(trade.pnl_net);
  const entry =
    trade.id !== null && trade.id !== undefined && journal ? journal[String(trade.id)] : undefined;
  const note = entry?.note ? ` · note: ${entry.note}` : "";
  const tags = entry?.tags && entry.tags.length ? ` · tags: ${entry.tags.join(", ")}` : "";
  return `  - ${when} · ${side} · ${reason} · ${signedMoney(pnl)}${note}${tags}`;
}

/**
 * Plain-text report. Every unknown stays "—": a missing P&L is not a zero and
 * an absent limit is not "0%".
 */
export function sessionReportText(input: SessionReportInput): string {
  const { recap, risk, position, session } = input;
  const limits = risk?.limits;
  const net = recap.gross - recap.fees;
  const lines: string[] = [
    "ezur bot session report",
    `Day: ${input.day}`,
    ...(session ? [`Session: ${session.label}`, `Window: ${session.utc} UTC (${session.local} local)`] : []),
  ];

  const engine = [input.status, input.mode].filter(Boolean);
  if (engine.length) lines.push(`Engine: ${engine.join(" · ")}`);

  if (risk) {
    lines.push(
      "",
      "risk",
      `Equity: ${money(finite(risk.equity))}`,
      `Daily P&L: ${signedMoney(finite(risk.daily_pnl))}`,
      `Daily trades: ${risk.daily_trades ?? "—"}${
        limitNumber(limits, "max_trades_per_day") !== null
          ? ` of ${limitNumber(limits, "max_trades_per_day")}`
          : ""
      }`,
      `Open risk: ${money(finite(risk.open_risk))}`,
      `Risk per trade: ${percent(limitNumber(limits, "risk_per_trade_pct"))}`,
      `Daily loss limit: ${percent(limitNumber(limits, "max_daily_loss_pct"))}`,
    );
    const blocked = Boolean(risk.blocked || risk.block_reason);
    lines.push(
      blocked
        ? `Status: blocked${risk.block_reason ? ` (${String(risk.block_reason)})` : ""}`
        : "Status: ok",
    );
  }

  lines.push("", "position");
  if (position && position.symbol) {
    const side = position.side ? sideLabel(String(position.side)) : "—";
    lines.push(
      `${side} ${String(position.symbol)} ${position.units ?? "—"} units @ ${money(finite(position.entry_price))}`,
      `Stop: ${money(finite(position.stop_price))} · Target: ${money(finite(position.target_price))}`,
      `Unrealized: ${signedMoney(finite(position.unrealized))} · R: ${
        finite(position.r_open) === null ? "—" : String(Math.round(finite(position.r_open)! * 100) / 100)
      }`,
    );
  } else {
    lines.push("No open position");
  }

  lines.push(
    "",
    "today",
    `Operations: ${recap.total}`,
    `Wins: ${recap.wins}`,
    `Losses: ${recap.losses}`,
    `Unmeasured: ${recap.unmeasured}`,
    `Win rate: ${winRateText(recap)}`,
    `Best: ${money(recap.best)}`,
    `Worst: ${money(recap.worst)}`,
    `Gross: ${money(recap.gross)}`,
    `Fees: ${money(recap.fees)}`,
    `Net: ${money(net)}`,
    `Most common close: ${recap.mainReason ?? "none"}`,
  );

  const trades = input.trades ?? [];
  lines.push("", "recent closes");
  if (trades.length === 0) {
    lines.push("No closes recorded for this session.");
  } else {
    const cap = Math.max(1, input.maxTrades ?? MAX_REPORT_TRADES);
    const recent = trades.slice(0, cap);
    lines.push(...recent.map((trade) => tradeLine(trade, input.journal)));
    if (trades.length > recent.length) {
      lines.push(`  ... ${trades.length - recent.length} older closes not listed`);
    }
  }

  lines.push(
    "",
    "Paper trading only. This report is not a promise of future results.",
    "made by ezur",
  );
  return lines.join("\n");
}

/** Build the file without touching the browser, so a test can read it. */
export function sessionReportFile(input: SessionReportInput): { blob: Blob; filename: string } {
  return {
    blob: new Blob([sessionReportText(input)], { type: "text/plain;charset=utf-8" }),
    filename: `ezur-session-${input.day}.txt`,
  };
}

/** Download the report through one temporary link. */
export function downloadSessionReport(input: SessionReportInput): void {
  const { blob, filename } = sessionReportFile(input);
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
