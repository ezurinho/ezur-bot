import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { BenchmarkSummary, CostStressSummary, ExcursionSummary } from "../api";
import { ExcursionPanel, excursionCells, excursionDistance, excursionPct, excursionR, excursionRows } from "../components/ExcursionPanel";
import { CostStressPanel, breakEvenText, costAbs, costFactor, costMoney, costMultiple, costPct, feeRows, feesShareText, slippageRows } from "../components/CostStressPanel";
import { BenchmarkPanel, benchmarkDrawdown, benchmarkEmptyText, benchmarkMoney, benchmarkPct, benchmarkVerdict } from "../components/BenchmarkPanel";

function excursionSummary(overrides: Partial<ExcursionSummary> = {}): ExcursionSummary {
  return {
    trades: 0,
    covered: 0,
    uncovered: 0,
    misaligned: 0,
    no_risk: 0,
    invalid: 0,
    measured: 0,
    unmeasured: 0,
    available: false,
    reason: "no candles available",
    source: "none",
    timeframe: "4h",
    symbol: "BTC",
    ready: false,
    avg_mfe_r: null,
    avg_mae_r: null,
    avg_realized_r: null,
    winners: {
      count: 0,
      avg_mfe_r: null,
      avg_mae_r: null,
      avg_realized_r: null,
      avg_giveback_r: null,
      avg_capture_pct: null,
      pct_went_negative: null,
    },
    losers: { count: 0, avg_mfe_r: null, avg_mae_r: null, avg_realized_r: null },
    stopped: { count: 0, avg_mfe_r: null, avg_mae_r: null, pct_mfe_above_half_r: null },
    left_on_table_r: null,
    rows: [],
    rows_total: 0,
    rows_truncated: false,
    note: "MFE and MAE use the high and low of each candle.",
    ...overrides,
  };
}

function costSummary(overrides: Partial<CostStressSummary> = {}): CostStressSummary {
  return {
    trades: 0,
    measured: 0,
    unmeasured: 0,
    initial_capital: 25000,
    net_total: 0,
    net_total_pct: 0,
    fees_total: 0,
    net_before_fees: 0,
    fees_per_trade: null,
    fees_share_of_gross_pct: null,
    break_even_fee_multiple: null,
    profitable_before_fees: false,
    scenarios: [],
    slippage_scenarios: [],
    slippage_skipped: 0,
    ready: false,
    note: "Scales the fees saved on each trade.",
    ...overrides,
  };
}

function benchmarkSummary(overrides: Partial<BenchmarkSummary> = {}): BenchmarkSummary {
  return {
    available: false,
    reason: "no candles available",
    symbol: "BTC",
    timeframe: "4h",
    source: "none",
    trades: 0,
    measured: 0,
    unmeasured: 0,
    initial_capital: 25000,
    ready: false,
    window: null,
    bot_pnl: null,
    bot_return_pct: null,
    buy_hold_pnl: null,
    buy_hold_return_pct: null,
    difference_pct: null,
    outperformed: null,
    bot_max_drawdown_pct: null,
    buy_hold_max_drawdown_pct: null,
    note: "Buy and hold buys at the open of the first trade candle.",
    ...overrides,
  };
}

describe("excursion words", () => {
  it("prints a dash for a missing number and keeps the sign on a result", () => {
    expect(excursionR(0.75)).toBe("+0.75R");
    expect(excursionR(-1)).toBe("-1.00R");
    expect(excursionR(null)).toBe("—");
    expect(excursionR(Number.NaN)).toBe("—");
    expect(excursionDistance(2.4)).toBe("2.40R");
    expect(excursionDistance(undefined)).toBe("—");
    expect(excursionPct(66.7)).toBe("67%");
    expect(excursionPct(null)).toBe("—");
  });

  it("reads the nine cells in a fixed order and never invents a value", () => {
    const empty = excursionCells(excursionSummary());
    expect(empty.map((cell) => cell.key)).toEqual([
      "avg_mfe_r",
      "avg_mae_r",
      "avg_realized_r",
      "winner_capture",
      "winner_giveback",
      "winner_red",
      "stopped_mfe",
      "losers_mfe",
      "left_on_table",
    ]);
    for (const cell of empty) expect(cell.value).toBe("—");
    const filled = excursionCells(
      excursionSummary({
        avg_mfe_r: 2.4,
        avg_mae_r: 0.4,
        avg_realized_r: 1.6,
        left_on_table_r: 0.8,
        winners: {
          count: 1,
          avg_mfe_r: 2.4,
          avg_mae_r: 0.4,
          avg_realized_r: 1.6,
          avg_giveback_r: 0.8,
          avg_capture_pct: 66.7,
          pct_went_negative: 100,
        },
        losers: { count: 1, avg_mfe_r: 0.6, avg_mae_r: 1.2, avg_realized_r: -1.2 },
        stopped: { count: 1, avg_mfe_r: 0.6, avg_mae_r: 1.2, pct_mfe_above_half_r: 100 },
      }),
    );
    const byKey = Object.fromEntries(filled.map((cell) => [cell.key, cell]));
    expect(byKey.avg_mfe_r.value).toBe("2.40R");
    expect(byKey.avg_mae_r.value).toBe("0.40R");
    expect(byKey.avg_realized_r.value).toBe("+1.60R");
    expect(byKey.avg_realized_r.tone).toBe("good");
    expect(byKey.winner_capture.value).toBe("67%");
    expect(byKey.winner_giveback.value).toBe("0.80R");
    expect(byKey.winner_giveback.tone).toBe("bad");
    expect(byKey.winner_red.value).toBe("100%");
    expect(byKey.stopped_mfe.value).toBe("0.60R");
    expect(byKey.losers_mfe.value).toBe("0.60R");
    expect(byKey.left_on_table.value).toBe("0.80R");
  });

  it("limits the table rows without changing the server order", () => {
    const rows = Array.from({ length: 15 }, (_, index) => ({
      id: index + 1,
      symbol: "BTC",
      side: "long",
      opened_ts: "2026-01-15T10:00:00Z",
      closed_ts: "2026-01-15T11:00:00Z",
      exit_reason: "target",
      realized_r: 1,
      mfe_r: 2,
      mae_r: 0.5,
      capture: 0.5,
      giveback_r: 1,
      bars: 2,
      covered: true,
      reason: null,
    }));
    const picked = excursionRows(excursionSummary({ rows }));
    expect(picked).toHaveLength(12);
    expect(picked[0].id).toBe(1);
  });
});

describe("ExcursionPanel", () => {
  it("shows the empty message while loading, after an error or without data", () => {
    const { rerender } = render(<ExcursionPanel summary={null} loading />);
    expect(screen.getByText("Trade excursions")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<ExcursionPanel summary={null} error />);
    expect(screen.getByText("Trade excursions could not be loaded.")).toBeInTheDocument();
    rerender(<ExcursionPanel summary={null} />);
    expect(screen.getByText("No closed trades yet.")).toBeInTheDocument();
  });

  it("says when there are no candles yet", () => {
    render(<ExcursionPanel summary={excursionSummary({ trades: 3 })} />);
    expect(screen.getByText("No candles yet. Start the engine so it loads the public candles.")).toBeInTheDocument();
    expect(document.querySelector("[data-excursions-covered]")?.textContent).toContain("0 of 3 in candles");
  });

  it("says when the candles are on a different timeframe", () => {
    render(
      <ExcursionPanel
        summary={excursionSummary({
          trades: 3,
          uncovered: 3,
          misaligned: 3,
          available: true,
          reason: "no closed trade is covered by the candles",
        })}
      />,
    );
    expect(
      screen.getByText("The candles are on a different timeframe than these trades."),
    ).toBeInTheDocument();
  });

  it("paints the cells, the rows and marks a small sample", () => {
    render(
      <ExcursionPanel
        summary={excursionSummary({
          trades: 2,
          covered: 1,
          uncovered: 1,
          measured: 1,
          available: true,
          reason: null,
          ready: false,
          avg_mfe_r: 2.4,
          avg_mae_r: 0.4,
          avg_realized_r: 1.6,
          rows: [
            {
              id: 2,
              symbol: "BTC",
              side: "long",
              opened_ts: "2026-01-15T10:00:00Z",
              closed_ts: "2026-01-15T12:00:00Z",
              exit_reason: "target",
              realized_r: 1.6,
              mfe_r: 2.4,
              mae_r: 0.4,
              capture: 0.6667,
              giveback_r: 0.8,
              bars: 3,
              covered: true,
              reason: null,
            },
            {
              id: 1,
              symbol: "BTC",
              side: "short",
              opened_ts: "2026-01-14T10:00:00Z",
              closed_ts: "2026-01-14T12:00:00Z",
              exit_reason: "stop",
              realized_r: null,
              mfe_r: null,
              mae_r: null,
              capture: null,
              giveback_r: null,
              bars: 0,
              covered: false,
              reason: "uncovered",
            },
          ],
          rows_total: 2,
          rows_truncated: false,
        })}
      />,
    );
    expect(document.querySelector("[data-excursions-covered]")?.textContent).toContain("1 of 2 in candles · small sample");
    expect(document.querySelector("[data-excursion-cell='avg_mfe_r']")?.textContent).toContain("2.40R");
    expect(document.querySelector("[data-excursion-cell='avg_realized_r']")?.textContent).toContain("+1.60R");
    const rows = document.querySelectorAll("[data-excursion-row]");
    expect(rows).toHaveLength(2);
    expect(rows[0].getAttribute("data-covered")).toBe("1");
    expect(rows[0].textContent).toContain("+1.60R");
    expect(rows[0].textContent).toContain("67%");
    expect(rows[0].textContent).toContain("Target hit");
    expect(rows[1].getAttribute("data-covered")).toBe("0");
    expect(rows[1].textContent).toContain("no candles");
  });
});

describe("cost stress words", () => {
  it("formats money, costs, percents and factors", () => {
    expect(costMoney(25)).toBe("+25.00");
    expect(costMoney(-15)).toBe("-15.00");
    expect(costMoney(null)).toBe("—");
    expect(costAbs(-15)).toBe("15.00");
    expect(costAbs(undefined)).toBe("—");
    expect(costPct(27.3)).toBe("27.3%");
    expect(costPct(null)).toBe("—");
    expect(costFactor(2.5, 1, 2)).toBe("2.50");
    expect(costFactor(null, 0, 2)).toBe("∞");
    expect(costFactor(null, 0, 0)).toBe("—");
    expect(costMultiple(1.5)).toBe("1.5x");
    expect(costMultiple(null)).toBe("—");
  });

  it("explains the break-even and the fee share in plain words", () => {
    expect(breakEvenText(costSummary())).toBe("No closed trades yet.");
    expect(
      breakEvenText(costSummary({ measured: 2, profitable_before_fees: false })),
    ).toBe("The book loses money even with zero fees.");
    expect(
      breakEvenText(costSummary({ measured: 2, profitable_before_fees: true, break_even_fee_multiple: null })),
    ).toBe("No fees saved on these trades.");
    expect(
      breakEvenText(costSummary({ measured: 2, profitable_before_fees: true, break_even_fee_multiple: 3.67 })),
    ).toBe("Break-even at 3.67x fees.");
    expect(feesShareText(costSummary({ fees_share_of_gross_pct: 27.3 }))).toBe(
      "Fees take 27.3% of the result before fees.",
    );
    expect(feesShareText(costSummary())).toBeNull();
  });

  it("reads the fee and slippage rows from the server payload", () => {
    const summary = costSummary({
      scenarios: [
        { multiple: 1, net: 40, delta: 0, net_pct: 0.16, profit_factor: 5, wins: 2, losses: 1, measured: 3 },
      ],
      slippage_scenarios: [
        { bps_per_side: 1, extra_cost: 0.61, net: 39.39, delta: -0.61, net_pct: 0.16, profit_factor: 4.86, wins: 2, losses: 1, measured: 3, skipped: 0 },
      ],
    });
    expect(feeRows(summary)).toHaveLength(1);
    expect(slippageRows(summary)).toHaveLength(1);
    expect(feeRows(costSummary())).toEqual([]);
    expect(slippageRows(costSummary())).toEqual([]);
  });
});

describe("CostStressPanel", () => {
  it("shows the empty message while loading, after an error or without data", () => {
    const { rerender } = render(<CostStressPanel summary={null} loading />);
    expect(screen.getByText("Cost stress")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<CostStressPanel summary={null} error />);
    expect(screen.getByText("Cost stress could not be loaded.")).toBeInTheDocument();
    rerender(<CostStressPanel summary={null} />);
    expect(screen.getByText("No closed trades yet.")).toBeInTheDocument();
  });

  it("paints the fee and slippage tables and the skipped note", () => {
    render(
      <CostStressPanel
        summary={costSummary({
          trades: 3,
          measured: 3,
          net_total: 40,
          fees_total: 15,
          net_before_fees: 55,
          fees_share_of_gross_pct: 27.3,
          break_even_fee_multiple: 3.67,
          profitable_before_fees: true,
          ready: false,
          scenarios: [
            { multiple: 1, net: 40, delta: 0, net_pct: 0.16, profit_factor: 5, wins: 2, losses: 1, measured: 3 },
            { multiple: 2, net: 25, delta: -15, net_pct: 0.1, profit_factor: 2.67, wins: 2, losses: 1, measured: 3 },
          ],
          slippage_scenarios: [
            { bps_per_side: 1, extra_cost: 0.61, net: 39.39, delta: -0.61, net_pct: 0.16, profit_factor: 4.86, wins: 2, losses: 1, measured: 3, skipped: 1 },
          ],
          slippage_skipped: 1,
        })}
      />,
    );
    expect(document.querySelector("[data-cost-stress-measured]")?.textContent).toContain("3 measured · fees 15.00 · small sample");
    expect(document.querySelector("[data-cost-stress-break-even]")?.textContent).toContain("Break-even at 3.67x fees.");
    expect(document.querySelector("[data-cost-fee-multiple='1']")?.textContent).toContain("1x (now)");
    expect(document.querySelector("[data-cost-fee-multiple='1']")?.textContent).toContain("+40.00");
    expect(document.querySelector("[data-cost-fee-multiple='2']")?.textContent).toContain("+25.00");
    expect(document.querySelector("[data-cost-slippage-bps='1']")?.textContent).toContain("+1 bp");
    expect(document.querySelector("[data-cost-slippage-bps='1']")?.textContent).toContain("0.61");
    expect(document.querySelector("[data-cost-slippage-bps='1']")?.textContent).toContain("+39.39");
    expect(screen.getByText("1 close has no valid prices for the slippage test.")).toBeInTheDocument();
    expect(screen.getByText("Fees take 27.3% of the result before fees.")).toBeInTheDocument();
  });
});

describe("benchmark words", () => {
  it("formats returns, money and drawdowns", () => {
    expect(benchmarkPct(3)).toBe("+3.00%");
    expect(benchmarkPct(-2.5)).toBe("-2.50%");
    expect(benchmarkPct(null)).toBe("—");
    expect(benchmarkMoney(114.71)).toBe("+114.71");
    expect(benchmarkMoney(-20)).toBe("-20.00");
    expect(benchmarkMoney(null)).toBe("—");
    expect(benchmarkDrawdown(1.9)).toBe("1.90%");
    expect(benchmarkDrawdown(null)).toBe("—");
  });

  it("names the winner in plain words and stays quiet without data", () => {
    expect(benchmarkVerdict(benchmarkSummary())).toBeNull();
    expect(benchmarkVerdict(benchmarkSummary({ available: true, difference_pct: 5 }))).toBe(
      "The bot beat buy and hold by 5.00 points.",
    );
    expect(benchmarkVerdict(benchmarkSummary({ available: true, difference_pct: -7 }))).toBe(
      "Buy and hold beat the bot by 7.00 points.",
    );
    expect(benchmarkVerdict(benchmarkSummary({ available: true, difference_pct: 0 }))).toBe(
      "The bot and buy and hold are tied.",
    );
    expect(benchmarkEmptyText(benchmarkSummary({ reason: "no candles available" }))).toContain("No candles yet");
    expect(benchmarkEmptyText(benchmarkSummary({ reason: "candles do not cover the trade window" }))).toContain(
      "do not reach these trades",
    );
    expect(benchmarkEmptyText(benchmarkSummary({ reason: "no measured closed trades" }))).toBe(
      "No closed trades yet.",
    );
  });
});

describe("BenchmarkPanel", () => {
  it("shows the empty message while loading, after an error or without data", () => {
    const { rerender } = render(<BenchmarkPanel summary={null} loading />);
    expect(screen.getByText("Versus buy and hold")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<BenchmarkPanel summary={null} error />);
    expect(screen.getByText("The buy-and-hold comparison could not be loaded.")).toBeInTheDocument();
    rerender(<BenchmarkPanel summary={null} />);
    expect(screen.getByText("No closed trades yet.")).toBeInTheDocument();
  });

  it("paints the comparison table and the verdict", () => {
    render(
      <BenchmarkPanel
        summary={benchmarkSummary({
          available: true,
          reason: null,
          trades: 2,
          measured: 2,
          ready: false,
          window: {
            start_ts: "2026-01-15T10:00:00Z",
            end_ts: "2026-01-15T13:00:00Z",
            start_price: 100,
            end_price: 110,
            bars: 4,
          },
          bot_pnl: 30,
          bot_return_pct: 3,
          buy_hold_pnl: 100,
          buy_hold_return_pct: 10,
          difference_pct: -7,
          outperformed: false,
          bot_max_drawdown_pct: 1.9,
          buy_hold_max_drawdown_pct: 0.95,
        })}
      />,
    );
    expect(document.querySelector("[data-benchmark-measured]")?.textContent).toContain("BTC · 4 candles · small sample");
    expect(document.querySelector("[data-benchmark-verdict]")?.textContent).toContain(
      "Buy and hold beat the bot by 7.00 points.",
    );
    expect(screen.getByText("+3.00%")).toBeInTheDocument();
    expect(screen.getByText("+10.00%")).toBeInTheDocument();
    expect(screen.getByText("+30.00")).toBeInTheDocument();
    expect(screen.getByText("+100.00")).toBeInTheDocument();
    expect(screen.getByText("1.90%")).toBeInTheDocument();
    expect(screen.getByText("0.95%")).toBeInTheDocument();
  });
});
