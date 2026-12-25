import type { PaperEvent } from "./types";
import type { ToastInput } from "./toast";
import { formatValue, sideLabel, toFinite } from "./utils";

/** Stable id of one paper event: the same open or close has the same key. */
export function paperEventKey(event: PaperEvent): string {
  return `${event.kind}:${event.ts}:${event.symbol}:${event.side}`;
}

function signedMoney(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}`;
}

function signedR(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}R`;
}

/** One plain line for the home log: "BTC buy opened at 47,525.41". */
export function paperEventLine(event: PaperEvent): string {
  const side = event.side ? sideLabel(event.side) : "";
  const price = toFinite(event.price);
  const priceText = price === null ? "" : ` at ${formatValue(price, "price", 2)}`;
  const head = [event.symbol, side, event.kind === "opened" ? "opened" : "closed"]
    .filter(Boolean)
    .join(" ");
  if (event.kind === "opened") return `${head}${priceText}`;
  const pnl = toFinite(event.pnl_net);
  const r = toFinite(event.r_multiple);
  const parts = [`${head}${priceText}`];
  if (pnl !== null) parts.push(signedMoney(pnl));
  if (r !== null) parts.push(signedR(r));
  return parts.join(", ");
}

/** The in-app toast for a paper trade opening or closing. */
export function paperEventNotice(event: PaperEvent): ToastInput {
  const side = event.side ? sideLabel(event.side) : "";
  const head = [event.symbol, side].filter(Boolean).join(" ");
  if (event.kind === "opened") {
    const price = toFinite(event.price);
    const stop = toFinite(event.stop_price);
    const target = toFinite(event.target_price);
    const bits: string[] = [];
    if (price !== null) bits.push(`Entry ${formatValue(price, "price", 2)}`);
    if (stop !== null) bits.push(`stop ${formatValue(stop, "price", 2)}`);
    if (target !== null) bits.push(`target ${formatValue(target, "price", 2)}`);
    return {
      title: `Paper trade opened: ${head}`,
      detail: bits.length ? `${bits.join(" · ")}. Paper money only.` : "Paper money only.",
      tone: "info",
      ttl: 8000,
    };
  }
  const pnl = toFinite(event.pnl_net);
  const r = toFinite(event.r_multiple);
  const title =
    pnl === null
      ? `Paper trade closed: ${head}`
      : `Paper trade closed: ${head} ${signedMoney(pnl)}`;
  const detail = r === null ? "The result is in Home and History." : `${signedR(r)} · The result is in Home and History.`;
  return {
    title,
    detail,
    tone: pnl !== null && pnl > 0 ? "good" : "info",
    ttl: 8000,
  };
}

/**
 * The events that were not in the previous snapshot. Null on the first
 * snapshot (nothing to compare with), so the first load never fires toasts.
 */
export function newPaperEvents(
  seen: Set<string> | null,
  events: PaperEvent[] | undefined,
): PaperEvent[] | null {
  if (!Array.isArray(events)) return null;
  if (seen === null) return null;
  const fresh: PaperEvent[] = [];
  for (const event of events) {
    const key = paperEventKey(event);
    if (!seen.has(key)) fresh.push(event);
  }
  return fresh;
}
