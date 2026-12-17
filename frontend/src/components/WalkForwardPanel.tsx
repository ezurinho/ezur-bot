import type {
  WalkForwardCombination,
  WalkForwardDeflated,
  WalkForwardKey,
  WalkForwardReport,
} from "../api";
import { formatValue } from "../utils";

/**
 * Walk-forward lab card (Statistics · Performance).
 *
 * Everything on screen comes from `GET /api/stats/walk-forward`: the server
 * runs every parameter set over consecutive development windows and returns
 * the full table. The card reports the table and never chooses a winner; the
 * note says so and the holdout stays sealed.
 */

export const WF_WINDOW_OPTIONS = [2, 3, 4, 5, 6] as const;
export const WF_DAY_OPTIONS = [3, 5, 10] as const;

function paramsKey(params: Record<string, string | number | boolean>): string {
  return JSON.stringify(
    Object.keys(params)
      .sort()
      .map((key) => [key, params[key]]),
  );
}

export function paramsLabel(params: Record<string, string | number | boolean>): string {
  const keys = Object.keys(params).sort();
  if (keys.length === 0) return "default params";
  return keys.map((key) => `${key} ${params[key]}`).join(" · ");
}

/** Combinations in the server ranking order, without inventing missing sets. */
export function orderedCombinations(report: WalkForwardReport): WalkForwardCombination[] {
  const byKey = new Map(
    report.combinations.map((item) => [paramsKey(item.params), item] as const),
  );
  const ordered: WalkForwardCombination[] = [];
  const seen = new Set<string>();
  for (const params of report.ranking ?? []) {
    const key = paramsKey(params);
    const item = byKey.get(key);
    if (item && !seen.has(key)) {
      ordered.push(item);
      seen.add(key);
    }
  }
  for (const item of report.combinations) {
    const key = paramsKey(item.params);
    if (!seen.has(key)) {
      ordered.push(item);
      seen.add(key);
    }
  }
  return ordered;
}

export function bestCombination(report: WalkForwardReport): WalkForwardCombination | null {
  return orderedCombinations(report)[0] ?? null;
}

export function percentText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${Math.round(value * 100)}%`;
}

export function rText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)} R`;
}

export function moneyText(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${formatValue(value, "price")}`;
}

export function windowSpanText(report: WalkForwardReport): string {
  const windows = report.windows ?? [];
  if (windows.length === 0) return "—";
  const first = windows[0];
  const last = windows[windows.length - 1];
  return `${first.first_day} → ${last.last_day}`;
}

export function verdictText(verdict: string): string {
  const normalized = (verdict || "").trim().toUpperCase();
  if (normalized === "APROBADA") return "approved";
  if (normalized === "RECHAZADA") return "rejected";
  if (normalized === "INCONCLUSO") return "inconclusive";
  return normalized ? normalized.toLowerCase() : "no verdict";
}

export function summaryText(report: WalkForwardReport): string {
  const best = bestCombination(report);
  if (!best) return "no parameter sets";
  return `${paramsLabel(best.params)} leads by mean expectancy`;
}

/**
 * One line for the penalty line under the summary: raw mean, the correction
 * and the corrected mean. A report from an older server has no `deflated`
 * block and the line stays out.
 */
export function deflatedLine(deflated: WalkForwardDeflated | null | undefined): string {
  if (!deflated || typeof deflated.deflated_r !== "number") return "";
  const raw = rText(deflated.mean_r);
  const penalty = rText(-Math.abs(deflated.penalty_r));
  const corrected = rText(deflated.deflated_r);
  if (!deflated.spread_known) {
    return `${raw} raw · ${deflated.trials} ${deflated.trials === 1 ? "set" : "sets"} · too few windows to adjust`;
  }
  if (deflated.penalty_r === 0) {
    return `${raw} raw · no penalty (one set, flat windows)`;
  }
  return `${raw} raw ${penalty} · deflated ${corrected} (${deflated.trials} ${deflated.trials === 1 ? "set" : "sets"})`;
}

/** Grid text from the keys of the active strategy: `key=default` joined by `;`. */
export function defaultGrid(keys: WalkForwardKey[]): string {
  return keys
    .filter((item) => item.default !== null && item.default !== undefined)
    .map((item) => `${item.key}=${item.default}`)
    .join(";");
}

/**
 * A grid suggestion for one axis: the default plus one neighbouring value
 * inside the schema bounds. A switch or a key without a usable default gives
 * an empty string, which the caller skips.
 */
export function suggestAxis(key: WalkForwardKey): string {
  if (key.default === null || key.default === undefined) return "";
  const base = Number(key.default);
  if (!Number.isFinite(base)) return "";
  const lower = key.exclusive_minimum !== null && key.exclusive_minimum !== undefined ? Number(key.exclusive_minimum) : key.minimum;
  const upper = key.maximum;
  const step = key.type === "integer" ? 1 : 0.5;
  let other = base + step;
  if (typeof upper === "number" && other > upper) other = base - step;
  if (typeof lower === "number" && other <= lower) other = base + step;
  if (typeof upper === "number" && other > upper) return "";
  const format = (value: number) =>
    key.type === "integer" ? String(Math.round(value)) : String(Number(value.toFixed(2)));
  return `${key.key}=${format(base)},${format(other)}`;
}

/** Keys part of `grid` text that the strategy does not declare. */
export function unknownGridKeys(grid: string, keys: WalkForwardKey[]): string[] {
  const known = new Set(keys.map((item) => item.key));
  const unknown: string[] = [];
  for (const chunk of grid.split(";")) {
    const part = chunk.trim();
    if (!part || !part.includes("=")) continue;
    const key = part.split("=", 1)[0].trim();
    if (key && !known.has(key) && !unknown.includes(key)) unknown.push(key);
  }
  return unknown;
}

export function walkForwardFile(
  report: WalkForwardReport,
  now: Date = new Date(),
): { blob: Blob; filename: string } {
  return {
    blob: new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json;charset=utf-8",
    }),
    filename: `ezur-bot-walk-forward-${now.toISOString().slice(0, 10)}.json`,
  };
}

export function downloadWalkForward(report: WalkForwardReport): void {
  const { blob, filename } = walkForwardFile(report);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  // Firefox drops a download when the anchor is outside the document or its
  // URL is revoked in the same tick.
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

export function WalkForwardPanel({
  report,
  loading = false,
  error = null,
  windows,
  days,
  grid,
  keys = [],
  onWindowsChange,
  onDaysChange,
  onGridChange,
  onRun,
  onExport,
  onExportCanonical,
}: {
  report: WalkForwardReport | null;
  loading?: boolean;
  error?: string | null;
  windows: number;
  days: number;
  grid: string;
  keys?: WalkForwardKey[];
  onWindowsChange?: (value: number) => void;
  onDaysChange?: (value: number) => void;
  onGridChange?: (value: string) => void;
  onRun?: () => void;
  onExport?: () => void;
  onExportCanonical?: (report: WalkForwardReport) => void;
}) {
  const ordered = report ? orderedCombinations(report) : [];
  const best = ordered[0] ?? null;
  const positive = best ? Math.round(best.consistency * (best.windows || 1)) : 0;
  const totalTrades = ordered.reduce((sum, item) => sum + item.trades, 0);
  const axes = report?.grid?.axes ?? [];
  const unknown = keys.length > 0 ? unknownGridKeys(grid, keys) : [];
  return (
    <section className="card walk-forward" data-walk-forward>
      <header className="card-header">
        <h3>Walk-forward lab</h3>
        <span className="badge" data-wf-badge>
          {report
            ? `${report.windows.length} windows · ${ordered.length} ${ordered.length === 1 ? "set" : "sets"}`
            : loading
              ? "running…"
              : "read-only"}
        </span>
      </header>
      <div className="wf-controls" data-wf-controls>
        <label className="mc-field">
          <span>windows</span>
          <select
            data-wf-windows
            value={windows}
            onChange={(event) => onWindowsChange?.(Number(event.target.value))}
          >
            {WF_WINDOW_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="mc-field">
          <span>days</span>
          <select
            data-wf-days
            value={days}
            onChange={(event) => onDaysChange?.(Number(event.target.value))}
          >
            {WF_DAY_OPTIONS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label className="mc-field wf-grid-field">
          <span>grid</span>
          <input
            data-wf-grid
            value={grid}
            onChange={(event) => onGridChange?.(event.target.value)}
            aria-label="parameter grid"
            placeholder="fast=5,9;slow=21"
            spellCheck={false}
          />
        </label>
        <button type="button" className="btn" data-wf-run onClick={() => onRun?.()}>
          run
        </button>
        <button
          type="button"
          className="btn btn-ghost"
          data-wf-export
          onClick={() => onExport?.()}
          disabled={!report}
        >
          export json
        </button>
        {onExportCanonical ? (
          <button
            type="button"
            className="btn btn-ghost"
            data-wf-export-canonical
            onClick={() => {
              if (report) onExportCanonical(report);
            }}
            disabled={!report}
            title="canonical server export: sorted keys, byte-stable"
          >
            server json
          </button>
        ) : null}
      </div>
      {keys.length > 0 ? (
        <div className="wf-keys" data-wf-keys>
          <span className="muted small">keys</span>
          {keys.map((item) => {
            const suggestion = suggestAxis(item);
            return (
              <button
                key={item.key}
                type="button"
                className="btn btn-ghost wf-key"
                data-wf-key={item.key}
                title={
                  `${item.type}${item.minimum !== null && item.minimum !== undefined ? ` · min ${item.minimum}` : ""}` +
                  `${item.exclusive_minimum !== null && item.exclusive_minimum !== undefined ? ` (${item.exclusive_minimum})` : ""}` +
                  `${item.maximum !== null && item.maximum !== undefined ? ` · max ${item.maximum}` : ""}` +
                  `${suggestion ? ` · click to add ${suggestion}` : ""}`
                }
                disabled={!suggestion}
                onClick={() => {
                  if (!suggestion) return;
                  const current = grid.trim();
                  const key = item.key;
                  const rest = current
                    .split(";")
                    .map((chunk) => chunk.trim())
                    .filter((chunk) => chunk && chunk.split("=", 1)[0].trim() !== key);
                  onGridChange?.([...rest, suggestion].join(";"));
                }}
              >
                {item.key}
                <span className="wf-key-bound">
                  {item.minimum !== null && item.minimum !== undefined ? item.minimum : ""}
                  {item.maximum !== null && item.maximum !== undefined ? `–${item.maximum}` : ""}
                </span>
              </button>
            );
          })}
        </div>
      ) : null}
      {unknown.length > 0 ? (
        <p className="wf-warning muted small" data-wf-unknown>
          not a parameter of this strategy: {unknown.join(", ")}
        </p>
      ) : null}
      {!report ? (
        <p className="empty">
          {error
            ? `Walk-forward could not be loaded. ${error}`
            : loading
              ? "Loading…"
              : "No walk-forward table yet."}
        </p>
      ) : (
        <>
          <div className="mc-grid wf-summary" data-wf-summary>
            <div className="mc-cell" data-wf-cell="span">
              <span className="mc-label">Window span</span>
              <strong className="mc-value">{windowSpanText(report)}</strong>
              <span className="muted small">
                {report.windows.reduce((sum, item) => sum + item.days, 0)} sessions · strategy{" "}
                {report.strategy}
              </span>
            </div>
            <div className="mc-cell" data-wf-cell="consistency">
              <span className="mc-label">Best consistency</span>
              <strong className="mc-value">{best ? percentText(best.consistency) : "—"}</strong>
              <span className="muted small">
                {best ? `${positive} of ${best.windows} windows positive` : "no sets"}
              </span>
            </div>
            <div className="mc-cell" data-wf-cell="expectancy">
              <span className="mc-label">Mean expectancy</span>
              <strong className="mc-value">{best ? rText(best.mean_expectancy_r) : "—"}</strong>
              <span className="muted small" data-wf-deflated>
                {report.deflated
                  ? deflatedLine(report.deflated)
                  : best
                    ? paramsLabel(best.params)
                    : "no sets"}
              </span>
            </div>
            <div className="mc-cell" data-wf-cell="worst">
              <span className="mc-label">Worst window</span>
              <strong className="mc-value">{best ? moneyText(best.worst_window_pnl) : "—"}</strong>
              <span className="muted small">best set by mean expectancy</span>
            </div>
            <div className="mc-cell" data-wf-cell="trades">
              <span className="mc-label">Closed trades</span>
              <strong className="mc-value">{totalTrades}</strong>
              <span className="muted small">across every set and window</span>
            </div>
          </div>
          {report.grid ? (
            <div className="wf-axes" data-wf-axes>
              <span className="muted small" data-wf-grid-summary>
                {report.grid.summary}
              </span>
              {axes.map((axis) => (
                <span key={axis.key} className="wf-axis" data-wf-axis={axis.key}>
                  <b>{axis.key}</b> {axis.values.join(" · ")}
                </span>
              ))}
            </div>
          ) : null}
          <div className="wf-table-wrap">
            <table className="dynamic-table wf-table" data-wf-table>
              <caption className="sr-only">Walk-forward parameter sets</caption>
              <thead>
                <tr>
                  <th>set</th>
                  <th>mean R</th>
                  <th>worst</th>
                  <th>positive</th>
                  <th>trades</th>
                </tr>
              </thead>
              <tbody>
                {ordered.map((item, index) => (
                  <tr
                    key={paramsKey(item.params)}
                    data-wf-row
                    data-active={index === 0 ? "true" : "false"}
                  >
                    <td>{paramsLabel(item.params)}</td>
                    <td className={item.mean_expectancy_r > 0 ? "tone-good" : item.mean_expectancy_r < 0 ? "tone-bad" : ""}>
                      {rText(item.mean_expectancy_r)}
                    </td>
                    <td className={item.worst_window_pnl > 0 ? "tone-good" : item.worst_window_pnl < 0 ? "tone-bad" : ""}>
                      {moneyText(item.worst_window_pnl)}
                    </td>
                    <td>
                      <span className="wf-meter" aria-hidden="true">
                        <span style={{ width: `${Math.max(0, Math.min(1, item.consistency)) * 100}%` }} />
                      </span>{" "}
                      {percentText(item.consistency)}
                    </td>
                    <td>{item.trades}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {best ? (
            <div className="wf-windows" data-wf-breakdown>
              <header className="card-header">
                <h3>window breakdown</h3>
                <span className="muted small">{paramsLabel(best.params)}</span>
              </header>
              <ul className="wf-window-list">
                {best.runs.map((run) => (
                  <li key={run.window} data-wf-window={run.window}>
                    <b>W{run.window}</b>
                    <span className="wf-window-dates">
                      {run.first_day} → {run.last_day}
                    </span>
                    <span>{run.trades} trades</span>
                    <span className={run.expectancy_r > 0 ? "tone-good" : run.expectancy_r < 0 ? "tone-bad" : ""}>
                      {rText(run.expectancy_r)}
                    </span>
                    <span className={run.pnl_net > 0 ? "tone-good" : run.pnl_net < 0 ? "tone-bad" : ""}>
                      {moneyText(run.pnl_net)}
                    </span>
                    <span className="wf-verdict">{verdictText(run.verdict)}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          <p className="muted small wf-note" data-wf-note>
            {report.note}
            {report.request
              ? ` · ${report.request.days_per_window} sessions/window · ${report.request.bars} bars`
              : ""}
          </p>
        </>
      )}
    </section>
  );
}
