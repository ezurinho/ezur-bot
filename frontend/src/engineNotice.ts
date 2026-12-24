import type { EngineStatus } from "./types";
import type { ToastInput } from "./toast";
import { formatValue, sideLabel, toFinite } from "./utils";

export interface EngineBannerInfo {
  tone: "warn" | "bad";
  title: string;
  detail: string;
  action: string;
}

/**
 * A condition, not an event: while the engine is stopped, paused or in error
 * the bar stays under the top bar on every page and ends when the engine runs
 * again. A closed link has its own banner, so this one stays quiet there.
 */
export function engineBanner(
  status: EngineStatus | null | undefined,
  connection: string,
  stale: boolean,
): EngineBannerInfo | null {
  if (!status || connection !== "open" || stale) return null;
  if (status === "stopped") {
    return {
      tone: "warn",
      title: "The engine is stopped",
      detail: "No new paper trades until it starts again.",
      action: "open Start",
    };
  }
  if (status === "paused") {
    return {
      tone: "warn",
      title: "The engine is paused",
      detail: "No new paper trades while it is paused.",
      action: "open Start",
    };
  }
  if (status === "error") {
    return {
      tone: "bad",
      title: "The engine has an error",
      detail: "Open Start to see the message and start it again.",
      action: "open Start",
    };
  }
  return null;
}

function signedMoney(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}`;
}

function signedR(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}R`;
}

/**
 * The event of a trade closing: one toast with the result when the newest
 * trade is known, or the plain count when it is not. The action opens History.
 */
export function tradeClosedNotice(
  count: number,
  trade?: Record<string, unknown> | null,
): ToastInput {
  if (count > 1) {
    return {
      title: `${count} trades closed`,
      detail: "The result is in Home and History.",
      tone: "info",
      ttl: 8000,
    };
  }
  const symbol = typeof trade?.symbol === "string" ? trade.symbol : "";
  const side = typeof trade?.side === "string" ? trade.side : "";
  const pnl = toFinite(trade?.pnl_net);
  const r = toFinite(trade?.r_multiple);
  if (!symbol || pnl === null) {
    return {
      title: "A trade was closed",
      detail: "The result is in Home and History.",
      tone: "info",
      ttl: 8000,
    };
  }
  const head = [symbol, side ? sideLabel(side) : "", "closed", signedMoney(pnl)]
    .filter(Boolean)
    .join(" ");
  const detail = r === null
    ? "The result is in Home and History."
    : `${signedR(r)} · The result is in Home and History.`;
  return {
    title: head,
    detail,
    tone: pnl > 0 ? "good" : "info",
    ttl: 8000,
  };
}
