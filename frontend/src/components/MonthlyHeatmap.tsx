import { useMemo, useState } from "react";
import {
  MONTH_NAMES,
  monthlyCellText,
  monthlyLevel,
  monthlyPct,
  monthlyReturns,
  monthlySummaryLine,
  monthlyTone,
  type MonthlyCell,
} from "../monthly";

/**
 * Monthly returns heatmap: one row per year, one cell per month. The colour
 * shows the sign and the size of the month; the click shows the money and the
 * trade count.
 */
export function MonthlyHeatmap({
  rows,
  initialCapital,
  loading,
}: {
  rows: Array<Record<string, unknown>> | null;
  initialCapital?: number | null;
  loading?: boolean;
}) {
  const view = useMemo(() => monthlyReturns(rows ?? [], initialCapital), [rows, initialCapital]);
  const [selected, setSelected] = useState<string | null>(null);
  const selectedCell: MonthlyCell | null = useMemo(() => {
    if (!selected) return null;
    for (const year of view.years) {
      for (const cell of year.months) {
        if (cell && `${cell.year}-${cell.month}` === selected) return cell;
      }
    }
    return null;
  }, [selected, view]);

  if (loading || rows === null) {
    return (
      <section className="card monthly-card" data-monthly>
        <header className="card-header">
          <h3>Monthly returns</h3>
        </header>
        <p className="empty">Loading…</p>
      </section>
    );
  }
  if (view.trades === 0) {
    return (
      <section className="card monthly-card" data-monthly>
        <header className="card-header">
          <h3>Monthly returns</h3>
          <span className="badge">waiting for closes</span>
        </header>
        <p className="empty">No closed trades yet.</p>
      </section>
    );
  }
  const years = [...view.years].reverse();
  return (
    <section className="card monthly-card" data-monthly>
      <header className="card-header">
        <h3>Monthly returns</h3>
        <span className="badge">
          {view.years.length} year{view.years.length === 1 ? "" : "s"}
        </span>
      </header>
      <p className="muted small" data-monthly-summary>
        {monthlySummaryLine(view)}
      </p>
      <div className="monthly-scroll">
        <table className="monthly-table">
          <thead>
            <tr>
              <th scope="col">Year</th>
              {MONTH_NAMES.map((name) => (
                <th scope="col" key={name}>
                  {name}
                </th>
              ))}
              <th scope="col">Year</th>
            </tr>
          </thead>
          <tbody>
            {years.map((year) => (
              <tr key={year.year}>
                <th scope="row">{year.year}</th>
                {year.months.map((cell, index) => {
                  if (!cell) {
                    return (
                      <td key={index} className="monthly-slot">
                        <span className="monthly-empty" aria-hidden="true">
                          ·
                        </span>
                      </td>
                    );
                  }
                  const key = `${cell.year}-${cell.month}`;
                  const tone = monthlyTone(cell.returnPct, cell.pnl);
                  const level = monthlyLevel(cell.returnPct);
                  return (
                    <td key={index} className="monthly-slot">
                      <button
                        type="button"
                        className={`monthly-cell ${tone} level-${level}${selected === key ? " selected" : ""}`}
                        data-monthly-cell={key}
                        title={monthlyCellText(cell)}
                        aria-pressed={selected === key}
                        onClick={() => setSelected(key)}
                      >
                        {monthlyPct(cell.returnPct)}
                      </button>
                    </td>
                  );
                })}
                <td
                  className={`monthly-year ${monthlyTone(year.returnPct, year.pnl)}`}
                  data-monthly-year={year.year}
                  title={`${year.year}: ${monthlyPct(year.returnPct)} · ${year.trades} trades`}
                >
                  {monthlyPct(year.returnPct)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selectedCell ? (
        <p className="monthly-detail" data-monthly-detail>
          {monthlyCellText(selectedCell)}
        </p>
      ) : (
        <p className="muted small">Click a month to see the money and the trade count.</p>
      )}
    </section>
  );
}
