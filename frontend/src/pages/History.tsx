import { useEffect, useMemo, useRef, useState } from "react";
import { DynamicTable, type Column } from "../components/DynamicTable";
import { KvPanel } from "../components/KvPanel";
import { useClock } from "../components/Sparkline";
import { api, type JournalEntry } from "../api";
import { useUiMode } from "../mode";
import { useStore } from "../store";
import { ageLabel, formatDateTime, formatValue, sideLabel, toFinite } from "../utils";
import type { KvEntry } from "../types";

type Row = Record<string, unknown>;

const PERIODS = ["today", "week", "month", "30d", "all"] as const;
type Period = (typeof PERIODS)[number];

const PERIOD_WORDS: Record<Period, string> = {
  today: "today",
  week: "7 days",
  month: "current month",
  "30d": "30 days",
  all: "all",
};

const EXIT_WORD: Record<string, string> = {
  stop: "the stop went off",
  target: "target",
  manual: "manual",
  session_close: "end of the day",
  cancel: "cancelled",
};

type HistoryView = "trades" | "summary";

const HISTORY_VIEWS: { id: HistoryView; label: string }[] = [
  { id: "trades", label: "Trades" },
  { id: "summary", label: "Summary" },
];

export type OutcomeFilter = "all" | "wins" | "losses";
export const OUTCOMES: OutcomeFilter[] = ["all", "wins", "losses"];
const OUTCOME_WORDS: Record<OutcomeFilter, string> = {
  all: "all",
  wins: "wins",
  losses: "losses",
};

/**
 * Keep only measured results on the chosen side. A row without P&L is neither
 * a win nor a loss: it stays out of both filters instead of counting as zero.
 */
export function filterByOutcome(rows: Row[], outcome: OutcomeFilter): Row[] {
  if (outcome === "all") return rows;
  return rows.filter((row) => {
    const pnl = toFinite(row.pnl_net);
    if (pnl === null) return false;
    return outcome === "wins" ? pnl > 0 : pnl < 0;
  });
}

/** Keep only rows whose journal entry carries the chosen tag. */
export function filterByTag(
  rows: Row[],
  journal: Record<string, JournalEntry>,
  tag: string | null,
): Row[] {
  if (!tag) return rows;
  return rows.filter((row) => {
    const entry = journal[String(row.id ?? "")];
    return Boolean(entry?.tags?.includes(tag));
  });
}

/**
 * Text search over the columns an operator remembers: symbol, side, reason,
 * result and the journal note and tags. Every word typed must match somewhere.
 */
export function filterBySearch(
  rows: Row[],
  journal: Record<string, JournalEntry>,
  query: string,
): Row[] {
  const words = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return rows;
  return rows.filter((row) => {
    const entry = journal[String(row.id ?? "")];
    const haystack = [
      row.symbol,
      row.side,
      row.exit_reason,
      row.pnl_net,
      ...(entry?.note ? [entry.note] : []),
      ...(entry?.tags ?? []),
    ]
      .filter((part) => part !== null && part !== undefined && part !== "")
      .join(" ")
      .toLowerCase();
    return words.every((word) => haystack.includes(word));
  });
}

/** Beginner columns: when, what, how much. No R, no prices, no diagnostics. */
export const SIMPLE_COLUMNS: Column<Row>[] = [
  { key: "closed_ts", header: "When", render: (row) => formatDateTime(String(row.closed_ts)) },
  {
    key: "side",
    header: "Action",
    render: (row) =>
      row.side === null || row.side === undefined ? (
        <span className="muted">—</span>
      ) : (
        sideLabel(String(row.side))
      ),
  },
  {
    key: "pnl_net",
    header: "Result",
    render: (row) => {
      // An absent pnl_net is not a tie: no data, “—”.
      const value = toFinite(row.pnl_net);
      if (value === null) return <span className="muted">—</span>;
      return (
        <span className={value > 0 ? "tone-good" : value < 0 ? "tone-bad" : ""}>
          {value > 0 ? "+" : ""}
          {formatValue(value, "price", 0)}
        </span>
      );
    },
  },
  {
    key: "exit_reason",
    header: "Why closed",
    render: (row) => {
      if (row.exit_reason === null || row.exit_reason === undefined || row.exit_reason === "") {
        return <span className="muted">—</span>;
      }
      const reason = String(row.exit_reason);
      return EXIT_WORD[reason] ?? reason;
    },
  },
];

/**
 * Server-side range: a browser-side filter over 200 rows is a lie by default.
 *
 * "Today" is the day of the engine session, which with the template of this instance
 * starts at 00:00 UTC, not browser midnight: with another time zone,
 * Record and the "Today" card at the beginning would count different operations with
 * the same word. If the snapshot shows the actual opening of the session, send
 *that one: a New York template doesn't open at midnight UTC.
 */
export function periodStart(
  period: Period,
  now: Date = new Date(),
  sessionOpen: string | null = null,
): string | undefined {
  if (period === "all") return undefined;
  if (period === "today") {
    const opened = sessionOpen ? Date.parse(sessionOpen) : NaN;
    if (Number.isFinite(opened)) return new Date(opened).toISOString();
    return new Date(
      Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()),
    ).toISOString();
  }
  // "Month" is the current month, not the last thirty days: that's what "30d" is for.
  if (period === "month") {
    return new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1)).toISOString();
  }
  const days = period === "week" ? 7 : 30;
  return new Date(now.getTime() - days * 86_400_000).toISOString();
}

const COLUMNS: Column<Row>[] = [
  { key: "closed_ts", header: "Closing", render: (row) => formatDateTime(String(row.closed_ts)) },
  { key: "symbol", header: "Instrument" },
  { key: "side", header: "Side" },
  { key: "units", header: "Units" },
  { key: "entry_price", header: "Entry", render: (row) => formatValue(toFinite(row.entry_price), "price") },
  { key: "exit_price", header: "Exit", render: (row) => formatValue(toFinite(row.exit_price), "price") },
  { key: "pnl_net", header: "Net P&L", render: (row) => formatValue(toFinite(row.pnl_net), "price") },
  { key: "r_multiple", header: "R", render: (row) => formatValue(toFinite(row.r_multiple), "ratio") },
  { key: "exit_reason", header: "Reason" },
  { key: "mode", header: "Mode" },
];

const TRADE_LIMIT = 200;
// The table stays at 200 so as not to paint thousands of rows; the summary uses the
// maximum that the CSV already allows to not call half a story "total".
const SUMMARY_LIMIT = 5000;

/**
 * The table shows at most `TRADE_LIMIT` trades. When it arrives just
 * that number is cut out and keeping it quiet would turn "everything" into "the latest": the
 * note says it and offers the output (limit the period or CSV).
 */
export function rowsNote(count: number): string | null {
  if (count < TRADE_LIMIT) return null;
  // The CSV also has a cap (5000): saying so prevents anyone from believing that
  // exports "all" when the range is even longer. With exactly 200 rows
  // It is not known if there are more: the notice speaks of a possibility, not a fact.
  return `Reached the limit of ${TRADE_LIMIT}: older trades may exist. Narrow the period or use the CSV (up to 5000 rows) to see them.`;
}

export interface HistorySummary {
  rows: number;
  priced: number;
  missing: number;
  wins: number;
  losses: number;
  flats: number;
  grossWin: number;
  grossLoss: number;
  net: number | null;
  fees: number | null;
  rTotal: number | null;
  avgWin: number | null;
  avgLoss: number | null;
  best: number | null;
  worst: number | null;
  winRate: number | null;
  profitFactor: number | null;
}

function sum(values: number[]): number {
  return values.reduce((total, value) => total + value, 0);
}

/**
 * Add only what you have P&L. A `null` is not a zero: convert it to zero
 * would inflate the number of operations and mix "unmeasured" with "tied."
 */
export function summarizeHistory(rows: Row[]): HistorySummary {
  const pnls: number[] = [];
  const fees: number[] = [];
  const rs: number[] = [];
  for (const row of rows) {
    const pnl = toFinite(row.pnl_net);
    if (pnl !== null) pnls.push(pnl);
    const fee = toFinite(row.fees);
    if (fee !== null) fees.push(fee);
    const r = toFinite(row.r_multiple);
    if (r !== null) rs.push(r);
  }
  const wins = pnls.filter((value) => value > 0);
  const losses = pnls.filter((value) => value < 0);
  const grossWin = sum(wins);
  const grossLoss = sum(losses);
  return {
    rows: rows.length,
    priced: pnls.length,
    missing: rows.length - pnls.length,
    wins: wins.length,
    losses: losses.length,
    flats: pnls.filter((value) => value === 0).length,
    grossWin,
    grossLoss,
    net: pnls.length ? sum(pnls) : null,
    fees: fees.length ? sum(fees) : null,
    rTotal: rs.length ? sum(rs) : null,
    avgWin: wins.length ? grossWin / wins.length : null,
    avgLoss: losses.length ? grossLoss / losses.length : null,
    best: pnls.length ? Math.max(...pnls) : null,
    worst: pnls.length ? Math.min(...pnls) : null,
    winRate: pnls.length ? wins.length / pnls.length : null,
    // Without losses the PF has no denominator; it is painted "lossless", no 1.
    profitFactor: grossLoss < 0 ? grossWin / Math.abs(grossLoss) : null,
  };
}

function money(value: number, positiveSign = false): string {
  return `${positiveSign && value > 0 ? "+" : ""}${formatValue(value, "price", 0)}`;
}

function entry(
  label: string,
  value: number | string | null,
  format: KvEntry["format"],
  tone: KvEntry["tone"] = "neutral",
): KvEntry {
  return { label, value, format, unit: null, tone, group: null };
}

export function summaryEntries(summary: HistorySummary): Record<string, KvEntry> {
  const pf = summary.profitFactor;
  return {
    ops: entry("Operations", summary.rows, "text"),
    wins: entry("Winners", summary.wins, "text", "good"),
    losses: entry("Losers", summary.losses, "text", "bad"),
    flats: entry("Flat", summary.flats, "text"),
    ...(summary.missing > 0
      ? { missing: entry("Without P&L", summary.missing, "text", "warn") }
      : {}),
    win_rate: entry(
      "Win rate",
      summary.winRate === null ? null : summary.winRate * 100,
      "pct",
    ),
    pf: entry(
      "Profit factor",
      pf === null ? (summary.grossWin > 0 ? "∞ (lossless)" : null) : pf,
      pf === null ? "text" : "ratio",
      pf === null ? "neutral" : pf >= 1 ? "good" : "bad",
    ),
    avg_win: entry("Average profit", summary.avgWin, "price", "good"),
    avg_loss: entry("Average loss", summary.avgLoss, "price", "bad"),
    best: entry("Best operation", summary.best, "price", "good"),
    worst: entry("Worst operation", summary.worst, "price", "bad"),
    fees: entry("Fees", summary.fees, "price"),
    r_total: entry(
      "Total R",
      summary.rTotal,
      "ratio",
      summary.rTotal !== null && summary.rTotal < 0 ? "bad" : "neutral",
    ),
  };
}

function HistorySummaryView({
  rows,
  loaded,
  error,
  period,
  simple,
  truncated,
}: {
  rows: Row[];
  loaded: boolean;
  error: string | null;
  period: Period;
  simple: boolean;
  truncated: boolean;
}) {
  if (error) return <p className="empty">The summary could not be loaded.</p>;
  if (!loaded) return <p className="empty">Reading operations…</p>;
  if (rows.length === 0) return <p className="empty">There are no operations yet in this period.</p>;

  const summary = summarizeHistory(rows);
  const hasPnl = summary.priced > 0;
  const net = summary.net;
  const netTone = net === null ? "muted" : net > 0 ? "tone-good" : net < 0 ? "tone-bad" : "";
  const periodWord = PERIOD_WORDS[period];

  return (
    <>
      {truncated ? (
        <p className="tone-warn small" data-summary-limit>
          The summary adds the {SUMMARY_LIMIT} most recent trades; there may be more. Narrow
          the period so the total is exact.
        </p>
      ) : null}
      <div className="kpi-grid" data-history-summary>
        <article className="kpi">
          <span className="kpi-index" aria-hidden="true">01</span>
          <span className="kpi-label">Total won</span>
          <span className={`kpi-value ${hasPnl && summary.grossWin > 0 ? "tone-good" : ""}`}>
            {hasPnl ? money(summary.grossWin, true) : "—"}
          </span>
          <span className="kpi-foot">
            <span>{summary.wins} ganadoras</span>
            <span>{periodWord}</span>
          </span>
        </article>
        <article className="kpi">
          <span className="kpi-index" aria-hidden="true">02</span>
          <span className="kpi-label">Total lost</span>
          <span className={`kpi-value ${hasPnl && summary.grossLoss < 0 ? "tone-bad" : ""}`}>
            {hasPnl ? money(summary.grossLoss) : "—"}
          </span>
          <span className="kpi-foot">
            <span>{summary.losses} perdedoras</span>
            <span>{periodWord}</span>
          </span>
        </article>
        <article className="kpi">
          <span className="kpi-index" aria-hidden="true">03</span>
          <span className="kpi-label">Total result</span>
          <span className={`kpi-value ${netTone}`}>{net === null ? "—" : money(net, true)}</span>
          <span className="kpi-foot">
            <span>
              {summary.winRate === null
                ? "without closures"
                : `${formatValue(summary.winRate * 100, "pct", 1)} win rate`}
            </span>
            <span>{periodWord}</span>
          </span>
        </article>
        <article className="kpi">
          <span className="kpi-index" aria-hidden="true">04</span>
          <span className="kpi-label">Operations</span>
          <span className="kpi-value">{summary.rows}</span>
          <span className="kpi-foot">
            <span>
              {summary.wins} G · {summary.losses} P
            </span>
            <span>{summary.missing ? `${summary.missing} without P&L` : periodWord}</span>
          </span>
        </article>
      </div>
      {hasPnl ? (
        <section className="summary-balance" data-history-balance aria-label="Distribution of operations">
          <div className="summary-balance-head">
            <span className="summary-balance-title">Period breakdown</span>
            <span className="mono small">
              {summary.wins} G · {summary.losses} P
            </span>
          </div>
          <div
            className="summary-balance-track"
            role="img"
            aria-label={`${summary.wins} winners and ${summary.losses} losers`}
          >
            <span
              className="summary-balance-win"
              style={{ width: `${summary.wins + summary.losses > 0 ? (summary.wins / (summary.wins + summary.losses)) * 100 : 0}%` }}
            />
          </div>
          <div className="summary-balance-foot">
            <span className="tone-good">
              {summary.wins + summary.losses > 0
                ? formatValue((summary.wins / (summary.wins + summary.losses)) * 100, "pct", 0)
                : "0%"}{""}
              ganadoras
            </span>
            <span className="tone-bad">
              {summary.wins + summary.losses > 0
                ? formatValue((summary.losses / (summary.wins + summary.losses)) * 100, "pct", 0)
                : "0%"}{""}
              perdedoras
            </span>
            {summary.flats > 0 ? <span className="muted">{summary.flats} empates</span> : null}
          </div>
        </section>
      ) : null}
      {!simple ? (
        <section className="card">
          <header className="card-header">
            <h3>Summary detail</h3>
          <span className="muted small">
            {summary.rows} trades · {periodWord}
          </span>
        </header>
        <KvPanel entries={summaryEntries(summary)} />
          {summary.missing > 0 ? (
            <p className="muted small" data-summary-missing>
              {summary.missing === 1
                ? "1 operation without P&L does not enter the totals."
                : `${summary.missing} trades without P&L are not included in the totals.`}
            </p>
          ) : null}
        </section>
      ) : null}
    </>
  );
}

export function HistoryPage() {
  const { isSimple } = useUiMode();
  const { snapshot } = useStore();
  const [rows, setRows] = useState<Row[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [period, setPeriod] = useState<(typeof PERIODS)[number]>("all");
  const [view, setView] = useState<HistoryView>("trades");
  const [error, setError] = useState<string | null>(null);
  const [loadedAt, setLoadedAt] = useState<number | null>(null);
  const [nonce, setNonce] = useState(0);
  const [outcome, setOutcome] = useState<OutcomeFilter>("all");
  const [journal, setJournal] = useState<Record<string, JournalEntry>>({});
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [tagsText, setTagsText] = useState("");
  const [journalSaving, setJournalSaving] = useState(false);
  const [journalError, setJournalError] = useState<string | null>(null);
  const [tagFilter, setTagFilter] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const tick = useClock(5_000);
  const lastStart = useRef<string | undefined>(undefined);
  // Total closures cross midnight without falling; `daily_trades` restarts
  // and would make the first operations of the next day invisible until overcoming
  // the maximum of the previous one. Any change (including a reset) invalidates the list.
  const closed = snapshot?.stats as { closed?: { trades?: number } } | undefined;
  const closedTrades = typeof closed?.closed?.trades === "number" ? closed.closed.trades : null;
  const refreshAfter = closedTrades ?? snapshot?.risk.daily_trades ?? null;
  const tradesSeen = useRef<number | null>(null);
  useEffect(() => {
    if (refreshAfter === null) return;
    const previous = tradesSeen.current;
    tradesSeen.current = refreshAfter;
    if (previous !== null && refreshAfter !== previous) setNonce((value) => value + 1);
  }, [refreshAfter]);

  const sessionOpen = snapshot?.session.open_ts ?? null;
  // The relative range is anchored to midnight UTC and only changes when changing
  // day. Without this anchor, "7 days" freezes the moment it is
  // mounted the page and not even "Refresh" moves the window.
  const clock = new Date();
  const rangeDay = Date.UTC(clock.getUTCFullYear(), clock.getUTCMonth(), clock.getUTCDate());
  const start = useMemo(
    () => periodStart(period, new Date(rangeDay), sessionOpen),
    [period, sessionOpen, rangeDay],
  );

  const tableRows = rows.slice(0, TRADE_LIMIT);
  const outcomeRows = filterByOutcome(tableRows, outcome);
  const tagRows = filterByTag(outcomeRows, journal, tagFilter);
  const visibleRows = filterBySearch(tagRows, journal, search);
  const searching = search.trim() !== "";
  const journalTags = useMemo(() => {
    const all = new Set<string>();
    for (const entry of Object.values(journal)) {
      for (const tag of entry.tags ?? []) all.add(tag);
    }
    return Array.from(all).sort();
  }, [journal]);

  useEffect(() => {
    let cancelled = false;
    // Older test doubles mock only `trades`; a missing reader is not a crash.
    if (typeof api.journal !== "function") return;
    api
      .journal()
      .then((data) => {
        if (!cancelled) setJournal(data?.entries ?? {});
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [nonce]);

  const selectedRow = selectedId
    ? (tableRows.find((row) => String(row.id ?? "") === selectedId) ?? null)
    : null;
  const selectedLabel = selectedRow
    ? [
        selectedRow.side ? sideLabel(String(selectedRow.side)) : "—",
        String(selectedRow.symbol ?? ""),
        selectedRow.closed_ts ? formatDateTime(String(selectedRow.closed_ts)) : "—",
      ]
        .filter(Boolean)
        .join(" · ")
    : "";

  const openJournal = (row: Row) => {
    const id = String(row.id ?? "");
    if (!id) return;
    const entry = journal[id];
    setSelectedId(id);
    setNote(entry?.note ?? "");
    setTagsText((entry?.tags ?? []).join(", "));
    setJournalError(null);
  };

  const closeJournal = () => {
    setSelectedId(null);
    setJournalError(null);
  };

  const saveJournal = async () => {
    if (!selectedId) return;
    setJournalSaving(true);
    setJournalError(null);
    const tags = tagsText
      .split(",")
      .map((tag) => tag.trim().toLowerCase())
      .filter(Boolean);
    try {
      const saved = await api.saveJournal(Number(selectedId), { note, tags });
      setJournal((current) => {
        const next = { ...current };
        if (saved.cleared) delete next[selectedId];
        else next[selectedId] = saved;
        return next;
      });
      closeJournal();
    } catch (cause) {
      setJournalError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setJournalSaving(false);
    }
  };

  const clearJournal = async () => {
    if (!selectedId) return;
    setJournalSaving(true);
    setJournalError(null);
    try {
      await api.clearJournal(Number(selectedId));
      setJournal((current) => {
        const next = { ...current };
        delete next[selectedId];
        return next;
      });
      closeJournal();
    } catch (cause) {
      setJournalError(cause instanceof Error ? cause.message : String(cause));
    } finally {
      setJournalSaving(false);
    }
  };

  const journalColumn: Column<Row> = {
    key: "journal",
    header: "journal",
    render: (row) => {
      const id = String(row.id ?? "");
      const entry = journal[id];
      return (
        <div className="journal-cell">
          {entry ? (
            <>
              {entry.note ? <span className="journal-cell-note">{entry.note}</span> : null}
              {entry.tags?.length ? (
                <span className="journal-cell-tags">
                  {entry.tags.map((tag) => (
                    <span key={tag} className="journal-tag">
                      {tag}
                    </span>
                  ))}
                </span>
              ) : null}
            </>
          ) : (
            <span className="muted">—</span>
          )}
          <button
            type="button"
            className="journal-edit"
            data-journal-open={id}
            onClick={() => openJournal(row)}
          >
            {entry ? "edit" : "add note"}
          </button>
        </div>
      );
    },
  };
  const columns = isSimple ? [...SIMPLE_COLUMNS, journalColumn] : [...COLUMNS, journalColumn];

  useEffect(() => {
    let cancelled = false;
    // When changing periods, the old rows no longer belong to that range:
    // Leaving them on while the answer arrives is teaching another period.
    // When you refresh the same period yes they remain: delete them and return to
    // pintarlas solo produce un parpadeo.
    if (lastStart.current !== start) {
      lastStart.current = start;
      setRows([]);
      setLoaded(false);
      setLoadedAt(null);
    }
    setError(null);
    api
      .trades({ limit: SUMMARY_LIMIT, start })
      .then((data) => {
        if (cancelled) return;
        setRows(data as unknown as Row[]);
        setLoaded(true);
        setLoadedAt(Date.now());
      })
      .catch((cause: Error) => {
        if (!cancelled) setError(cause.message);
      });
    return () => {
      cancelled = true;
    };
  }, [start, nonce]);

  return (
    <div className="page">
      <h2 className="page-title">
        Record
        <span className="muted small">
          {/* With the bot closing operations, a list without a reading date
              It reads like "this is all there is right now." */}
          {loadedAt !== null
            ? `read ${ageLabel(tick.getTime() - loadedAt)}`
            : error
              ? "no reading"
              : "reading…"}
        </span>
        <button
          type="button"
          className="btn btn-ghost page-title-action"
          onClick={() => setNonce((value) => value + 1)}
        >
          Refresh
        </button>
      </h2>
      <div className="history-controls">
        <div className="button-row history-views" role="tablist" aria-label="History view">
          {HISTORY_VIEWS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={view === item.id}
              className={view === item.id ? "btn active" : "btn"}
              onClick={() => setView(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <span className="history-divider" aria-hidden="true" />
        <div className="button-row history-periods" role="group" aria-label="Periodo">
          {PERIODS.map((value) => (
            <button
              key={value}
              type="button"
              className={value === period ? "btn active" : "btn"}
              aria-pressed={value === period}
              onClick={() => setPeriod(value)}
            >
              {PERIOD_WORDS[value]}
            </button>
          ))}
          <a className="btn" href={api.tradesCsvUrl({ start })} download data-history-csv>
            export csv
          </a>
        </div>
      </div>
      {view === "trades" && rows.length > 0 ? (
        <div className="button-row history-outcomes" role="group" aria-label="Outcome filter">
          {OUTCOMES.map((value) => (
            <button
              key={value}
              type="button"
              className={value === outcome ? "btn active" : "btn"}
              aria-pressed={value === outcome}
              data-outcome={value}
              onClick={() => setOutcome(value)}
            >
              {OUTCOME_WORDS[value]}
            </button>
          ))}
          {outcome !== "all" ? (
            <span className="muted small" data-outcome-note>
              showing {outcomeRows.length} of {tableRows.length} trades
            </span>
          ) : null}
        </div>
      ) : null}
      {view === "trades" && rows.length > 0 && journalTags.length > 0 ? (
        <div className="button-row journal-tags" role="group" aria-label="Journal tags">
          <span className="muted small">journal tags</span>
          <button
            type="button"
            className={tagFilter === null ? "btn active" : "btn"}
            aria-pressed={tagFilter === null}
            data-journal-tag="all"
            onClick={() => setTagFilter(null)}
          >
            all tags
          </button>
          {journalTags.map((tag) => (
            <button
              key={tag}
              type="button"
              className={tagFilter === tag ? "btn active" : "btn"}
              aria-pressed={tagFilter === tag}
              data-journal-tag={tag}
              onClick={() => setTagFilter(tagFilter === tag ? null : tag)}
            >
              {tag}
            </button>
          ))}
          {tagFilter ? (
            <span className="muted small" data-tag-note>
              showing {tagRows.length} of {outcomeRows.length} trades
            </span>
          ) : null}
        </div>
      ) : null}
      {view === "trades" && rows.length > 0 ? (
        <div className="history-search">
          <label className="history-search-field">
            <span className="muted small">search trades</span>
            <input
              data-history-search
              type="search"
              value={search}
              placeholder="symbol, reason, note or tag"
              aria-label="Search trades"
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
          {searching ? (
            <>
              <span className="muted small" data-search-note>
                showing {visibleRows.length} of {tagRows.length} trades
              </span>
              <button
                type="button"
                className="journal-edit"
                data-search-clear
                onClick={() => setSearch("")}
              >
                clear search
              </button>
            </>
          ) : null}
        </div>
      ) : null}
      {isSimple && view === "trades" ? (
        <p className="simple-lead">
          Each line is an already closed operation. The result is money, already discounted the commissions.
        </p>
      ) : null}
      {isSimple && view === "summary" ? (
        <p className="simple-lead">
          Period totals: only closed operations and money after commissions.
        </p>
      ) : null}
      {period === "today" && snapshot?.session.label ? (
        <p className="muted small" data-today-session>
          "Today" counts from when session {snapshot.session.label} opened
          {sessionOpen ? ` (${formatDateTime(sessionOpen)})` : ""}.
        </p>
      ) : null}
      {error ? <p className="tone-bad">{error}</p> : null}
      {view === "trades" ? (
        <section className="card">
          {selectedRow ? (
            <form
              className="journal-editor"
              data-journal-editor
              onSubmit={(event) => {
                event.preventDefault();
                void saveJournal();
              }}
              onKeyDown={(event) => {
                if (event.key === "Escape") closeJournal();
              }}
            >
              <div className="journal-editor-head">
                <span className="journal-editor-title">journal · {selectedLabel}</span>
                <button type="button" className="journal-edit" onClick={closeJournal}>
                  close
                </button>
              </div>
              <label className="journal-field">
                <span>note</span>
                <textarea
                  data-journal-note
                  value={note}
                  maxLength={600}
                  rows={2}
                  placeholder="what happened and why"
                  onChange={(event) => setNote(event.target.value)}
                />
              </label>
              <label className="journal-field">
                <span>tags</span>
                <input
                  data-journal-tags
                  value={tagsText}
                  placeholder="comma separated, up to 5"
                  onChange={(event) => setTagsText(event.target.value)}
                />
              </label>
              {journalError ? (
                <p className="tone-bad small" data-journal-error>
                  {journalError}
                </p>
              ) : null}
              <div className="journal-editor-actions">
                <button type="submit" className="btn" data-journal-save disabled={journalSaving}>
                  {journalSaving ? "saving…" : "save note"}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost"
                  data-journal-clear
                  disabled={journalSaving}
                  onClick={() => void clearJournal()}
                >
                  clear
                </button>
              </div>
            </form>
          ) : null}
          <DynamicTable
            rows={visibleRows}
            columns={columns}
            emptyLabel={
              loaded
                ? rows.length > 0
                  ? searching
                    ? "No trades match the search"
                    : tagFilter
                      ? "No trades with that tag"
                      : outcome !== "all"
                        ? outcome === "wins"
                          ? "No winning trades in this period"
                          : "No losing trades in this period"
                        : isSimple
                          ? "There are no operations yet"
                          : "No registered operations"
                  : isSimple
                    ? "There are no operations yet"
                    : "No registered operations"
                : error
                  ? "Operations could not be loaded"
                  : "Reading trades…"
            }
            rowKey={(row) =>
              String(row.id ?? `${row.closed_ts}-${row.symbol}-${row.side}-${row.entry_price}`)
            }
          />
          {rowsNote(tableRows.length) ? (
            <p className="muted small">{rowsNote(tableRows.length)}</p>
          ) : null}
        </section>
      ) : (
        <HistorySummaryView
          rows={rows}
          loaded={loaded}
          error={error}
          period={period}
          simple={isSimple}
          truncated={rows.length >= SUMMARY_LIMIT}
        />
      )}
    </div>
  );
}