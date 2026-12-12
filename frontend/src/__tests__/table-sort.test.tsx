import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DynamicTable, sortRows, type Column } from "../components/DynamicTable";

type Row = Record<string, unknown>;

const columns: Column<Row>[] = [
  { key: "symbol", header: "Instrument" },
  { key: "pnl_net", header: "Net P&L" },
];

const rows: Row[] = [
  { symbol: "ETH", pnl_net: -12 },
  { symbol: "BTC", pnl_net: 8 },
  { symbol: "SOL", pnl_net: null },
];

function symbols(): string[] {
  return [...document.querySelectorAll("tbody tr td:first-child")].map(
    (cell) => cell.textContent ?? "",
  );
}

describe("DynamicTable sorting", () => {
  it("sorts numbers, keeps the server order on a tie, and puts missing values last", () => {
    expect(sortRows(rows, (row) => row.pnl_net, "asc").map((row) => row.symbol)).toEqual([
      "ETH",
      "BTC",
      "SOL",
    ]);
    expect(sortRows(rows, (row) => row.pnl_net, "desc").map((row) => row.symbol)).toEqual([
      "BTC",
      "ETH",
      "SOL",
    ]);
    const tied = [
      { symbol: "one", pnl_net: 1 },
      { symbol: "two", pnl_net: 1 },
    ];
    expect(sortRows(tied, (row) => row.pnl_net, "desc").map((row) => row.symbol)).toEqual([
      "one",
      "two",
    ]);
  });

  it("sorts on the header click and reverses on the second click", () => {
    render(<DynamicTable rows={rows} columns={columns} rowKey={(row) => String(row.symbol)} />);
    expect(symbols()).toEqual(["ETH", "BTC", "SOL"]);

    const header = screen.getByRole("button", { name: "Sort by Net P&L" });
    fireEvent.click(header);
    expect(symbols()).toEqual(["ETH", "BTC", "SOL"]);
    expect(header.closest("th")?.getAttribute("aria-sort")).toBe("ascending");
    expect(header.textContent).toContain("▲");

    fireEvent.click(header);
    expect(symbols()).toEqual(["BTC", "ETH", "SOL"]);
    expect(header.closest("th")?.getAttribute("aria-sort")).toBe("descending");
    expect(header.textContent).toContain("▼");
  });
});
