import type { Position } from "../types";
import { formatValue, toFinite } from "../utils";

/** The three prices the chart draws for an open trade. */
export interface PositionLevels {
  entry: number | null;
  stop: number | null;
  target: number | null;
}

export function positionLevels(position: Position | null | undefined): PositionLevels {
  if (!position) return { entry: null, stop: null, target: null };
  return {
    entry: toFinite(position.entry_price),
    stop: toFinite(position.stop_price),
    target: toFinite(position.target_price),
  };
}

export function positionSideWord(position: Position): string {
  return position.side === "short" ? "short" : "long";
}

/** Units in a short label: 0.5, 2, 1.2345. */
export function positionUnitsLabel(units: number | null | undefined): string | null {
  const value = toFinite(units);
  if (value === null || value <= 0) return null;
  const rounded = Math.round(value * 10000) / 10000;
  const text = formatValue(rounded, "price", 4).replace(/,/g, "");
  return text.replace(/\.?0+$/, "") || "0";
}

/** Signed price distance from the entry to a level, in percent. */
export function positionDistancePct(
  entry: number | null | undefined,
  level: number | null | undefined,
): number | null {
  const from = toFinite(entry);
  const to = toFinite(level);
  if (from === null || to === null || from <= 0) return null;
  return ((to - from) / from) * 100;
}

/** Signed move of the open trade from its entry, in percent. */
export function positionPnlPct(
  position: Position,
  last: number | null | undefined,
): number | null {
  const entry = toFinite(position.entry_price);
  const price = toFinite(last);
  if (entry === null || price === null || entry <= 0) return null;
  const move = ((price - entry) / entry) * 100;
  return position.side === "short" ? -move : move;
}

function signedPct(value: number | null): string | null {
  if (value === null) return null;
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

/** "ENTRY 1,610.23 · 0.5 ETH · -50.95 (-3.2%) · -0.39R" */
export function positionEntryChip(position: Position, last: number | null | undefined): string {
  const entry = toFinite(position.entry_price);
  const bits: string[] = [];
  if (entry !== null) bits.push(`ENTRY ${formatValue(entry, "price", 2)}`);
  const units = positionUnitsLabel(position.units);
  if (units !== null) bits.push(`${units} ${position.symbol}`);
  const pnl = toFinite(position.unrealized);
  const pct = signedPct(positionPnlPct(position, last));
  if (pnl !== null) {
    const money = `${pnl > 0 ? "+" : ""}${formatValue(pnl, "price", 2)}`;
    bits.push(pct ? `${money} (${pct})` : money);
  } else if (pct) {
    bits.push(pct);
  }
  const r = toFinite(position.r_open);
  if (r !== null) bits.push(`${r > 0 ? "+" : ""}${formatValue(r, "price", 2)}R`);
  return bits.join(" · ");
}

/** "SL 1,517.07 · -5.8%" */
export function positionStopChip(position: Position): string | null {
  const stop = toFinite(position.stop_price);
  if (stop === null) return null;
  const pct = signedPct(positionDistancePct(position.entry_price, stop));
  return pct ? `SL ${formatValue(stop, "price", 2)} · ${pct}` : `SL ${formatValue(stop, "price", 2)}`;
}

/** "TP 1,650.00 · +2.5%", or null when the trade has no target. */
export function positionTargetChip(position: Position): string | null {
  const target = toFinite(position.target_price);
  if (target === null) return null;
  const pct = signedPct(positionDistancePct(position.entry_price, target));
  return pct ? `TP ${formatValue(target, "price", 2)} · ${pct}` : `TP ${formatValue(target, "price", 2)}`;
}

/** "Entry 1,610.23 · Stop 1,517.07 (-5.8%) · Target 1,700.00 (+5.6%)" */
export function positionLevelsLine(position: Position): string {
  const entry = toFinite(position.entry_price);
  const stop = toFinite(position.stop_price);
  const target = toFinite(position.target_price);
  const bits: string[] = [];
  if (entry !== null) bits.push(`Entry ${formatValue(entry, "price", 2)}`);
  if (stop !== null) {
    const pct = signedPct(positionDistancePct(entry, stop));
    bits.push(pct ? `Stop ${formatValue(stop, "price", 2)} (${pct})` : `Stop ${formatValue(stop, "price", 2)}`);
  }
  if (target !== null) {
    const pct = signedPct(positionDistancePct(entry, target));
    bits.push(
      pct ? `Target ${formatValue(target, "price", 2)} (${pct})` : `Target ${formatValue(target, "price", 2)}`,
    );
  }
  return bits.join(" · ");
}

/** "45m" / "3h 20m" / "1d 5h" for the open trade age. */
export function positionAgeLabel(openedTs: string | null | undefined, now: number): string | null {
  if (!openedTs) return null;
  const stamp = Date.parse(openedTs);
  if (!Number.isFinite(stamp) || !Number.isFinite(now)) return null;
  const minutes = Math.floor((now - stamp) / 60000);
  if (minutes < 0) return null;
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ${minutes % 60}m`;
  const days = Math.floor(hours / 24);
  return `${days}d ${hours % 24}h`;
}

/** "Risk -5.8% · Reward +34.8% (6.0R)" or "Risk -5.8% · no target". */
export function positionRiskRewardLine(position: Position): string {
  const entry = toFinite(position.entry_price);
  const stop = toFinite(position.stop_price);
  const target = toFinite(position.target_price);
  const risk = positionDistancePct(entry, stop);
  const reward = positionDistancePct(entry, target);
  const bits: string[] = [];
  if (risk !== null) bits.push(`Risk ${signedPct(risk)}`);
  if (reward !== null) {
    const multiple = risk !== null && risk !== 0 ? Math.abs(reward) / Math.abs(risk) : null;
    bits.push(
      multiple !== null
        ? `Reward ${signedPct(reward)} (${multiple.toFixed(1)}R)`
        : `Reward ${signedPct(reward)}`,
    );
  } else {
    bits.push("no target");
  }
  return bits.join(" · ");
}

/** "Dec 25, 12:00 UTC" for the entry time flag. */
export function positionEntryTimeLabel(openedTs: string | null | undefined): string | null {
  if (!openedTs) return null;
  const stamp = Date.parse(openedTs);
  if (!Number.isFinite(stamp)) return null;
  const date = new Date(stamp);
  const months = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
  ];
  const day = date.getUTCDate();
  const month = months[date.getUTCMonth()];
  const hours = String(date.getUTCHours()).padStart(2, "0");
  const minutes = String(date.getUTCMinutes()).padStart(2, "0");
  return `${month} ${day}, ${hours}:${minutes} UTC`;
}

export interface ChipBox {
  id: string;
  /** The line the chip belongs to, in pixels from the top of the chart. */
  y: number;
  height: number;
}

/**
 * Place the chips around their lines without covering each other. Each chip
 * starts centered on its line; a chip that would overlap the one above slides
 * down, and a stack that runs past the bottom slides back up as a block.
 */
export function stackChips(
  items: ChipBox[],
  minY: number,
  maxY: number,
  gap = 6,
): Record<string, number> {
  const sorted = [...items].sort((a, b) => a.y - b.y || a.id.localeCompare(b.id));
  const tops = new Map<string, number>();
  let cursor = minY;
  for (const item of sorted) {
    const wanted = item.y - item.height / 2;
    const top = Math.max(wanted, cursor);
    tops.set(item.id, top);
    cursor = top + item.height + gap;
  }
  let limit = maxY;
  for (let index = sorted.length - 1; index >= 0; index -= 1) {
    const item = sorted[index];
    const top = Math.min(tops.get(item.id) ?? minY, limit - item.height);
    tops.set(item.id, Math.max(minY, top));
    limit = tops.get(item.id)! - gap;
  }
  return Object.fromEntries(tops);
}
