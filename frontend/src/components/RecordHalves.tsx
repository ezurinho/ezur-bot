import { useMemo } from "react";
import { formatDate, formatDateTime, toFinite } from "../utils";

type Trade = Record<string, unknown>;

export const MIN_HALF_SAMPLE = 8;

export interface HalfSummary {
  label: string;
  from: string | null;
  to: string | null;
  trades: number;
  wins: number;
  losses: number;
  flat: number;
  winRate: number | null;
  net: number;
}

export interface HalvesResult {
  first: HalfSummary;
  second: HalfSummary;
  measured: number;
  skipped: number;
  enough: boolean;
}

interface Measured {
  at: number;
  iso: string;
  pnl: number;
}

function summarize(label: string, rows: Measured[]): HalfSummary {
  const wins = rows.filter((row) => row.pnl > 0).length;
  const losses = rows.filter((row) => row.pnl < 0).length;
  return {
    label,
    from: rows[0]?.iso ?? null,
    to: rows[rows.length - 1]?.iso ?? null,
    trades: rows.length,
    wins,
    losses,
    flat: rows.length - wins - losses,
    winRate: rows.length ? wins / rows.length : null,
    net: rows.reduce((sum, row) => sum + row.pnl, 0),
  };
}

/**
 * Split the measured closes by close order, not at random.
 *
 * A random split lets neighbouring trades land on both sides. The first half
 * is the older record and the second half is the newer one, so the reader sees
 * whether the result kept its sign. A row without a result or a close time
 * stays out: it is counted in `skipped`, not turned into a zero.
 */
export function splitHalves(
  trades: Trade[],
  minimum = MIN_HALF_SAMPLE,
): HalvesResult | null {
  const measured: Measured[] = trades
    .map((trade) => {
      const pnl = toFinite(trade.pnl_net);
      const at = Date.parse(String(trade.closed_ts ?? ""));
      if (pnl === null || !Number.isFinite(at)) return null;
      return { at, iso: new Date(at).toISOString(), pnl };
    })
    .filter((row): row is Measured => row !== null)
    .sort((left, right) => left.at - right.at);
  if (measured.length < 2) return null;
  const cut = Math.ceil(measured.length / 2);
  return {
    first: summarize("First half", measured.slice(0, cut)),
    second: summarize("Second half", measured.slice(cut)),
    measured: measured.length,
    skipped: trades.length - measured.length,
    enough: measured.length >= minimum,
  };
}

function money(value: number): string {
  return `${value > 0 ? "+" : ""}${value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

/** A plain sentence about the sign and the size of the second half. */
export function halvesNote(halves: HalvesResult | null, minimum = MIN_HALF_SAMPLE): string {
  if (!halves) {
    return "At least two measured closes with a close time are needed.";
  }
  const { first, second } = halves;
  if (!halves.enough) {
    return `Only ${halves.measured} measured closes. ${minimum} are needed before the split can say anything about stability.`;
  }
  if (first.net === 0 || second.net === 0) {
    return "One half is flat. The split does not show a stable result.";
  }
  const firstSign = first.net > 0 ? "up" : "down";
  const secondSign = second.net > 0 ? "up" : "down";
  if (firstSign !== secondSign) {
    return "The sign flipped between halves. Do not treat the result as stable.";
  }
  if (firstSign === "down") {
    return "Both halves are negative. This record does not show a stable edge.";
  }
  const share = Math.round((second.net / first.net) * 100);
  return `Both halves are positive. The second half is ${share}% of the first half's net result.`;
}

function rangeLabel(half: HalfSummary): string {
  if (!half.from || !half.to) return "No close time";
  return `${formatDate(half.from)} to ${formatDate(half.to)}`;
}

function winRateLabel(half: HalfSummary): string {
  return half.winRate === null ? "—" : `${Math.round(half.winRate * 100)}%`;
}

export function RecordHalves({
  trades,
  loading = false,
  error = false,
}: {
  trades: Trade[];
  loading?: boolean;
  error?: boolean;
}) {
  const halves = useMemo(() => splitHalves(trades), [trades]);
  const note = halvesNote(halves);
  const scale = halves
    ? Math.max(1, Math.abs(halves.first.net), Math.abs(halves.second.net))
    : 1;

  return (
    <section className="card halves-card" data-record-halves aria-labelledby="halves-title">
      <header className="card-header">
        <h3 id="halves-title">Record halves</h3>
        <span className="badge">
          {halves ? `last ${halves.measured} measured` : "no measured closes"}
        </span>
      </header>
      {error ? (
        <p className="empty tone-warn">Could not load the trade history for this card.</p>
      ) : !halves ? (
        <p className="empty">
          {loading
            ? "Reading the trade history…"
            : "At least two measured closes with a close time are needed."}
        </p>
      ) : (
        <>
          <div className="halves-chart" aria-hidden="true">
            <div className="halves-scale">
              <span>loss</span>
              <span>0</span>
              <span>gain</span>
            </div>
            {[halves.first, halves.second].map((half) => {
              const width = Math.max(2, (Math.abs(half.net) / scale) * 50);
              return (
                <div className="halves-row" key={half.label}>
                  <span className="halves-label">
                    {half.label}
                    <small>{rangeLabel(half)}</small>
                  </span>
                  <span className="halves-track">
                    <span className="halves-mid" />
                    <span
                      className={`halves-bar ${half.net >= 0 ? "up" : "down"}`}
                      style={{ "--half-width": `${width}%` } as React.CSSProperties}
                    />
                  </span>
                  <span
                    className={`halves-value ${
                      half.net > 0 ? "tone-good" : half.net < 0 ? "tone-bad" : ""
                    }`}
                  >
                    {money(half.net)}
                  </span>
                </div>
              );
            })}
          </div>
          <p className="halves-note" data-halves-note>
            {note}
            {halves.skipped > 0
              ? ` ${halves.skipped} close${halves.skipped === 1 ? "" : "s"} with no result or time stay out.`
              : ""}
          </p>
          <table className="sr-only">
            <caption>Record halves: first half and second half of the measured closes</caption>
            <thead>
              <tr>
                <th scope="col">Half</th>
                <th scope="col">From</th>
                <th scope="col">To</th>
                <th scope="col">Closes</th>
                <th scope="col">Wins</th>
                <th scope="col">Losses</th>
                <th scope="col">Win rate</th>
                <th scope="col">Net result</th>
              </tr>
            </thead>
            <tbody>
              {[halves.first, halves.second].map((half) => (
                <tr key={half.label}>
                  <th scope="row">{half.label}</th>
                  <td>{half.from ? formatDateTime(half.from) : "—"}</td>
                  <td>{half.to ? formatDateTime(half.to) : "—"}</td>
                  <td>{half.trades}</td>
                  <td>{half.wins}</td>
                  <td>{half.losses}</td>
                  <td>{winRateLabel(half)}</td>
                  <td>{money(half.net)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small halves-note">
            Older half on top, newer half below. Bars start at zero and share one scale. A
            screen-reader table carries the same rows. Paper data only. made by ezur.
          </p>
        </>
      )}
    </section>
  );
}
