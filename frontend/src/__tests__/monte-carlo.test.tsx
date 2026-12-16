import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { MonteCarloLotRounding, MonteCarloSummary } from "../api";
import {
  MonteCarloPanel,
  chanceText,
  lotDetailText,
  lotMeanText,
  moneyText,
  percentText,
  rangeText,
} from "../components/MonteCarloPanel";

function lotRounding(overrides: Partial<MonteCarloLotRounding> = {}): MonteCarloLotRounding {
  return {
    lot_size: 1,
    active: false,
    rounded_trades: 0,
    skipped_trades: 0,
    unscalable_trades: 0,
    skipped_draw_pct: 0,
    mean_final_unrounded: 35,
    mean_final_rounded: 35,
    mean_final_delta: 0,
    final_net_rounded: { p05: -120, p25: -40, p50: 35, p75: 110, p95: 260 },
    drawdown_pct_rounded: { p50: 4.2, p95: 11.8, worst: 16.4 },
    loss_probability_rounded: 0.34,
    ruin_probability_rounded: 0.02,
    note: "integer lots floor each trade size to a multiple of lot_size",
    ...overrides,
  };
}

function summary(overrides: Partial<MonteCarloSummary> = {}): MonteCarloSummary {
  return {
    rows: 12,
    trades: 12,
    measured: 12,
    unmeasured: 0,
    runs: 500,
    horizon: 12,
    seed: 1,
    initial_capital: 25000,
    ruin_pct: 20,
    small_sample: false,
    final_net: { p05: -120, p25: -40, p50: 35, p75: 110, p95: 260 },
    drawdown_pct: { p50: 4.2, p95: 11.8, worst: 16.4 },
    loss_probability: 0.34,
    ruin_probability: 0.02,
    note: "resamples the closed history with replacement: a stress map, not a forecast of future results",
    method: "bootstrap",
    block: 1,
    lot_rounding: lotRounding(),
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Monte Carlo formatting", () => {
  it("prints a dash for a missing figure and never a zero", () => {
    expect(moneyText(null)).toBe("—");
    expect(percentText(undefined)).toBe("—");
    expect(chanceText(null)).toBe("—");
    expect(rangeText({ p05: null, p25: null, p50: null, p75: null, p95: null })).toBe("—");
  });

  it("keeps the sign on a result and the percent with one decimal", () => {
    expect(moneyText(35)).toMatch(/^\+/);
    expect(moneyText(-40)).toMatch(/^-/);
    expect(percentText(4.2)).toContain("%");
    expect(chanceText(0.34)).toBe("34%");
  });

  it("writes the 5th to 95th range from both ends", () => {
    const text = rangeText(summary().final_net);
    expect(text).toContain("to");
    expect(text).toMatch(/^-/);
    expect(text).toMatch(/\+/);
  });
});

describe("Monte Carlo card", () => {
  it("shows the five cells with the server numbers", () => {
    render(<MonteCarloPanel summary={summary()} />);
    const card = document.querySelector("[data-monte-carlo]") as HTMLElement;
    expect(card.textContent).toContain("500 runs × 12 trades");
    expect(document.querySelector("[data-mc-cell='median']")?.textContent).toContain("+35");
    expect(document.querySelector("[data-mc-cell='drawdown']")?.textContent).toContain("4.2%");
    expect(document.querySelector("[data-mc-cell='loss']")?.textContent).toContain("34%");
    expect(document.querySelector("[data-mc-cell='ruin']")?.textContent).toContain("2%");
    expect(card.textContent).toContain("not a forecast");
  });

  it("marks a small sample instead of hiding it", () => {
    render(<MonteCarloPanel summary={summary({ trades: 3, measured: 3, small_sample: true })} />);
    expect(document.querySelector("[data-monte-carlo-small]")?.textContent).toContain("small sample");
    expect(document.querySelector("[data-monte-carlo-small]")?.textContent).toContain("3 closes");
  });

  it("says there are no closes when the history is empty", () => {
    render(
      <MonteCarloPanel
        summary={summary({
          rows: 0,
          trades: 0,
          measured: 0,
          runs: 0,
          horizon: 0,
          final_net: { p05: null, p25: null, p50: null, p75: null, p95: null },
          drawdown_pct: { p50: null, p95: null, worst: null },
          loss_probability: null,
          ruin_probability: null,
          small_sample: true,
        })}
      />,
    );
    expect(screen.getByText("No measured closes yet.")).toBeTruthy();
  });

  it("resamples on click and reports a failed load", () => {
    const onResample = vi.fn();
    render(<MonteCarloPanel summary={summary()} onResample={onResample} />);
    fireEvent.click(screen.getByText("resample"));
    expect(onResample).toHaveBeenCalledTimes(1);
    render(<MonteCarloPanel summary={null} error />);
    expect(screen.getByText("Monte Carlo could not be loaded.")).toBeTruthy();
  });

  it("explains that ruin needs a capital when the server sends null", () => {
    render(<MonteCarloPanel summary={summary({ ruin_probability: null, initial_capital: null })} />);
    expect(document.querySelector("[data-mc-cell='ruin']")?.textContent).toContain(
      "needs an initial capital",
    );
  });
});

describe("Monte Carlo lot rounding and block model", () => {
  it("prints a dash for an inactive lot model and one line when it bites", () => {
    expect(lotMeanText(undefined)).toBe("—");
    expect(lotMeanText(lotRounding())).toBe("—");
    expect(lotDetailText(lotRounding())).toBe("");
    const active = lotRounding({
      lot_size: 5,
      active: true,
      rounded_trades: 1,
      skipped_trades: 1,
      skipped_draw_pct: 31.1,
      mean_final_unrounded: 11.33,
      mean_final_rounded: 9.23,
      mean_final_delta: -2.1,
    });
    const mean = lotMeanText(active);
    expect(mean).toContain("→");
    expect(mean).toContain("+11.33");
    expect(mean).toContain("+9.23");
    const detail = lotDetailText(active);
    expect(detail).toContain("lot 5");
    expect(detail).toContain("1 floored");
    expect(detail).toContain("1 skipped");
    expect(detail).toContain("31.1%");
  });

  it("adds the rounded expectation cell only when the lot floors or skips a trade", () => {
    render(<MonteCarloPanel summary={summary()} />);
    expect(document.querySelectorAll(".mc-cell")).toHaveLength(5);
    expect(document.querySelector("[data-mc-cell='lot']")).toBeNull();
  });

  it("shows the unrounded and rounded means side by side when the lot bites", () => {
    const active = lotRounding({
      lot_size: 5,
      active: true,
      rounded_trades: 1,
      skipped_trades: 1,
      skipped_draw_pct: 31.1,
      mean_final_unrounded: 11.33,
      mean_final_rounded: 9.23,
      mean_final_delta: -2.1,
    });
    render(<MonteCarloPanel summary={summary({ lot_rounding: active })} />);
    expect(document.querySelectorAll(".mc-cell")).toHaveLength(6);
    const cell = document.querySelector("[data-mc-cell='lot']") as HTMLElement;
    expect(cell.textContent).toContain("Lot rounding");
    expect(cell.textContent).toContain("+11.33");
    expect(cell.textContent).toContain("+9.23");
    expect(cell.textContent).toContain("lot 5");
    expect(document.querySelector("[data-mc-lot-detail]")?.textContent).toContain("1 skipped");
  });

  it("wires the block and lot controls when the page owns the state", () => {
    const onBlockChange = vi.fn();
    const onLotChange = vi.fn();
    render(
      <MonteCarloPanel
        summary={summary()}
        onResample={() => undefined}
        block={1}
        lotSize=""
        onBlockChange={onBlockChange}
        onLotChange={onLotChange}
      />,
    );
    const select = document.querySelector("[data-mc-block]") as HTMLSelectElement;
    expect(select).toBeTruthy();
    expect(select.value).toBe("1");
    expect(document.querySelector("[data-mc-model-note]")?.textContent).toContain(
      "every draw is independent",
    );
    fireEvent.change(select, { target: { value: "5" } });
    expect(onBlockChange).toHaveBeenCalledWith(5);
    const lot = document.querySelector("[data-mc-lot]") as HTMLInputElement;
    expect(lot.getAttribute("placeholder")).toBe("1");
    fireEvent.change(lot, { target: { value: "10" } });
    expect(onLotChange).toHaveBeenCalledWith("10");
  });

  it("names the block replay and keeps the controls off a bare card", () => {
    const { container } = render(
      <MonteCarloPanel summary={summary({ block: 5, method: "stationary-block-bootstrap" })} />,
    );
    expect(container.querySelector("[data-mc-model]")).toBeNull();
    expect(container.textContent).toContain("block 5 trades");
    render(
      <MonteCarloPanel
        summary={summary({ block: 5, method: "stationary-block-bootstrap" })}
        block={5}
        onBlockChange={() => undefined}
      />,
    );
    expect(document.querySelector("[data-mc-model-note]")?.textContent).toContain(
      "consecutive closes are replayed together",
    );
  });
});
