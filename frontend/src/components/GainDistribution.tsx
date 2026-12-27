import { formatValue, toFinite } from "../utils";

type Trade = Record<string, unknown>;

export interface GainBucket {
  label: string;
  wins: number;
  losses: number;
  net: number;
}

const EDGES = [50, 100, 250, 500, 1000];

/** "up to $50", "$50 to $100", ..., "$1,000 and up". */
function money(value: number): string {
  return value.toLocaleString("en-US");
}

export function gainLabels(edges: number[] = EDGES): string[] {
  const labels: string[] = [];
  let from = 0;
  for (const edge of edges) {
    labels.push(from === 0 ? `up to $${money(edge)}` : `$${money(from)} to $${money(edge)}`);
    from = edge;
  }
  labels.push(`$${money(from)} and up`);
  return labels;
}

/**
 * The size of the wins and the losses side by side.
 *
 * A trade lands in the bucket of its absolute result, so the reader sees at a
 * glance whether the gains are many small ones or a few big ones and how the
 * losses compare. A row without a measured result stays out.
 */
export function gainBuckets(trades: Trade[], edges: number[] = EDGES): GainBucket[] {
  const labels = gainLabels(edges);
  const buckets: GainBucket[] = labels.map((label) => ({ label, wins: 0, losses: 0, net: 0 }));
  for (const trade of trades) {
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null || pnl === 0) continue;
    const size = Math.abs(pnl);
    let slot = edges.findIndex((edge) => size < edge);
    if (slot === -1) slot = edges.length;
    const bucket = buckets[slot];
    if (pnl > 0) bucket.wins += 1;
    else bucket.losses += 1;
    bucket.net += pnl;
  }
  return buckets;
}

export function gainDistributionLine(buckets: GainBucket[]): string {
  const wins = buckets.reduce((sum, row) => sum + row.wins, 0);
  const losses = buckets.reduce((sum, row) => sum + row.losses, 0);
  const net = buckets.reduce((sum, row) => sum + row.net, 0);
  if (!wins && !losses) return "No measured closes yet.";
  return `${wins} ${wins === 1 ? "win" : "wins"} and ${losses} ${
    losses === 1 ? "loss" : "losses"
  } · net ${net > 0 ? "+" : ""}${formatValue(net, "price", 2)}`;
}

export function GainDistribution({
  trades,
  loading,
  error,
}: {
  trades: Trade[] | null;
  loading?: boolean;
  error?: boolean;
}) {
  if (error) return <p className="empty">Could not load the trades.</p>;
  if (loading || trades === null) return <p className="empty">Loading…</p>;
  const buckets = gainBuckets(trades);
  const max = Math.max(1, ...buckets.map((row) => Math.max(row.wins, row.losses)));
  return (
    <section className="card" data-gain-distribution>
      <header className="card-header">
        <h3>Distribution of gains</h3>
        <span className="badge">size of each result</span>
      </header>
      <ul className="gain-list">
        {buckets.map((row) => (
          <li key={row.label} data-gain-bucket={row.label}>
            <span className="gain-label">{row.label}</span>
            <span className="gain-bars" aria-hidden="true">
              <i
                className="gain-bar gain-win"
                style={{ width: `${(row.wins / max) * 100}%` }}
              />
              <i
                className="gain-bar gain-loss"
                style={{ width: `${(row.losses / max) * 100}%` }}
              />
            </span>
            <span className="gain-count mono" data-gain-counts>
              {row.wins} / {row.losses}
            </span>
          </li>
        ))}
      </ul>
      <p className="muted small" data-gain-line>
        {gainDistributionLine(buckets)} · each row shows wins / losses
      </p>
    </section>
  );
}
