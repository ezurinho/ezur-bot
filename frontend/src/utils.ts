import type { KvEntry, MetricFormat } from "./types";

const DASH = "—";

const FORMATTERS = new Map<number, Intl.NumberFormat | null>();

function formatterFor(decimals: number, minimum: number): Intl.NumberFormat | null {
  const digits = Math.max(0, Math.min(6, Math.round(decimals)));
  const low = Math.max(0, Math.min(digits, Math.round(minimum)));
  const key = digits * 10 + low;
  if (!FORMATTERS.has(key)) {
    try {
      FORMATTERS.set(
        key,
        new Intl.NumberFormat(navigator.language || "en", {
          minimumFractionDigits: low,
          maximumFractionDigits: digits,
        }),
      );
    } catch {
      FORMATTERS.set(key, null);
    }
  }
  return FORMATTERS.get(key) ?? null;
}

/**
 * 24426.72 → 24,426.72 in English, 24.426,72 in Spanish: the browser decides.
 * A price keeps the decimals of its tick; a percentage drops a trailing zero
 * (`3%`, not `3.00%`) but never rounds 0.43% to 0%.
 */
function grouped(value: number, decimals: number, minimum = decimals): string {
  const formatter = formatterFor(decimals, minimum);
  if (formatter) return formatter.format(value);
  const digits = Math.max(0, Math.min(6, Math.round(decimals)));
  return String(Number(value.toFixed(digits)));
}

export function formatValue(
  value: number | string | boolean | null,
  format: MetricFormat,
  decimals = 2,
): string {
  if (value === null || value === undefined) return DASH;
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "string") return value;
  // A NaN or an Infinity rendered as-is looks like a measured number; it is a datum
  // broken. Same criterion as a missing field.
  if (!Number.isFinite(value)) return DASH;
  switch (format) {
    case "price":
      return grouped(value, decimals);
    case "pct":
      // The decimal separator is set by the browser, as in the prices: 0.43%
      // must not become 0% while the price beside it shows 60,371.20.
      return `${grouped(value, decimals, 0)}%`;
    case "ratio":
      return String(Math.round(value));
    case "duration":
      return `${Math.round(value)}m`;
    case "number":
      return String(Math.round(value));
    default:
      return String(value);
  }
}

/** `Number(null)` is 0: for server data, absent remains absent. */
export function toFinite(value: unknown): number | null {
  if (value === null || value === undefined) return null;
  // `Number("")`, `Number(" ")` and `Number("\n")` are all 0: a blank cell
  // must stay missing, not become a measured zero.
  if (typeof value === "string" && !value.trim()) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export function formatEntry(entry: KvEntry, decimals = 2): string {
  const text = formatValue(entry.value, entry.format, decimals);
  return entry.unit ? `${text} ${entry.unit}` : text;
}

export function toneClass(tone: KvEntry["tone"]): string {
  return `tone-${tone}`;
}

export function formatClock(iso: string | null): string {
  if (!iso) return DASH;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return DASH;
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function formatDate(iso: string | null): string {
  if (!iso) return DASH;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return DASH;
  return date.toLocaleDateString();
}

/** Trades need the clock: two stops on different bars look identical by date. */
export function formatDateTime(iso: string | null): string {
  if (!iso) return DASH;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return DASH;
  return date.toLocaleString(undefined, {
    year: "2-digit",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function groupEntries(
  entries: Record<string, KvEntry>,
): Array<[string, KvEntry[]]> {
  const groups = new Map<string, KvEntry[]>();
  for (const entry of Object.values(entries)) {
    const key = entry.group ?? "";
    const bucket = groups.get(key) ?? [];
    bucket.push(entry);
    groups.set(key, bucket);
  }
  return Array.from(groups.entries());
}

/**
 * Is the last candle from now or from half an hour ago?
 *
 * A chart that says “live” with data from 20 minutes ago is worse than one
 * that says “stopped.” The threshold is 150 s because the 1m candle always arrives slightly
 * tarde.
 */
export type Freshness = { tone: "live" | "lag" | "stale" | "none"; label: string };

function timeframeMs(timeframe: string | null | undefined): number | null {
  if (!timeframe) return null;
  const match = /^(\d+)([mhd])$/.exec(timeframe.trim());
  if (!match) return null;
  const value = Number(match[1]);
  const unit = match[2];
  const minutes = unit === "m" ? value : unit === "h" ? value * 60 : value * 1440;
  return minutes > 0 ? minutes * 60_000 : null;
}

export function marketFreshness(
  lastBarTs: string | null | undefined,
  nowMs: number = Date.now(),
  timeframe?: string | null,
): Freshness {
  if (!lastBarTs) return { tone: "none", label: "no data" };
  const ts = Date.parse(lastBarTs);
  if (Number.isNaN(ts)) return { tone: "none", label: "no data" };
  const ageSeconds = Math.max(0, (nowMs - ts) / 1000);
  // The engine grades a public feed by its bar interval: a 4h candle is on
  // time until 3 minutes after the next close and stale 15 minutes later.
  const stepMs = timeframeMs(timeframe);
  const liveSeconds = stepMs === null ? 150 : stepMs / 1000 + 180;
  const lagSeconds = stepMs === null ? 900 : stepMs / 1000 + 900;
  if (ageSeconds <= liveSeconds) return { tone: "live", label: "Live" };
  const minutes = Math.round(ageSeconds / 60);
  if (ageSeconds <= lagSeconds) return { tone: "lag", label: `delayed ${minutes} min` };
  const hours = Math.round(minutes / 60);
  const days = Math.round(minutes / 1440);
  return {
    tone: "stale",
    label:
      minutes >= 2880
        ? `last candle was ${days} days`
        : minutes >= 60
          ? `last candle was ${hours} h`
          : `last candle was ${minutes} min`,
  };
}

export interface StallNotice {
  title: string;
  detail?: string;
  tone: "good" | "bad";
}

/**
 * Should we give notice of a change in the health of the feed?
 *
 * Only during the transition: an alert for every minute of downtime would be noise and the
 * The operator would end up closing the one that matters. The first observation does not provide a warning.
 * (When opening the app, it's not clear whether the feed has been down for a while.)
 */
export function stallNotice(
  previous: Freshness["tone"] | undefined,
  next: Freshness["tone"],
  label: string,
): StallNotice | null {
  if (previous === undefined) return null;
  const wasStalled = previous === "stale";
  const isStalled = next === "stale";
  if (isStalled && !wasStalled) {
    return {
      title: "The market stopped coming",
      detail: `No new candles (${label}). The bot cannot make a decision until the feed returns.`,
      tone: "bad",
    };
  }
  if (wasStalled && !isStalled && next !== "none") {
    return { title: "The feed is back", detail: "Candles arrive again: the bot resumes its decisions.", tone: "good" };
  }
  return null;
}

/**
 Lost Connection With the Server!
 *
 * If the WebSocket goes down, the snapshot stops coming in and the screen continues
 * Showing the last status as if it were the current one: that's worse than an error.
 * visible. A notification is sent once when the connection drops and again when it is restored; retries
 * Intermediate states (connecting ↔ closed) do not repeat anything. `down` is the latch.
 * which keeps track of the state so as not to announce the same drop in each attempt.
 */
export type LinkState = "connecting" | "open" | "closed";

/** 42,000 → "42 s ago"; never "0 min ago". */
export function ageLabel(ms: number): string {
  const seconds = Math.round(Math.max(0, ms) / 1000);
  if (seconds < 5) return "just now";
  if (seconds < 90) return `${seconds} s ago`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 90) return `${minutes} min ago`;
  return `${Math.round(minutes / 60)} h ago`;
}

export interface LinkBanner {
  tone: "bad" | "warn";
  title: string;
  detail: string;
}

/**
 * The **permanent** notice of a broken link.
 *
 * The `connectionNotice` toast lasts eight seconds; then the screen continues
 * showing the latest snapshot without saying that it was no longer being updated. This sign
 * remains in place for the duration of the outage and timestamps the data:
 * - `closed` → red: no connection, nothing refreshes.
 * - `connecting` with previous data → amber: retrying, figures frozen.
 * - `connecting` with no data → nothing: it's the first load and the pages are already
 * they show their skeleton; an error message here would be premature.
 */
export function linkBanner(
  connection: LinkState,
  lastUpdateMs: number | null,
  nowMs: number,
): LinkBanner | null {
  if (connection === "open") return null;
  const age = lastUpdateMs === null ? null : Math.max(0, nowMs - lastUpdateMs);
  if (connection === "closed") {
    return {
      tone: "bad",
      title: "No connection to ezur",
      detail:
        age === null
          ? "No data from the engine has arrived yet: there is nothing to show."
          : `The data on the screen is from ${ageLabel(age)}: nothing is being updated.`,
    };
  }
  if (age === null) return null;
  return {
    tone: "warn",
    title: "Reconnecting with ezur",
    detail: `The data on the screen is from ${ageLabel(age)}. It retries on its own; until it returns, nothing is updated.`,
  };
}

/**
 * An open socket with no snapshot is not "online".
 *
 * The freshness chip measures the last candle, but the snapshot arrives on the
 * same socket and can stop while the socket still looks open. This sentence
 * names that silence; a closed link already has its own banner.
 */
export function snapshotAgeLabel(
  connection: LinkState,
  lastUpdateMs: number | null,
  nowMs: number,
): string | null {
  if (connection !== "open" || lastUpdateMs === null) return null;
  const age = Math.max(0, nowMs - lastUpdateMs);
  // Live OKX ticks are 1m candles: the engine publishes a snapshot when a new
  // candle arrives, so a normal gap is up to ~60 s. A 15 s limit showed the
  // engine as "offline" next to an "online" socket for most of every minute.
  if (age < 150_000) return null;
  return `last data ${ageLabel(age)}`;
}

export function connectionNotice(
  down: boolean,
  next: LinkState,
): { notice: StallNotice | null; down: boolean } {
  if (next === "closed" && !down) {
    return {
      notice: {
        title: "No connection to ezur",
        detail: "No new data is coming in: what you see may be out of date.",
        tone: "bad",
      },
      down: true,
    };
  }
  if (next === "open" && down) {
    return {
      notice: {
        title: "Connection restored with ezur",
        detail: "Live data is arriving again.",
        tone: "good",
      },
      down: false,
    };
  }
  return { notice: null, down };
}

/**
 * The limits come from the server with their internal name (`daily_loss_limit`).
 * Teaching them as they are requires mental translation and leaves numbers without
 * unit. They are named and formatted here; a new key is added in the version
 * legible, never hidden.
 */
const LIMIT_LABELS: Record<string, string> = {
  daily_loss_limit: "Daily loss wall",
  soft_brake_at: "Soft brake (half size)",
  initial_capital: "Initial capital",
  risk_per_trade_pct: "Risk per transaction",
  max_daily_loss_pct: "Maximum daily loss",
  max_trades_per_day: "Maximum number of transactions per day",
  loss_streak_cooldown_min: "Cooldown after a loss streak",
  no_trade_after_consecutive_losses: "Brake after N losses",
};

const MONEY_LIMITS = new Set(["daily_loss_limit", "soft_brake_at", "initial_capital"]);
const PCT_LIMITS = new Set(["risk_per_trade_pct", "max_daily_loss_pct"]);
const MINUTE_LIMITS = new Set(["loss_streak_cooldown_min"]);
// “5.00 operations” reads like a figure measuring something else.
const COUNT_LIMITS = new Set(["max_trades_per_day", "no_trade_after_consecutive_losses"]);

// The stop and the gust brake are not the same thing: when they are off, they are called different things.
const COUNT_OFF_LABELS: Record<string, string> = {
  max_trades_per_day: "Uncapped",
  no_trade_after_consecutive_losses: "No Brake",
};

/**
 * A count limit of 0 is off: The display reads it as “no limit” and does not
 * as an actual maximum. Returns null when there is no limit.
 */
export function countCap(value: unknown): number | null {
  return typeof value === "number" && value > 0 ? Math.round(value) : null;
}

function limitText(key: string, value: number): string {
  if (MONEY_LIMITS.has(key)) return formatValue(value, "price");
  if (PCT_LIMITS.has(key)) return formatValue(value, "pct");
  if (MINUTE_LIMITS.has(key)) return `${value} min`;
  if (COUNT_LIMITS.has(key)) return String(countCap(value) ?? COUNT_OFF_LABELS[key] ?? "Uncapped");
  return formatValue(value, "number");
}

export function limitEntries(
  limits: Record<string, number>,
): { key: string; label: string; value: string }[] {
  return Object.entries(limits).map(([key, value]) => ({
    key,
    label: LIMIT_LABELS[key] ?? key.replace(/_/g, " "),
    value: limitText(key, value),
  }));
}

/**
 * The server names the session phase in its internal English (`open`,
 * `pre`, `close`, `closed`). The screen speaks Spanish: it is translated here, one
 * time, instead of leaving the same word in two languages depending on the view.
 */
const SESSION_PHASE: Record<string, string> = {
  pre: "before open",
  open: "open",
  close: "closing",
  closed: "closed",
};

export function phaseLabel(phase: string): string {
  return SESSION_PHASE[phase] ?? phase;
}

/**
 * `long`/`short` are the engine keys. The screen shows what you did:
 * buy or sell. A map by view ended up showing “long” in one and
 * “purchase” in another.
 */
const SIDE_WORD: Record<string, string> = { long: "buy", short: "sell" };

export function sideLabel(side: string): string {
  return SIDE_WORD[side] ?? side;
}

/**
 * The quality of the feed arrives as a key (`degraded`, `stale`). In the HUD and the
 * Session tab is read as a sentence; the raw key is left for tests and
 * for CSS, which uses it as a class.
 */
const QUALITY_WORD: Record<string, string> = {
  ok: "ok",
  degraded: "late",
  stale: "stale",
  unknown: "no data",
};

export function qualityLabel(quality: string): string {
  return QUALITY_WORD[quality] ?? quality;
}

/**
 * The engine status arrives as a key (`running`, `stopped`). The HUD should not
 * Mixing English and Spanish: the key is left for the logic and the CSS.
 */
const STATUS_WORD: Record<string, string> = {
  idle: "hold",
  running: "running",
  paused: "paused",
  stopped: "stopped",
  error: "error",
};

export function statusLabel(status: string): string {
  return STATUS_WORD[status] ?? status;
}

/**
 * The engine session starts at 00:00 UTC, not at midnight on the clock
 * that the user has on the screen. Without saying it, "today" and the session badge
 * they are read with the wrong time zone. The two hours are returned.
 */
export function sessionWindow(
  openIso: string | null | undefined,
  closeIso: string | null | undefined,
): { utc: string; local: string } | null {
  const open = openIso ? Date.parse(openIso) : NaN;
  const close = closeIso ? Date.parse(closeIso) : NaN;
  if (!Number.isFinite(open) || !Number.isFinite(close)) return null;
  const pad = (value: number) => String(value).padStart(2, "0");
  const clock = (ms: number) => {
    const date = new Date(ms);
    return `${pad(date.getUTCHours())}:${pad(date.getUTCMinutes())}`;
  };
  const local = (ms: number) =>
    new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  // If the closing time falls on another local day, a range of "18:00 → 17:59" appears
  // backwards: the suffix indicates how many days it crosses.
  const dayOf = (ms: number) => {
    const date = new Date(ms);
    return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());
  };
  const days = Math.round((dayOf(close) - dayOf(open)) / 86_400_000);
  const suffix = days > 0 ? ` (+${days} day${days === 1 ? "" : "s"})` : "";
  return {
    utc: `${clock(open)} → ${clock(close)}`,
    local: `${local(open)} → ${local(close)}${suffix}`,
  };
}