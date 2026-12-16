import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import type { StrategyComparisonResponse, StrategyComparisonRow } from "../api";

function pct(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

function num(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return value.toFixed(digits);
}

function verdictLabel(row: StrategyComparisonRow): string {
  if (row.error) return "error";
  const verdict = row.gates?.verdict;
  if (verdict) return verdict.toLowerCase();
  return row.trades > 0 ? "unchecked" : "no trades";
}

function EquityMini({ values }: { values: number[] }) {
  const path = useMemo(() => {
    const points = values.filter((value) => Number.isFinite(value));
    if (points.length < 2) return "";
    const min = Math.min(...points);
    const max = Math.max(...points);
    const span = max - min || 1;
    return points
      .map((value, index) => {
        const x = (index / (points.length - 1)) * 100;
        const y = 24 - ((value - min) / span) * 20;
        return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }, [values]);
  if (!path) return <span className="muted small">—</span>;
  return (
    <svg
      className="compare-spark"
      viewBox="0 0 100 26"
      role="img"
      aria-label="equity curve of the comparison run"
      preserveAspectRatio="none"
    >
      <path d={path} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
    </svg>
  );
}

function csvCell(value: string | number | null | undefined): string {
  const text = value === null || value === undefined ? "" : String(value);
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function comparisonCsv(data: StrategyComparisonResponse): string {
  const header = [
    "strategy_id",
    "active",
    "trades",
    "win_rate_pct",
    "expectancy_r",
    "max_drawdown",
    "pnl_net",
    "verdict",
    "failed_gates",
  ];
  const lines = data.rows.map((row) => {
    const metrics = (row.metrics ?? {}) as Record<string, number | null>;
    return [
      row.strategy_id,
      row.active ? "yes" : "no",
      row.trades,
      metrics.win_rate === null || metrics.win_rate === undefined
        ? ""
        : (metrics.win_rate * 100).toFixed(2),
      metrics.expectancy_r ?? "",
      metrics.max_drawdown ?? "",
      metrics.pnl_net ?? "",
      verdictLabel(row),
      (row.gates?.failed ?? []).join(" "),
    ]
      .map(csvCell)
      .join(",");
  });
  return [header.join(","), ...lines].join("\n") + "\n";
}

export function comparisonJson(data: StrategyComparisonResponse): string {
  return (
    JSON.stringify(
      {
        format: "ezur-bot.strategy-comparison.v1",
        dataset: data.dataset,
        active: data.active,
        generated_at: data.generated_at,
        rows: data.rows,
      },
      null,
      2,
    ) + "\n"
  );
}

/**
 * Read-only comparison of the installed strategies on one seed dataset.
 *
 * It uses the same backtest runner as the Laboratory (risk, fees, fills), but
 * saves nothing and does not choose a winner: the gate verdict and the failed
 * gate names sit next to every number. The CSV export carries the table as-is.
 */
export const COMPARE_SORTS = [
  { id: "server", label: "server order" },
  { id: "expectancy_r", label: "expectancy" },
  { id: "win_rate", label: "win rate" },
  { id: "max_drawdown", label: "max drawdown" },
  { id: "pnl_net", label: "pnl" },
  { id: "trades", label: "trades" },
  { id: "name", label: "name" },
] as const;

export type ComparisonSort = (typeof COMPARE_SORTS)[number]["id"];

function sortValue(row: StrategyComparisonRow, sort: ComparisonSort): number | null {
  if (sort === "trades") return Number.isFinite(row.trades) ? row.trades : null;
  const metrics = (row.metrics ?? {}) as Record<string, unknown>;
  const value = Number(metrics[sort]);
  return metrics[sort] === null || metrics[sort] === undefined || !Number.isFinite(value) ? null : value;
}

/** Pure display sort: server order stays untouched, missing values always sit last, ties keep server order. */
export function sortComparisonRows(
  rows: StrategyComparisonRow[],
  sort: ComparisonSort,
): StrategyComparisonRow[] {
  if (sort === "server") return rows;
  const indexed = rows.map((row, index) => ({ row, index }));
  indexed.sort((left, right) => {
    if (sort === "name") {
      const order = left.row.strategy_id.localeCompare(right.row.strategy_id);
      return order !== 0 ? order : left.index - right.index;
    }
    const a = sortValue(left.row, sort);
    const b = sortValue(right.row, sort);
    if (a === null && b === null) return left.index - right.index;
    if (a === null) return 1;
    if (b === null) return -1;
    if (a !== b) return b - a;
    return left.index - right.index;
  });
  return indexed.map((item) => item.row);
}

export function StrategyCompareCard() {
  const [data, setData] = useState<StrategyComparisonResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sort, setSort] = useState<ComparisonSort>("server");

  const load = useCallback(() => {
    let alive = true;
    setLoading(true);
    api
      .strategyComparison()
      .then((next) => {
        if (!alive) return;
        setData(next);
        setError(null);
      })
      .catch((cause: unknown) => {
        if (!alive) return;
        setError(cause instanceof Error && cause.message ? cause.message : "could not compare the strategies");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => load(), [load]);

  const rows = useMemo(() => sortComparisonRows(data?.rows ?? [], sort), [data, sort]);
  const sortLabel = COMPARE_SORTS.find((item) => item.id === sort)?.label ?? "server order";

  const exportFile = (body: string, type: string, extension: string) => {
    if (!data) return;
    const blob = new Blob([body], { type });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `strategy-comparison-${new Date().toISOString().slice(0, 10)}.${extension}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const exportCsv = () => {
    if (!data) return;
    exportFile(comparisonCsv(data), "text/csv;charset=utf-8", "csv");
  };

  const exportJson = () => {
    if (!data) return;
    exportFile(comparisonJson(data), "application/json;charset=utf-8", "json");
  };

  return (
    <section className="card compare-card" data-strategy-compare data-state={loading ? "loading" : error ? "error" : "ready"}>
      <header className="card-header">
        <div>
          <h3>strategy comparison</h3>
          <p className="muted small compare-note">
            {data?.dataset?.note ?? "same seed dataset · same engine, fees and risk as paper · not a recommendation"}
          </p>
        </div>
        <div className="compare-actions">
          <label className="compare-sort">
            sort
            <select
              data-compare-sort
              aria-label="sort strategies"
              value={sort}
              onChange={(event) => setSort(event.target.value as ComparisonSort)}
            >
              {COMPARE_SORTS.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            className="btn btn-ghost"
            data-compare-refresh
            onClick={load}
            disabled={loading}
          >
            {loading ? "checking…" : "refresh"}
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            data-compare-csv
            onClick={exportCsv}
            disabled={!data || !data.rows.length}
          >
            export csv
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            data-compare-json
            onClick={exportJson}
            disabled={!data || !data.rows.length}
          >
            export json
          </button>
        </div>
      </header>

      {error ? (
        <p className="empty tone-warn" data-compare-error>
          {error}
        </p>
      ) : null}

      {data ? (
        <div className="compare-scroll">
          <table className="compare-table" data-compare-table>
            <thead>
              <tr>
                <th>strategy</th>
                <th>trades</th>
                <th>win rate</th>
                <th>expectancy</th>
                <th>max dd</th>
                <th>pnl</th>
                <th>equity</th>
                <th>verdict</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const metrics = (row.metrics ?? {}) as Record<string, number | null>;
                const failed = row.gates?.failed ?? [];
                return (
                  <tr
                    key={row.strategy_id}
                    data-compare-row={row.strategy_id}
                    className={row.active ? "is-active" : undefined}
                  >
                    <td>
                      <span className="compare-name">
                        {row.strategy_id}
                        {row.active ? <span className="badge badge-running">active</span> : null}
                      </span>
                      {row.strategy_version ? <span className="muted small"> v{row.strategy_version}</span> : null}
                    </td>
                    <td>{row.trades}</td>
                    <td>{pct(metrics.win_rate)}</td>
                    <td>{metrics.expectancy_r === null || metrics.expectancy_r === undefined ? "—" : `${num(metrics.expectancy_r, 2)} R`}</td>
                    <td>{metrics.max_drawdown === null || metrics.max_drawdown === undefined ? "—" : num(metrics.max_drawdown, 1)}</td>
                    <td className={(metrics.pnl_net ?? 0) > 0 ? "tone-good" : (metrics.pnl_net ?? 0) < 0 ? "tone-bad" : undefined}>
                      {metrics.pnl_net === null || metrics.pnl_net === undefined ? "—" : num(metrics.pnl_net, 1)}
                    </td>
                    <td className="compare-spark-cell">
                      <EquityMini values={row.equity ?? []} />
                    </td>
                    <td>
                      <span
                        className={`badge ${verdictLabel(row) === "pass" ? "badge-running" : failed.length ? "badge-error" : ""}`}
                        title={failed.length ? `failed: ${failed.join(", ")}` : row.error ?? row.gates?.verdict ?? ""}
                      >
                        {verdictLabel(row)}
                      </span>
                      {failed.length ? (
                        <span className="muted small compare-failed">{failed.slice(0, 2).join(" · ")}</span>
                      ) : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}

      {data ? (
        <p className="muted small compare-foot" data-compare-foot>
          {data.dataset.label}
          {data.dataset.id ? ` · dataset ${data.dataset.id}` : ""}
          {data.dataset.rows ? ` · ${data.dataset.rows} rows` : ""} · active {data.active} · {data.rows.length} strategies
          {sort !== "server" ? ` · sorted by ${sortLabel}` : ""}
        </p>
      ) : null}
    </section>
  );
}
