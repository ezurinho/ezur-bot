import { useEffect, useMemo, useState } from "react";
import { api, type CompareResponse, type BacktestRunResponse, type GateOutcome } from "../api";
import { AnnualBacktestCard } from "../components/AnnualBacktestCard";
import { PresetsCard } from "../components/PresetsCard";
import { PortfolioCard } from "../components/PortfolioCard";
import { dominantRejection, plainReason } from "../reasons";
import { useToast } from "../toast";
import { formatDateTime, formatValue } from "../utils";

interface StrategyInfo {
  id: string;
  version: string;
}

type Busy = "idle" | "single" | "compare";

const GATE_STATUS_LABEL: Record<string, string> = {
  pass: "passes",
  fail: "fails",
  not_measured: "not measured",
  skipped: "not applicable",
};

/** A verdict without the reason is an opinion: it is always shown which door failed. */
export function failedGates(outcomes: GateOutcome[]): GateOutcome[] {
  return outcomes.filter((gate) => gate.status === "fail");
}

/** The counter shows everything saved; the list, only eight. It is said.
 *
 * With `more`, the number of runs is not the total but the last page that
 * the server returned: it is said "at least" instead of inventing an exact figure.
 */
export function historyNote(total: number, shown = 8, more = false): string | null {
  if (total <= shown && !more) return null;
  if (more) {
    return `Showing the ${shown} most recent; at least ${total} saved runs exist.`;
  }
  return `Showing the ${shown} most recent; ${total} saved runs in total.`;
}

export function gateCounts(outcomes: GateOutcome[]) {
  return outcomes.reduce(
    (acc, gate) => {
      if (gate.status === "pass") acc.pass += 1;
      else if (gate.status === "fail") acc.fail += 1;
      else acc.pending += 1;
      return acc;
    },
    { pass: 0, fail: 0, pending: 0 },
  );
}

function toneForVerdict(verdict: string): string {
  if (verdict === "APROBADA") return "tone-good";
  if (verdict === "RECHAZADA") return "tone-bad";
  return "tone-warn";
}

function shortId(value: string | null | undefined): string {
  return value ? value.slice(0, 8) : "—";
}

/**
 * The profit factor without losses has no denominator.
 *
 * The server puts 1.0 as sentinel when there is only profit; paint it like
 * "1.00" reads as a technical tie. It is called infinite, just like in Statistics.
 */
export function pfText(metrics: Record<string, number | null | undefined>): string {
  const value = metrics.profit_factor;
  if (value === null || value === undefined) return "—";
  if ((metrics.losses ?? 0) === 0 && (metrics.wins ?? 0) > 0) return "∞";
  return String(Math.round(value));
}

export function pfTitle(metrics: Record<string, number | null | undefined>): string | undefined {
  return (metrics.losses ?? 0) === 0 && (metrics.wins ?? 0) > 0
    ? "No losses yet: the profit factor has no denominator"
    : undefined;
}

/**
 * Laboratory: test and compare strategies without touching the engine that operates.
 *
 * Runs against saved datasets (`data/`), not the live feed. It is the
 * difference between experimenting and changing the strategy of a position
 * open: nothing pressed here alters the current session.
 */
export function LabPage() {
  const { push } = useToast();
  const [datasets, setDatasets] = useState<string[]>([]);
  const [strategies, setStrategies] = useState<StrategyInfo[]>([]);
  const [dataset, setDataset] = useState("");
  const [strategy, setStrategy] = useState("");
  const [stress, setStress] = useState(false);
  const [busy, setBusy] = useState<Busy>("idle");
  const [single, setSingle] = useState<BacktestRunResponse | null>(null);
  const [compare, setCompare] = useState<CompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [history, setHistory] = useState<Record<string, unknown>[]>([]);
  // If the server trimmed the page, the list length is not the full length.
  const [historyMore, setHistoryMore] = useState(false);
  const [loaded, setLoaded] = useState(false);
  // Separate from the error of a run: a failed backtest does not mean that the
  // list of saved runs could not be read.
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    Promise.all([api.datasets(), api.backtestStrategies(), api.backtestRuns()])
      .then(([datasetsPayload, strategiesPayload, runsPayload]) => {
        if (!alive) return;
        setDatasets(datasetsPayload);
        setStrategies(strategiesPayload.items);
        setDataset(datasetsPayload[0] ?? "");
        setStrategy(strategiesPayload.active ?? strategiesPayload.items[0]?.id ?? "");
        setHistory((runsPayload.runs as Record<string, unknown>[]) ?? []);
        setHistoryMore(Boolean(runsPayload.has_more));
      })
      .catch((cause: Error) => {
        if (alive) setLoadError(cause.message);
      })
      .finally(() => {
        if (alive) setLoaded(true);
      });
    return () => {
      alive = false;
    };
  }, []);

  const counts = useMemo(
    () => (single ? gateCounts(single.validation.outcomes) : null),
    [single],
  );

  const emptyReason = useMemo(
    () => (single ? explainEmptyRun(single.trades, single.diagnostics?.rejections) : null),
    [single],
  );
  const exposureNote = useMemo(
    () => (single ? endExposureNote(single.diagnostics) : null),
    [single],
  );
  const gapsNote = useMemo(
    () => (single ? datasetNote(single.diagnostics) : null),
    [single],
  );

  const runSingle = async () => {
    if (!dataset) return;
    setBusy("single");
    setError(null);
    setCompare(null);
    try {
      const result = await api.runBacktest(dataset, { stress, save: true });
      setSingle(result);
      push({
        title: `Backtest ${result.verdict.toLowerCase()}`,
        detail: `${result.trades} trades on ${shortId(result.dataset_id)} · run ${result.run_id}`,
        tone: result.verdict === "APROBADA" ? "good" : result.verdict === "RECHAZADA" ? "bad" : "warn",
      });
      const runs = await api.backtestRuns();
      setHistory((runs.runs as Record<string, unknown>[]) ?? []);
      setHistoryMore(Boolean(runs.has_more));
    } catch (cause) {
      const detail = (cause as Error).message;
      setError(detail);
      push({ title: "The backtest did not run", detail, tone: "bad" });
    } finally {
      setBusy("idle");
    }
  };

  const runCompare = async () => {
    if (!dataset || strategies.length === 0) return;
    setBusy("compare");
    setError(null);
    setSingle(null);
    try {
      const result = await api.compareBacktests(
        dataset,
        strategies.map((item) => item.id),
      );
      setCompare(result);
      push({
        title: `Compared ${result.rows.length} strategies`,
        detail: `Same dataset ${shortId(result.dataset_id)} · group ${result.run_group}`,
        tone: "info",
      });
    } catch (cause) {
      const detail = (cause as Error).message;
      setError(detail);
      push({ title: "The comparison did not work", detail, tone: "bad" });
    } finally {
      setBusy("idle");
    }
  };

  return (
    <div className="page lab-page">
      <h2 className="page-title">
        Laboratory
        <span className="muted small page-sub">saved data · does not touch the live session</span>
      </h2>

      <AnnualBacktestCard />

      <PresetsCard />

      <PortfolioCard />

      <section className="card lab-setup">
        <div className="lab-controls">
          <label className="lab-field">
            <span>Dataset</span>
            <select value={dataset} onChange={(event) => setDataset(event.target.value)} data-lab-dataset>
              {!loaded ? <option value="">Reading datasets…</option> : null}
              {loaded && datasets.length === 0 ? (
                <option value="">
                  {loadError ? "Could not read data/" : "There are no datasets in data/"}
                </option>
              ) : null}
              {datasets.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>

          <label className="lab-field">
            <span>Strategy (single run)</span>
            <select value={strategy} onChange={(event) => setStrategy(event.target.value)} data-lab-strategy>
              {!loaded && strategies.length === 0 ? (
                <option value="">Reading strategies…</option>
              ) : null}
              {strategies.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.id} · v{item.version}
                </option>
              ))}
            </select>
          </label>

          <label className="lab-check">
            <input type="checkbox" checked={stress} onChange={(event) => setStress(event.target.checked)} />
            <span>
              Measure G8 and G2
              <small>×2 costs and determinism: three runs instead of one</small>
            </span>
          </label>
        </div>

        <div className="button-row">
          <button
            type="button"
            className="btn btn-start"
            onClick={runSingle}
            disabled={!dataset || busy !== "idle"}
            data-lab-run
          >
            {busy === "single" ? "Running…" : "Run backtest"}
          </button>
          <button
            type="button"
            className="btn"
            onClick={runCompare}
            disabled={!dataset || strategies.length === 0 || busy !== "idle"}
            data-lab-compare
          >
            {busy === "compare" ? "Comparing…" : `Compare ${strategies.length} strategies`}
          </button>
          {error ? <span className="tone-bad small">{error}</span> : null}
        </div>
      </section>

      {busy !== "idle" ? (
        <div className="card lab-running" aria-live="polite">
          <span className="lab-spinner" aria-hidden="true" />
          <div>
            <b>{busy === "single" ? "Running the backtest…" : "Comparing strategies…"}</b>
            <p className="muted small">
              {stress && busy === "single"
                ? "Includes the ×2 cost run and the determinism run: it takes three times as long."
                : "It is executed on the chosen dataset, not on the live market."}
            </p>
          </div>
        </div>
      ) : null}

      {single ? (
        <section className="card lab-result" data-lab-result>
          <header className="card-header">
            <h3>Result</h3>
            <span className={`badge ${toneForVerdict(single.verdict)}`}>{single.verdict}</span>
          </header>

          <div className="lab-ids">
            <span>
              run <b className="mono">{single.run_id}</b>
            </span>
            <span>
              dataset <b className="mono">{shortId(single.dataset_id)}</b>
            </span>
            <span>
              config <b className="mono">{single.config_hash}</b>
            </span>
          </div>

          <div className="lab-metrics">
            <LabMetric label="Operations" value={String(single.trades)} />
            <LabMetric
              label="Win rate"
              value={
                single.metrics.win_rate == null
                  ? "—"
                  : `${Math.round(single.metrics.win_rate * 100)} %`
              }
            />
            <LabMetric
              label="Profit factor"
              value={pfText(single.metrics)}
              title={pfTitle(single.metrics)}
            />
            <LabMetric
              label="Expectancy"
              value={
                single.metrics.expectancy_r == null
                  ? "—"
                  : `${Math.round(single.metrics.expectancy_r)} R`
              }
              tone={
                single.metrics.expectancy_r == null || single.metrics.expectancy_r === 0
                  ? undefined
                  : single.metrics.expectancy_r > 0
                    ? "good"
                    : "bad"
              }
            />
            <LabMetric
              label="Expected minimum (80% CI)"
              value={
                single.metrics.expectancy_ci80_low == null
                  ? "—"
                  : `${Math.round(single.metrics.expectancy_ci80_low)} R`
              }
              tone={
                single.metrics.expectancy_ci80_low == null || single.metrics.expectancy_ci80_low === 0
                  ? undefined
                  : single.metrics.expectancy_ci80_low > 0
                    ? "good"
                    : "bad"
              }
            />
            <LabMetric
              label="Max drawdown"
              value={
                single.metrics.max_drawdown == null
                  ? "—"
                  : formatValue(single.metrics.max_drawdown, "price")
              }
              tone={
                single.metrics.max_drawdown == null || single.metrics.max_drawdown === 0
                  ? undefined
                  : "bad"
              }
            />
          </div>

          {typeof single.metrics.fees === "number" ? (
            <p className="lab-cost muted small" data-lab-cost>
              Fees:{""}
              <b className="tone-cost">{formatValue(single.metrics.fees, "price")}</b>
              {single.trades > 0 ? (
                <>
                  {""}
                  ({Math.round(single.metrics.fees / single.trades)} per trade)
                </>
              ) : null}
              {single.trades > 0 ? (
                <>
                  {typeof single.metrics.pnl_gross === "number" ? (
                    <>
                      {"·"}without them the result would be{""}
                      <b
                        className={
                          single.metrics.pnl_gross > 0
                            ? "tone-good"
                            : single.metrics.pnl_gross < 0
                              ? "tone-bad"
                              : undefined
                        }
                      >
                        {formatValue(single.metrics.pnl_gross, "price")}
                      </b>
                      .
                    </>
                  ) : null}{""}
                  The 80% CI says how much to expect if luck turns against you; if it crosses zero,
                  the edge is not yet proven.
                </>
              ) : (
                <>· without operations there is no cost to separate.</>
              )}
            </p>
          ) : null}

          {emptyReason ? (
            <p className="lab-empty-reason" data-lab-empty-reason>
              {emptyReason}
            </p>
          ) : null}
          {exposureNote ? (
            <p className="tone-warn small" data-lab-exposure>
              {exposureNote}
            </p>
          ) : null}
          {gapsNote ? (
            <p className="tone-warn small" data-lab-gaps>
              {gapsNote}
            </p>
          ) : null}

          {counts ? (
            <p className="lab-gate-summary">
              <b className={counts.pass > 0 ? "tone-good" : undefined}>{counts.pass}</b> {counts.pass === 1 ? "gate passes" : "gates pass"} ·{""}
              <b className={counts.fail > 0 ? "tone-bad" : undefined}>{counts.fail}</b> {counts.fail === 1 ? "fails" : "fail"} ·{""}
              <b className={counts.pending > 0 ? "tone-warn" : undefined}>{counts.pending}</b> unmeasured
              {single.validation.not_measured.length > 0 ? (
                <span className="muted">
                  {""}
                  ({single.validation.not_measured.join(",")} requieren otra corrida)
                </span>
              ) : null}
            </p>
          ) : null}

          <ul className="gate-list">
            {single.validation.outcomes.map((gate) => (
              <li key={gate.id} className={`gate gate-${gate.status}`}>
                <span className="gate-id">{gate.id}</span>
                <span className="gate-status">{GATE_STATUS_LABEL[gate.status] ?? gate.status}</span>
                <span className="gate-desc">{gate.description}</span>
                <span className="gate-detail muted">{gate.detail}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {compare ? (
        <section className="card lab-compare" data-lab-compare>
          <header className="card-header">
            <h3>Comparison</h3>
            <span className="badge">{compare.run_group}</span>
          </header>
          <p className="muted small">
            Same dataset ({shortId(compare.dataset_id)}), same candles, same costs. Sorted by
            expectancy in R. The first row is not a recommendation: see which gates fail.
          </p>
          <div className="lab-table-wrap">
            <table className="lab-table">
              <thead>
                <tr>
                  <th>Strategy</th>
                  <th>Ops</th>
                  <th>Win rate</th>
                  <th>PF</th>
                  <th>Expectancy</th>
                  <th title="Low end of the 80% confidence interval of the expectation">
                    80% CI
                  </th>
                  <th title="Commissions paid and their weight per operation">Cost</th>
                  <th>DD</th>
                  <th>Doors</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {compare.rows.map((row, index) => {
                  const rowCounts = gateCounts(row.gates.outcomes);
                  const failed = failedGates(row.gates.outcomes).map((gate) => gate.id);
                  return (
                    <tr
                      key={row.run_id}
                      className={
                        // "Better" only if you win something: highlight the first of
                        // four losers is decorating the disaster.
                        index === 0 && row.trades > 0 && (row.metrics.expectancy_r ?? 0) > 0
                          ? "best"
                          : undefined
                      }
                    >
                      <td>
                        <b>{row.strategy_id}</b>
                        <span className="muted small"> · v{row.strategy_version}</span>
                      </td>
                      <td className="mono">{row.trades}</td>
                      <td className="mono">
                        {row.metrics.win_rate == null
                          ? "—"
                          : `${(row.metrics.win_rate * 100).toFixed(0)} %`}
                      </td>
                      <td className="mono" title={pfTitle(row.metrics)}>
                        {pfText(row.metrics)}
                      </td>
                      <td
                        className={
                          // A hope of 0.00 R in red is read as a loss:
                          // The net commission tie is neither good nor bad.
                          row.trades === 0 || row.metrics.expectancy_r == null
                            ? "mono muted"
                            : row.metrics.expectancy_r > 0
                              ? "mono tone-good"
                              : row.metrics.expectancy_r < 0
                                ? "mono tone-bad"
                                : "mono"
                        }
                      >
                        {row.trades === 0
                          ? "without operations"
                          : row.metrics.expectancy_r == null
                            ? "—"
                            : `${Math.round(row.metrics.expectancy_r)} R`}
                      </td>
                      <td
                        className={`mono ${
                          row.metrics.expectancy_ci80_low == null
                            ? "muted"
                            : (row.metrics.expectancy_ci80_low ?? 0) > 0
                              ? "tone-good"
                              : (row.metrics.expectancy_ci80_low ?? 0) < 0
                                ? "tone-bad"
                                : ""
                        }`}
                      >
                        {row.metrics.expectancy_ci80_low == null
                          ? "—"
                          : `${Math.round(row.metrics.expectancy_ci80_low)} R`}
                      </td>
                      <td className="mono">
                        {row.metrics.fees == null ? (
                          "—"
                        ) : (
                          <>
                            {formatValue(row.metrics.fees, "price")}
                            {row.trades > 0 ? (
                              <span className="muted small">
                                {""}
                                · {Math.round(row.metrics.fees / row.trades)}/op
                              </span>
                            ) : null}
                          </>
                        )}
                      </td>
                      <td className="mono">
                        {row.metrics.max_drawdown == null
                          ? "—"
                          : formatValue(row.metrics.max_drawdown, "price")}
                      </td>
                      <td>
                        <span className="gate-pills">
                          {/* A 0 in green and a 0 in red are the same lie:
                              the tone only appears when there are doors of that type. */}
                          <span className={rowCounts.pass > 0 ? "pill pill-good" : "pill"}>
                            {rowCounts.pass}
                          </span>
                          <span className={rowCounts.fail > 0 ? "pill pill-bad" : "pill"}>
                            {rowCounts.fail}
                          </span>
                          {failed.length > 0 ? (
                            <span className="muted small">{failed.join("")}</span>
                          ) : null}
                        </span>
                      </td>
                      <td>
                        <span className={`badge ${toneForVerdict(row.verdict)}`}>{row.verdict}</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {compare.rows.some((row) => row.trades === 0) ? (
            <div className="lab-zero-notes" data-lab-zero-notes>
              {compare.rows
                .filter((row) => row.trades === 0)
                .map((row) => (
                  <p key={row.run_id} className="muted small">
                    <b>{row.strategy_id}</b>: {explainEmptyRun(0, row.rejections)}
                  </p>
                ))}
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="card">
        <header className="card-header">
          <h3>Saved runs</h3>
          <span className="badge">{historyMore ? `${history.length}+` : history.length}</span>
        </header>
        {!loaded ? (
          <p className="empty">Reading the saved runs…</p>
        ) : loadError ? (
          <p className="empty">Could not read the saved runs: {loadError}</p>
        ) : history.length === 0 ? (
          <p className="empty">There are no backtests saved yet.</p>
        ) : (
          <ul className="lab-history">
            {history.slice(0, 8).map((run) => (
              <li key={String(run.run_id)}>
                <span className="mono small">{shortId(String(run.run_id))}</span>
                <span>{formatDateTime(String(run.ts))}</span>
                <span>
                  {String(run.strategy_id ?? "—")}
                  <span className="muted small">
                    {run.trades == null ? "· — ops" : ` · ${String(run.trades)} ops`}
                  </span>
                </span>
                <span className="muted small">{String(run.run_group ?? "")}</span>
              </li>
            ))}
          </ul>
        )}
        {history.length > 0 && historyNote(history.length, 8, historyMore) ? (
          <p className="muted small">{historyNote(history.length, 8, historyMore)}</p>
        ) : null}
      </section>
    </div>
  );
}

/**
 * Why a run ended without operations. Exported for testing.
 *
 * "0 operations" can mean two opposite things: the rule is never
 * complied (there is nothing to correct in the risk) or the risk discarded all
 * the signals (there is a wrong stop). Confusing them leads to touching what is not.
 */
export function explainEmptyRun(
  trades: number,
  rejections: Record<string, number> | undefined,
): string | null {
  if (trades > 0) return null;
  const total = Object.values(rejections ?? {}).reduce(
    (sum, count) => sum + (Number.isFinite(count) ? count : 0),
    0,
  );
  const top = dominantRejection(rejections);
  if (!top) {
    return "No trades: The input rule was not satisfied on any candle in the dataset.";
  }
  return `No trades: risk rejected ${total} ${total === 1 ? "signal" : "signals"}. Most common: ${plainReason(top.code)} (${top.count} ${top.count === 1 ? "time" : "times"}).`;
}

export function datasetNote(
  diagnostics: BacktestRunResponse["diagnostics"],
): string | null {
  const gaps = diagnostics?.gaps ?? 0;
  if (!Number.isFinite(gaps) || gaps <= 0) return null;
  return `The dataset is missing ${gaps} ${gaps === 1 ? "bar" : "bars"} inside a day: the result may differ from a complete file.`;
}

export function endExposureNote(
  diagnostics: BacktestRunResponse["diagnostics"],
): string | null {
  const position = diagnostics?.open_position;
  const pending = diagnostics?.pending_orders ?? 0;
  if (!position && pending <= 0) return null;
  const parts: string[] = [];
  if (position) {
    parts.push(`an open position in ${String(position.symbol ?? "an instrument")}`);
  }
  if (pending > 0) {
    parts.push(`${pending} ${pending === 1 ? "pending order" : "pending orders"}`);
  }
  return `The run ended with ${parts.join("and")}: that result is not included in the curve or metrics.`;
}

function LabMetric({
  label,
  value,
  tone,
  title,
}: {
  label: string;
  value: string;
  tone?: "good" | "bad";
  title?: string;
}) {
  return (
    <div className="lab-metric" title={title}>
      <span className="lab-metric-label">{label}</span>
      <b className={tone ? `tone-${tone}` : undefined}>{value}</b>
    </div>
  );
}