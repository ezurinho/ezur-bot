import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { StrategyBlock } from "../types";

import { StrategyPanel } from "../components/StrategyPanel";

function strategy(timeframe?: string): StrategyBlock {
  return {
    id: "reference",
    name: "Referencia",
    version: "0.1.0",
    timeframe,
    state: "warmup",
    state_label: "Calentando",
    phases: [],
    metrics: {},
    signal: null,
    rejection: null,
  } as unknown as StrategyBlock;
}

describe("strategy candle frame", () => {
  it("He says with what candles he thinks when it's not the minute", () => {
    render(<StrategyPanel strategy={strategy("15m")} />);
    expect(screen.getByText(/15m candles/)).toBeInTheDocument();
  });

  it("it also says it in 1 m: the graph may be in another", () => {
    render(<StrategyPanel strategy={strategy("1m")} />);
    expect(screen.getByText(/1m candles/)).toBeInTheDocument();
  });

  it("a frameless snapshot does not break the panel", () => {
    render(<StrategyPanel strategy={strategy(undefined)} />);
    expect(screen.queryByText(/candles/)).toBeNull();
    expect(screen.getByText(/Referencia · v0.1.0/)).toBeInTheDocument();
  });
});