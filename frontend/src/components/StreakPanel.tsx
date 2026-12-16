import type { StreakOutcome, StreakSpan, StreakSummary } from "../api";

/**
 * Streak and behaviour card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/streaks`: the server reads
 * the closes oldest first and the card never recomputes a number from a
 * sample it does not have. A missing rate prints a dash; a rate with fewer
 * than `MIN_STREAK_SAMPLE` closes says so next to the figure.
 */
export const MIN_STREAK_SAMPLE = 5;

export interface RateLine {
  key: string;
  label: string;
  trades: number;
  wins: number;
  rate: number | null;
  /** True when the sample reached the floor and the rate can be named. */
  ready: boolean;
}

function count(value: unknown): number {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? Math.floor(number) : 0;
}

/** The three conditional rates, in a fixed order, reading the server payload. */
export function rateLines(
  summary: Pick<StreakSummary, "after_loss" | "after_win" | "after_two_losses">,
): RateLine[] {
  const rows: [string, string, StreakOutcome | undefined][] = [
    ["after_loss", "After a loss", summary.after_loss],
    ["after_two_losses", "After two losses", summary.after_two_losses],
    ["after_win", "After a win", summary.after_win],
  ];
  return rows.map(([key, label, outcome]) => {
    const trades = count(outcome?.trades);
    const wins = count(outcome?.wins);
    const raw = outcome?.win_rate;
    const rate = typeof raw === "number" && Number.isFinite(raw) && trades > 0 ? raw : null;
    return { key, label, trades, wins, rate, ready: rate !== null && trades >= MIN_STREAK_SAMPLE };
  });
}

/** The running streak in words; a flat or empty history has no run. */
export function streakText(current: StreakSummary["current"] | undefined): string {
  const kind = current?.kind;
  const run = count(current?.count);
  if ((kind !== "win" && kind !== "loss") || run === 0) return "no run";
  const noun = kind === "win" ? (run === 1 ? "win" : "wins") : run === 1 ? "loss" : "losses";
  return `${run} ${noun} in a row`;
}

export function currentStartNote(current: StreakSummary["current"] | undefined): string {
  const start = String(current?.started_ts ?? "").slice(0, 10);
  const run = count(current?.count);
  if (run === 0 || !start) return "no closed trades yet";
  return `since ${start}`;
}

/** A longest run with its dates; the ISO date is printed, not localised. */
export function spanText(span: StreakSpan | undefined): string {
  const run = count(span?.count);
  if (run === 0) return "—";
  const start = String(span?.started_ts ?? "").slice(0, 10);
  const end = String(span?.ended_ts ?? "").slice(0, 10);
  const label = `${run} in a row`;
  if (!start) return label;
  if (!end || end === start) return `${label} · ${start}`;
  return `${label} · ${start} to ${end}`;
}

export function rateText(line: RateLine): string {
  if (line.trades === 0 || line.rate === null) return "—";
  const closes = `${line.trades} ${line.trades === 1 ? "close" : "closes"}`;
  const pct = `${Math.round(line.rate * 100)}% · ${closes}`;
  return line.ready ? pct : `${pct} · small sample`;
}

export function StreakPanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: StreakSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-streaks>
        <header className="card-header">
          <h3>Streaks and behaviour</h3>
        </header>
        <p className="empty">
          {error ? "Streaks could not be loaded." : loading ? "Loading…" : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const lines = rateLines(summary);
  const measured = count(summary.measured);
  const flats = count(summary.flats);
  const unmeasured = count(summary.unmeasured);
  return (
    <section className="card" data-streaks>
      <header className="card-header">
        <h3>Streaks and behaviour</h3>
        <span className="badge" data-streak-measured>
          {measured} measured {measured === 1 ? "close" : "closes"}
          {flats > 0 ? ` · ${flats} flat` : ""}
          {unmeasured > 0 ? ` · ${unmeasured} unmeasured` : ""}
        </span>
      </header>
      <div className="streak-grid">
        <div className="streak-cell" data-streak-current>
          <span className="streak-label">Current run</span>
          <strong className="streak-value">{streakText(summary.current)}</strong>
          <span className="muted small">{currentStartNote(summary.current)}</span>
        </div>
        <div className="streak-cell" data-streak-longest-win>
          <span className="streak-label">Longest winning run</span>
          <strong className="streak-value">{spanText(summary.longest_win)}</strong>
        </div>
        <div className="streak-cell" data-streak-longest-loss>
          <span className="streak-label">Longest losing run</span>
          <strong className="streak-value">{spanText(summary.longest_loss)}</strong>
        </div>
      </div>
      <ul className="streak-rate-list">
        {lines.map((line) => (
          <li key={line.key} className="streak-rate-row" data-streak-rate={line.key}>
            <span className="streak-label">{line.label}</span>
            <span className="streak-rate-value">{rateText(line)}</span>
          </li>
        ))}
      </ul>
      <p className="muted small streak-note">
        Close order, oldest first. A flat close breaks a run and stays out of the rate after a
        loss or a win; an unmeasured close is skipped. Fewer than {MIN_STREAK_SAMPLE} closes is a
        small sample. This describes the paper record only.
      </p>
    </section>
  );
}
