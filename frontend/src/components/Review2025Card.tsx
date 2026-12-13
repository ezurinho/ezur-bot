import { useEffect, useState } from "react";

import { api, type BacktestRunResponse } from "../api";
import type { Review2025, ReviewOpenPosition, ReviewRow } from "../types";
import { EquityChart } from "./EquityChart";

const FALLBACK_DATASET = "data/BTC_15m_2025.csv";
const FALLBACK_WINDOW = { from: "2025-01-01", to: "2026-01-01" };

function money(value: number | null | undefined, signed = true): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const prefix = signed && value > 0 ? "+" : "";
  return `${prefix}${value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} $`;
}

function percent(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const prefix = value > 0 ? "+" : "";
  return `${prefix}${(value * 100).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} %`;
}

function ratio(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 3,
    maximumFractionDigits: 3,
  });
}

function integer(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString(undefined, { maximumFractionDigits: 0 });
}

function price(value: number | null): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function utc(iso: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const day = date.toLocaleDateString(undefined, {
    day: "2-digit",
    month: "short",
    year: "2-digit",
    timeZone: "UTC",
  });
  const time = date.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  });
  return `${day} ${time} UTC`;
}

function sourceName(source: string): string {
  const [path, ...suffix] = source.split("·");
  const name = path.trim().split("/").pop() ?? source;
  return suffix.length > 0 ? `${name} · ${suffix.join("·").trim()}` : name;
}

function tone(value: number | null): string {
  if (typeof value !== "number" || value === 0) return "";
  return value > 0 ? "tone-good" : "tone-bad";
}

function verdictTone(verdict: string): string {
  if (verdict === "APROBADA") return "tone-good";
  if (verdict === "RECHAZADA") return "tone-bad";
  return "tone-warn";
}

function signedR(value: number | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${Math.round(value)} R`;
}

function RunMetric({
  label,
  value,
  tone: metricTone,
}: {
  label: string;
  value: string;
  tone?: "good" | "bad";
}) {
  return (
    <div className="lab-metric">
      <span className="lab-metric-label">{label}</span>
      <b className={metricTone ? `tone-${metricTone}` : undefined}>{value}</b>
    </div>
  );
}

function PositionCell({ position }: { position: ReviewOpenPosition | null }) {
  if (!position) return <span className="review-position muted">none</span>;

  if (position.kind === "spot") {
    return (
      <span className="review-position">
        <strong>BTC spot held</strong>
        <span>entry {price(position.entry_price)} · opened {utc(position.opened_ts)}</span>
        <span>without stop or objective until the cut</span>
      </span>
    );
  }

  const side =
    position.side === "long" ? "Long" : position.side === "short" ? "Short" : position.side;
  return (
    <span className="review-position">
      <strong>
        {side} {integer(position.units)} u
      </strong>
      <span>
        entry {price(position.entry_price)} · opened {utc(position.opened_ts)}
      </span>
      <span>
        stop {price(position.stop_price)} · target {price(position.target_price)}
      </span>
      {position.entry_fees !== null ? (
        <span>entry fees {money(position.entry_fees, false)}</span>
      ) : null}
    </span>
  );
}

function ReviewRowView({ row }: { row: ReviewRow }) {
  const pnlText = row.pnl_usd !== null ? money(row.pnl_usd) : percent(row.return_pct);
  const pnlFoot = row.pnl_usd !== null ? percent(row.return_pct) : row.note;
  return (
    <tr>
      <td>
        <span className="review-run">{row.label}</span>
        <span className="review-source" title={row.source}>
          {sourceName(row.source)}
        </span>
      </td>
      <td className="num">{integer(row.trades)}</td>
      <td className="num">
        <span className={`review-value ${tone(row.return_pct)}`}>{pnlText}</span>
        {pnlFoot ? <span className="review-foot">{pnlFoot}</span> : null}
      </td>
      <td className="num">
        <span className="review-value">{ratio(row.profit_factor)}</span>
        {row.fees !== null ? <span className="review-foot">fees {money(row.fees, false)}</span> : null}
      </td>
      <td className="num">
        <span className={`review-value ${row.drawdown_pct ? "tone-bad" : ""}`}>
          {percent(row.drawdown_pct)}
        </span>
        {row.drawdown_usd !== null ? (
          <span className="review-foot">{money(row.drawdown_usd, false)}</span>
        ) : null}
      </td>
      <td>
        <PositionCell position={row.open_position} />
      </td>
    </tr>
  );
}

function RunSummary({
  run,
  dataset,
  window,
  artifactHash,
}: {
  run: BacktestRunResponse;
  dataset: string;
  window: { from: string; to: string };
  artifactHash: string | null;
}) {
  const metrics = run.metrics;
  // G6 and the CLI report measure DD on closed transactions. He
  // endpoint devuelve esa vista aparte porque `metrics` es pico-valle marked
  // to market and it is not the number that the door uses.
  const drawdown = run.metrics_closed?.max_drawdown ?? metrics.max_drawdown;
  const failed = run.validation.outcomes.filter((gate) => gate.status === "fail");
  const notMeasured = run.validation.outcomes.filter(
    (gate) => gate.status === "not_measured",
  );
  const sameProfile = artifactHash !== null && run.config_hash === artifactHash;
  const expectancyTone =
    typeof metrics.expectancy_r !== "number" || metrics.expectancy_r === 0
      ? undefined
      : metrics.expectancy_r > 0
        ? "good"
        : "bad";

  return (
    <section className="review-run-panel" data-review-run-result>
      <header className="review-run-head">
        <div>
          <b>Current run · active profile</b>
          <span className="muted small">
            {window.from} → {window.to} · <span className="mono">{dataset}</span>
          </span>
        </div>
        <span className={`badge ${verdictTone(run.verdict)}`}>{run.verdict}</span>
      </header>

      <div className="lab-metrics">
        <RunMetric label="Operations" value={integer(run.trades)} />
        <RunMetric
          label="Win rate"
          value={
            typeof metrics.win_rate === "number"
              ? `${Math.round(metrics.win_rate * 100)} %`
              : "—"
          }
        />
        <RunMetric label="Profit factor" value={ratio(metrics.profit_factor)} />
        <RunMetric
          label="Expectancy"
          value={signedR(metrics.expectancy_r)}
          tone={expectancyTone}
        />
        <RunMetric label="CI80 floor" value={signedR(metrics.expectancy_ci80_low)} />
        <RunMetric label="Net P&L" value={money(metrics.pnl_net)} />
        <RunMetric label="Fees" value={money(metrics.fees, false)} />
        <RunMetric label="Closed drawdown" value={money(drawdown, false)} />
      </div>

      <p className="review-run-gates">
        {failed.length > 0 ? (
          <>
            <b className="tone-bad">Failed {failed.length} {failed.length === 1 ? "gate" : "gates"}:</b>{""}
            <span className="mono">{failed.map((gate) => gate.id).join(" ")}</span>
          </>
        ) : (
          <b className="tone-good">Every measured gate passes.</b>
        )}
        {notMeasured.length > 0 ? (
          <span className="muted">
            {""}
            · not measured: <span className="mono">{notMeasured.map((gate) => gate.id).join(" ")}</span>
          </span>
        ) : null}
      </p>

      {failed.length > 0 ? (
        <ul className="review-failed-gates">
          {failed.map((gate) => (
            <li key={gate.id}>
              <b>{gate.id}</b> <span>{gate.detail}</span>
            </li>
          ))}
        </ul>
      ) : null}

      {notMeasured.length > 0 ? (
        // A gate that was not measured does not fail the run, but naming it in
        // one string hid why: “G6G12” is not a list. Say each id and its reason.
        <ul className="review-failed-gates review-not-measured" data-review-not-measured>
          {notMeasured.map((gate) => (
            <li key={gate.id}>
              <b>{gate.id}</b>{" "}
              <span>{gate.detail || gate.description || "not measured"}</span>
            </li>
          ))}
        </ul>
      ) : null}

      <p className="review-meta">
        config <span className="mono">{run.config_hash}</span> ·{""}
        {sameProfile ? (
          <span className="tone-good">same profile as the artifact</span>
        ) : (
          <span className="tone-warn">current profile differs from the artifact</span>
        )}{""}
        · run <span className="mono">{run.run_id}</span> saved in Laboratory.
      </p>
    </section>
  );
}

export function Review2025Card({ compact = false }: { compact?: boolean }) {
  const [review, setReview] = useState<Review2025 | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [run, setRun] = useState<BacktestRunResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .review2025()
      .then((payload) => {
        if (!alive) return;
        setReview(payload);
        setError(null);
      })
      .catch((reason: unknown) => {
        if (alive) setError(reason instanceof Error ? reason.message : String(reason));
      });
    return () => {
      alive = false;
    };
  }, []);

  const dataset = review?.dataset ?? FALLBACK_DATASET;
  const window = review?.window ?? FALLBACK_WINDOW;
  const artifactHash = review?.config_hash ?? null;

  const rerun = async () => {
    setRunning(true);
    setRunError(null);
    try {
      const result = await api.runBacktest(dataset, {
        stress: true,
        save: true,
        start: window.from,
        end: window.to,
      });
      setRun(result);
    } catch (reason) {
      setRunError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setRunning(false);
    }
  };

  return (
    <section
      className={`card review-card${compact ? "compact" : ""}`}
      data-review={review ? "ready" : error ? "error" : "loading"}
    >
      <header className="card-header">
        <div>
          <h3>2025 backtest · 15m profile</h3>
          <span className="muted small">
            {window.from} → {window.to} · current profile and gates
          </span>
        </div>
        <span className="badge">2025</span>
      </header>

      <div className="review-actions">
        <button
          type="button"
          className="btn btn-start"
          onClick={rerun}
          disabled={running}
          data-review-run
        >
          {running ? "Running 2025…" : "Run 2025 again"}
        </button>
        <span className="muted small">
          {running
            ? "Four passes: result, cost ×2 and determinism. It may take time."
            : "Includes G8 and G2: four passes in total."}
        </span>
      </div>

      {runError ? (
        <p className="empty tone-bad" data-review-run-error>
          The 2025 backtest did not run: {runError}
        </p>
      ) : null}

      {run ? (
        <RunSummary run={run} dataset={dataset} window={window} artifactHash={artifactHash} />
      ) : null}

      {!review ? (
        error ? (
          <p className="empty tone-warn">
            Could not load the saved comparison: {error}. You can still re-run the
            backtest with the default window and dataset.
          </p>
        ) : (
          <p className="empty">Loading artifact comparison…</p>
        )
      ) : (
        <>
          <div className="review-table-wrap">
            <table className="review-table">
              <thead>
                <tr>
                  <th scope="col">Run</th>
                  <th scope="col">Ops</th>
                  <th scope="col">P&amp;L</th>
                  <th scope="col">PF</th>
                  <th scope="col">Drawdown</th>
                  <th scope="col">Open position</th>
                </tr>
              </thead>
              <tbody>
                {review.rows.map((row) => (
                  <ReviewRowView key={row.id} row={row} />
                ))}
              </tbody>
            </table>
          </div>

          {review.equity && review.equity.points.length > 0 ? (
            <div className="review-equity" data-review-equity>
              <div className="viz-chart-label">
                <span>Equity curve · closed operations</span>
                <span>{review.equity.note}</span>
              </div>
              <EquityChart
                points={review.equity.points}
                baseline={review.initial_capital}
                height={compact ? 160 : 220}
              />
            </div>
          ) : null}

          <p className="review-meta">
            {review.note} Porcentajes sobre {review.capital_source}.
          </p>
          <p className="review-meta">
            BTC: {review.benchmark.method} · {review.benchmark.daily_closes} cierres diarios ·
            dataset <span className="mono">{review.dataset}</span>.
          </p>
        </>
      )}
    </section>
  );
}