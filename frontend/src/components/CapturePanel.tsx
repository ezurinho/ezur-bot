import type { CaptureSummary, CaptureTopRow } from "../api";

/**
 * Profit capture card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/capture`: the server ranks
 * the winning closes and the card never recomputes a share from a sample it
 * does not have. A missing share prints a dash; fewer than ten measured closes
 * says "small sample" next to the figures.
 */
export const MIN_CAPTURE_SAMPLE = 10;

export interface CaptureCell {
  key: "1" | "3" | "5";
  label: string;
  share: string;
  without: string;
  count: number;
  ready: boolean;
  hint: string;
}

function finite(value: unknown): number | null {
  if (typeof value !== "number" || !Number.isFinite(value)) return null;
  return value;
}

export function capturePct(value: unknown, places = 1): string {
  const number = finite(value);
  if (number === null) return "—";
  return `${number.toFixed(places)}%`;
}

export function captureMoney(value: unknown, places = 2): string {
  const number = finite(value);
  if (number === null) return "—";
  const sign = number > 0 ? "+" : "";
  return `${sign}${number.toFixed(places)}`;
}

/** The three top-N cells in a fixed order, reading the server payload. */
export function captureCells(summary: CaptureSummary): CaptureCell[] {
  const ready = summary.ready === true;
  const top = summary.top ?? {};
  const specs: Array<{ key: "1" | "3" | "5"; label: string; hint: string }> = [
    { key: "1", label: "Best close", hint: "Share of the gross profit held by the single best winning close" },
    { key: "3", label: "Top 3", hint: "Share of the gross profit held by the three best winning closes" },
    { key: "5", label: "Top 5", hint: "Share of the gross profit held by the five best winning closes" },
  ];
  return specs.map((spec) => {
    const row: CaptureTopRow | undefined = top[spec.key];
    return {
      key: spec.key,
      label: spec.label,
      share: capturePct(row?.share_pct),
      without: captureMoney(row?.without_pnl),
      count: Math.max(0, Math.floor(Number(row?.count) || 0)),
      ready,
      hint: spec.hint,
    };
  });
}

export function CapturePanel({
  summary,
  loading = false,
  error = false,
}: {
  summary: CaptureSummary | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (!summary) {
    return (
      <section className="card" data-capture>
        <header className="card-header">
          <h3>Profit capture</h3>
        </header>
        <p className="empty">
          {error ? "Profit capture could not be loaded." : loading ? "Loading…" : "No closed trades yet."}
        </p>
      </section>
    );
  }
  const cells = captureCells(summary);
  const measured = Math.max(0, Math.floor(Number(summary.measured) || 0));
  const unmeasured = Math.max(0, Math.floor(Number(summary.unmeasured) || 0));
  const small = !summary.ready || measured < MIN_CAPTURE_SAMPLE;
  const rows = Array.isArray(summary.rows) ? summary.rows.slice(0, 5) : [];
  return (
    <section className="card capture-card" data-capture>
      <header className="card-header">
        <h3>Profit capture</h3>
        <span className="badge" data-capture-measured>
          {measured} measured {measured === 1 ? "close" : "closes"}
          {unmeasured > 0 ? ` · ${unmeasured} unmeasured` : ""}
        </span>
      </header>
      <div className="capture-grid">
        {cells.map((cell) => (
          <div key={cell.key} className="capture-cell" data-capture-top={cell.key} title={cell.hint}>
            <span className="capture-label">{cell.label}</span>
            <strong className="capture-value">{cell.share}</strong>
            <span className="capture-without muted small">
              without: {cell.without}
              {cell.count > 0 ? ` · ${cell.count} ${cell.count === 1 ? "close" : "closes"}` : ""}
            </span>
            {small && cell.share !== "—" ? <span className="muted small">small sample</span> : null}
          </div>
        ))}
      </div>
      {rows.length ? (
        <ol className="capture-list" aria-label="Best winning closes">
          {rows.map((row, index) => (
            <li
              key={`${row.rank ?? index}-${row.id ?? index}`}
              className="capture-row"
              data-capture-row={row.rank ?? index + 1}
            >
              <span className="capture-rank">{String(row.rank ?? index + 1).padStart(2, "0")}</span>
              <span className="capture-row-money">{captureMoney(row.pnl_net)}</span>
              <span className="capture-row-share">{capturePct(row.share_pct)}</span>
              <span className="capture-row-cum muted small">cum {capturePct(row.cumulative_pct)}</span>
              <span className="capture-row-date muted small">{row.date ?? "—"}</span>
            </li>
          ))}
        </ol>
      ) : (
        <p className="empty">No winning close yet.</p>
      )}
      <p className="muted small capture-note">
        Winning closes ranked best first, as a share of the gross profit. &quot;Without&quot; is the net
        result once those closes are removed. Fewer than {MIN_CAPTURE_SAMPLE} measured closes is a
        small sample. This describes the paper record only.
      </p>
    </section>
  );
}
