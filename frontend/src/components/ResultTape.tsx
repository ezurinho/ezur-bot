import { useMemo } from "react";
import { formatDateTime, sideLabel, toFinite } from "../utils";

type Trade = Record<string, unknown>;

export interface TapeMark {
  key: string;
  ts: string;
  side: string;
  pnl: number;
}

/** How many measured closes fit in one row. */
export const TAPE_LIMIT = 30;

/**
 * The last measured closes, oldest first.
 *
 * A row without `pnl_net` is not a tie: it is left out and does not change the
 * streak. The list is ordered by close time so the tape reads left to right.
 */
export function tapeMarks(trades: Trade[], limit = TAPE_LIMIT): TapeMark[] {
  const measured = trades
    .map((trade) => {
      const pnl = toFinite(trade.pnl_net);
      if (pnl === null) return null;
      const ts = String(trade.closed_ts ?? "");
      return {
        key: String(trade.id ?? `${trade.side}-${ts}-${pnl}`),
        ts,
        side: String(trade.side ?? ""),
        pnl,
      };
    })
    .filter((mark): mark is TapeMark => mark !== null)
    .sort((a, b) => {
      const left = Date.parse(a.ts);
      const right = Date.parse(b.ts);
      if (!Number.isFinite(left) && !Number.isFinite(right)) return 0;
      if (!Number.isFinite(left)) return 1;
      if (!Number.isFinite(right)) return -1;
      return left - right;
    });
  return measured.slice(Math.max(0, measured.length - limit));
}

export interface TapeSummary {
  marks: number;
  wins: number;
  losses: number;
  flat: number;
  net: number;
  streak: number;
  streakSign: "win" | "loss" | null;
}

/** Wins, losses and the run at the right edge of the tape. */
export function tapeSummary(marks: TapeMark[]): TapeSummary {
  const wins = marks.filter((mark) => mark.pnl > 0).length;
  const losses = marks.filter((mark) => mark.pnl < 0).length;
  const flat = marks.filter((mark) => mark.pnl === 0).length;
  const last = marks[marks.length - 1];
  const sign = last ? (last.pnl > 0 ? "win" : last.pnl < 0 ? "loss" : null) : null;
  let streak = 0;
  if (sign) {
    for (let index = marks.length - 1; index >= 0; index -= 1) {
      const value = marks[index].pnl;
      if (sign === "win" ? value <= 0 : value >= 0) break;
      streak += 1;
    }
  }
  return {
    marks: marks.length,
    wins,
    losses,
    flat,
    net: marks.reduce((sum, mark) => sum + mark.pnl, 0),
    streak,
    streakSign: sign,
  };
}

function money(value: number): string {
  return `${value > 0 ? "+" : ""}${value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

function markLabel(mark: TapeMark): string {
  const side = mark.side ? sideLabel(mark.side) : "unknown side";
  const when = mark.ts ? formatDateTime(mark.ts) : "time not recorded";
  return `${when} · ${side} · ${money(mark.pnl)}`;
}

export function ResultTape({ trades, loading = false }: { trades: Trade[]; loading?: boolean }) {
  const marks = useMemo(() => tapeMarks(trades), [trades]);
  const summary = useMemo(() => tapeSummary(marks), [marks]);

  return (
    <section className="result-tape" data-result-tape aria-labelledby="tape-title">
      <header className="tape-head">
        <h3 id="tape-title">Result tape</h3>
        <span className="badge">
          last {summary.marks} {summary.marks === 1 ? "close" : "closes"}
        </span>
      </header>
      {summary.marks === 0 ? (
        <p className="empty">
          {loading
            ? "Reading the latest closes…"
            : "No measured close yet. The tape starts with the first one."}
        </p>
      ) : (
        <>
          <ol
            className="tape-strip"
            aria-label={`Last ${summary.marks} measured closes, oldest first`}
          >
            {marks.map((mark) => {
              const sign = mark.pnl > 0 ? "up" : mark.pnl < 0 ? "down" : "flat";
              return (
                <li
                  key={mark.key}
                  className="tape-mark"
                  data-tone={sign}
                  title={markLabel(mark)}
                >
                  <span aria-hidden="true">
                    {sign === "up" ? "+" : sign === "down" ? "−" : "·"}
                  </span>
                  <span className="sr-only">{markLabel(mark)}</span>
                </li>
              );
            })}
          </ol>
          <p className="tape-line" data-tape-summary>
            <b>{summary.marks}</b> measured closes ·{" "}
            <b className={summary.wins > 0 ? "tone-good" : undefined}>{summary.wins}</b>{" "}
            {summary.wins === 1 ? "win" : "wins"} ·{" "}
            <b className={summary.losses > 0 ? "tone-bad" : undefined}>{summary.losses}</b>{" "}
            {summary.losses === 1 ? "loss" : "losses"}
            {summary.flat > 0 ? <> · <b>{summary.flat}</b> flat</> : null}.{" "}
            {summary.streakSign
              ? `Current streak: ${summary.streak} ${
                  summary.streak === 1
                    ? summary.streakSign
                    : `${summary.streakSign}${summary.streakSign === "win" ? "s" : "es"}`
                }.`
              : "The last close is flat, so there is no current win or loss streak."}{" "}
            Net <b className={summary.net > 0 ? "tone-good" : summary.net < 0 ? "tone-bad" : undefined}>
              {money(summary.net)}
            </b>
            .
          </p>
        </>
      )}
      <p className="muted small tape-note">
        One mark per measured close, oldest on the left. A plus or a minus carries
        the sign without colour. Unmeasured closes stay out of the tape. made by ezur.
      </p>
    </section>
  );
}
