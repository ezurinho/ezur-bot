import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { useStore } from "../store";
import { useClock } from "../components/Sparkline";
import { ageLabel } from "../utils";

interface EventRow {
  id: number;
  ts: string;
  level: string;
  category: string;
  message: string;
}

const LEVELS = ["all", "info", "warn", "error"] as const;
type Level = (typeof LEVELS)[number];

/**
 * The time of the event on your watch, like the rest of the app.
 *
 * The server sends ISO in UTC; show the raw cutout put the console two
 * hours behind the “3 min ago” notice. The date only appears when the
 * event is not today, so as not to believe that yesterday happened now.
 */
export function localStamp(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso.slice(11, 19);
  const time = date.toLocaleTimeString(undefined, { hour12: false });
  if (date.toDateString() === now.toDateString()) return time;
  const day = date.toLocaleDateString(undefined, { day: "2-digit", month: "2-digit" });
  return `${day} ${time}`;
}

export interface ConsoleEmptyState {
  events: number;
  loaded: boolean;
  paused: boolean;
  hidden: boolean;
}

/**
 * The All tab counts what the list holds, not the four rows of the record.
 * The key was named `todos`, so the All tab read undefined and always said 0
 * while the list had three hundred events.
 */
export function levelCounts(events: EventRow[]): Record<Level, number> {
  const counts: Record<Level, number> = { all: events.length, info: 0, warn: 0, error: 0 };
  for (const event of events) {
    if (event.level === "info" || event.level === "warn" || event.level === "error") {
      counts[event.level] += 1;
    }
  }
  return counts;
}

/**
 * The age of the newest event, for the header. The socket can stay open while
 * the bot stops writing: without this line the panel says "live" and nothing
 * else, and a silent console looks like a quiet one.
 */
export function newestEventAge(events: { ts: string }[], now: number): string | null {
  let newest = -Infinity;
  for (const event of events) {
    const time = new Date(event.ts).getTime();
    if (Number.isFinite(time) && time > newest) newest = time;
  }
  if (!Number.isFinite(newest)) return null;
  return ageLabel(now - newest);
}

/**
 * "No events" only when there really are no events.
 *
 * Before the first reading, or with the list paused, or with the tab on
 * background, the array is empty by construction: say "no events"
 * then he stated something that has not been proven.
 */
/**
 * A category that rolled out of the last 300 events is not a filter any more.
 * The select kept the old value, the browser showed "all", and the list went
 * empty with "No events with that filter" and no control to explain it.
 */
export function categoryFilter(categories: string[], category: string): string {
  return category === "all" || categories.includes(category) ? category : "all";
}

/** One visible event per line, ready to paste into a report. */
export function consoleText(events: EventRow[]): string {
  return events
    .map((event) => `${event.ts} ${event.level} ${event.category} ${event.message}`)
    .join("\n");
}

export function consoleEmptyText(state: ConsoleEmptyState): string {
  if (state.events > 0) return "No events with that filter";
  if (state.paused) return "Paused list: Events are loaded when resumed.";
  if (state.hidden) return "Background Tab: Console does not refresh while hidden.";
  if (!state.loaded) return "Reading the latest events…";
  return "The server has no events logged yet.";
}

export function ConsolePage() {
  const { connection } = useStore();
  const [events, setEvents] = useState<EventRow[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [tabHidden, setTabHidden] = useState(
    () => typeof document !== "undefined" && document.visibilityState === "hidden",
  );
  const [error, setError] = useState<string | null>(null);
  const [level, setLevel] = useState<Level>("all");
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [paused, setPaused] = useState(false);
  const [copied, setCopied] = useState(false);
  const pausedRef = useRef(paused);
  pausedRef.current = paused;
  const now = useClock(1000);

  useEffect(() => {
    const load = () => {
      // Pause does not stop the bot: it stops the list. It is what is needed to
      // read a trace without moving it under the cursor.
      if (pausedRef.current || document.visibilityState === "hidden") return;
      api
        .events(300)
        .then((rows) => {
          setEvents(rows as unknown as EventRow[]);
          setLoaded(true);
          setError(null);
        })
        .catch((cause: Error) => setError(cause.message));
    };
    // When you return to the tab it loads immediately: wait up to 3 s with the
    // old list on screen it seems that the console has been left behind.
    const onVisibility = () => {
      const hidden = document.visibilityState === "hidden";
      setTabHidden(hidden);
      if (!hidden) load();
    };
    load();
    const timer = setInterval(load, 3000);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  const counts = useMemo(() => levelCounts(events), [events]);
  const newest = useMemo(
    () => (loaded ? newestEventAge(events, now.getTime()) : null),
    [events, loaded, now],
  );

  const categories = useMemo(
    () => ["all", ...Array.from(new Set(events.map((event) => event.category))).sort()],
    [events],
  );
  const activeCategory = useMemo(
    () => categoryFilter(categories, category),
    [categories, category],
  );

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return events.filter((event) => {
      if (level !== "all" && event.level !== level) return false;
      if (activeCategory !== "all" && event.category !== activeCategory) return false;
      if (needle && !event.message.toLowerCase().includes(needle)) return false;
      return true;
    });
  }, [events, level, activeCategory, query]);

  // "Copied" describes one filtered list: a new filter or a refresh makes the
  // label wrong, so the next selection takes it back to the action.
  useEffect(() => setCopied(false), [visible]);

  return (
    <div className="page">
      <h2 className="page-title">
        Console
        <span className="muted small">
          {connection === "open"
            ? "live"
            : connection === "connecting"
              ? "connecting"
              : "offline no new events"}
          {newest ? ` · newest ${newest}` : ""}
        </span>
      </h2>

      <div className="console-bar">
        <div
          className="segmented"
          role="group"
          aria-label="Level"
          title="Accounts cover only the last 300 uploaded events"
        >
          {LEVELS.map((value) => (
            <button
              key={value}
              type="button"
              className={level === value ? "active" : undefined}
              onClick={() => setLevel(value)}
              aria-pressed={level === value}
              data-console-level={value}
            >
              {value} <span className="count">{loaded ? counts[value] : "…"}</span>
            </button>
          ))}
        </div>
        <label className="console-field">
          <span className="sr-only">Category</span>
          <select
            value={activeCategory}
            onChange={(event) => setCategory(event.target.value)}
          >
            {categories.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="console-field">
          <span className="sr-only">Search messages</span>
          <input
            type="search"
            placeholder="search…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <button
          type="button"
          className={`btn ${paused ? "btn-warn" : ""}`}
          onClick={() => setPaused((value) => !value)}
          aria-pressed={paused}
        >
          {paused ? "Resume list (paused)" : "Pause the list"}
        </button>
        <button
          type="button"
          className="btn"
          disabled={visible.length === 0}
          onClick={() => {
            navigator.clipboard.writeText(consoleText(visible)).then(
              () => setCopied(true),
              (cause: Error) => setError(`Could not copy the list: ${cause.message}`),
            );
          }}
          title="Copies the rows this filter shows, one per line"
        >
          {copied ? "Copied" : "Copy visible"}
        </button>
      </div>

      {error ? <p className="tone-bad">{error}</p> : null}

      <section className="card console" aria-live="off">
        {visible.length === 0 ? (
          <p className="empty">
            {consoleEmptyText({
              events: events.length,
              loaded,
              paused,
              hidden: tabHidden,
            })}
          </p>
        ) : (
          <ul className="event-list">
            {visible.map((event) => (
              <li key={event.id} className={`event event-${event.level}`}>
                <span className="event-ts" title={new Date(event.ts).toLocaleString()}>
                  {localStamp(event.ts)}
                </span>
                <span className="event-level">{event.level}</span>
                <span className="event-category">{event.category}</span>
                <span className="event-message">{event.message}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <p className="muted small">
        {loaded
          ? `${visible.length} visible of the last ${events.length} events`
          : "No reading yet"}{""}
        · refreshes every 3 s unless you pause or change tab
      </p>
    </div>
  );
}