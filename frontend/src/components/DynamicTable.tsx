import { useMemo, useState, type ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
  /** Value used for the sort. Defaults to the raw row field. */
  sortValue?: (row: T) => string | number | null;
}

interface Props<T> {
  rows: T[];
  columns: Column<T>[];
  emptyLabel?: string;
  rowKey?: (row: T, index: number) => string;
}

export type SortDirection = "asc" | "desc";

function sortable(value: unknown): string | number | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value === "boolean") return value ? 1 : 0;
  const text = String(value).trim();
  if (!text) return null;
  const number = Number(text);
  return Number.isFinite(number) ? number : text.toLowerCase();
}

/**
 * Numeric values sort as numbers, text as text, and a missing value always
 * sits at the end. Ties keep the server order, so a second click never shuffles
 * equal rows.
 */
export function sortRows<T>(
  rows: T[],
  valueOf: (row: T) => unknown,
  direction: SortDirection,
): T[] {
  const sign = direction === "asc" ? 1 : -1;
  return rows
    .map((row, index) => ({ row, index, value: sortable(valueOf(row)) }))
    .sort((left, right) => {
      if (left.value === null && right.value === null) return left.index - right.index;
      if (left.value === null) return 1;
      if (right.value === null) return -1;
      const compared =
        typeof left.value === "number" && typeof right.value === "number"
          ? left.value - right.value
          : String(left.value).localeCompare(String(right.value));
      return compared * sign || left.index - right.index;
    })
    .map((item) => item.row);
}

export function DynamicTable<T extends Record<string, unknown>>({
  rows,
  columns,
  emptyLabel = "No records",
  rowKey,
}: Props<T>) {
  const [sort, setSort] = useState<{ key: string; direction: SortDirection } | null>(null);

  const ordered = useMemo(() => {
    if (!sort) return rows;
    const column = columns.find((item) => item.key === sort.key);
    if (!column) return rows;
    return sortRows(
      rows,
      (row) => (column.sortValue ? column.sortValue(row) : row[column.key]),
      sort.direction,
    );
  }, [rows, columns, sort]);

  if (rows.length === 0) {
    return <p className="empty">{emptyLabel}</p>;
  }
  return (
    <table className="dynamic-table">
      <thead>
        <tr>
          {columns.map((column) => {
            const active = sort?.key === column.key;
            const ariaSort = active
              ? sort.direction === "asc"
                ? "ascending"
                : "descending"
              : undefined;
            return (
              <th key={column.key} aria-sort={ariaSort}>
                <button
                  type="button"
                  className={active ? "table-sort active" : "table-sort"}
                  aria-label={`Sort by ${column.header}`}
                  onClick={() =>
                    setSort((current) =>
                      current?.key === column.key
                        ? {
                            key: column.key,
                            direction: current.direction === "asc" ? "desc" : "asc",
                          }
                        : { key: column.key, direction: "asc" },
                    )
                  }
                >
                  {column.header}
                  <span aria-hidden="true" className="table-sort-mark">
                    {active ? (sort.direction === "asc" ? "▲" : "▼") : ""}
                  </span>
                </button>
              </th>
            );
          })}
        </tr>
      </thead>
      <tbody>
        {ordered.map((row, index) => (
          <tr key={rowKey ? rowKey(row, index) : String(index)}>
            {columns.map((column) => (
              <td key={column.key}>
                {column.render
                  ? column.render(row)
                  : row[column.key] === undefined || row[column.key] === null
                    ? "—"
                    : String(row[column.key])}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
