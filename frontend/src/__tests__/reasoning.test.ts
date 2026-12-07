import { describe, expect, it } from "vitest";
import { buildReasoning } from "../reasoning";
import type { SnapshotData } from "../types";

/**
 * Fixtures, not market data: here you test which phrase comes from which field.
 *No test states anything about the performance of a strategy.
 */
function snap(patch: Record<string, unknown> = {}): SnapshotData {
  const base = {
    status: "running",
    mode: "paper",
    session: { id: "s", label: "RTH", is_open: true, open_ts: null, close_ts: null, phase: "open" },
    data: {
      provider: "synthetic",
      quality: "ok",
      last_bar_ts: "2026-11-23T12:00:00Z",
      staleness_ms: 4200,
      bars_available: 400,
    },
    instruments: [],
    quotes: {},
    chart: { primary: "BTC", timeframe: "5m", timeframes: [], candles: [], series: [], zones: [], markers: [] },
    strategy: {
      id: "donchian",
      name: "Donchian",
      version: "1.0.0",
      state: "scanning",
      state_label: "Esperando ruptura",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
    },
    position: null,
    orders: [],
    risk: {
      equity: 25000,
      open_risk: 0,
      daily_pnl: 0,
      daily_trades: 0,
      blocked: false,
      block_reason: null,
      block_count: 0,
      limits: {
        max_trades_per_day: 3,
        max_daily_loss_pct: 3,
        loss_streak_cooldown_min: 0,
        initial_capital: 25000,
        daily_loss_limit: 750,
      },
    },
    stats: {},
    day_stats: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "es" },
  };
  const merged = { ...base, ...patch } as Record<string, unknown>;
  if (patch.risk) merged.risk = { ...base.risk, ...(patch.risk as object) };
  if (patch.strategy) merged.strategy = { ...base.strategy, ...(patch.strategy as object) };
  if (patch.data) merged.data = { ...base.data, ...(patch.data as object) };
  return merged as unknown as SnapshotData;
}

describe("buildReasoning", () => {
  it("with the engine stopped it does not say that it monitors: it says that it does not evaluate", () => {
    const result = buildReasoning(snap({ status: "stopped" }));
    expect(result.headline).toBe("Parado");
    expect(result.tone).toBe("neutral");
    expect(result.verdict).toContain("It does not evaluate the market while it is not running: any signal that arrives now is discarded without being executed.");
    expect(result.steps).toHaveLength(6);
  });

  it("with an open position the strategy is read as in position", () => {
    const result = buildReasoning(
      snap({
        strategy: { state: "in_position", state_label: "In position" },
        position: {
          symbol: "BTC",
          side: "long",
          units: 1,
          entry_price: 100,
          stop_price: 99,
          target_price: 102,
          opened_ts: "2026-11-28T15:00:00Z",
          unrealized: 1,
          r_open: 0.5,
        },
      }),
    );

    expect(result.headline).toBe("In position");
    expect(result.steps.find((step) => step.key === "strategy")?.status).toBe("pass");
    expect(result.steps.find((step) => step.key === "strategy")?.detail).toContain("In position");
  });

  it("without a loaded strategy it says it as a lack of rule, not as a block", () => {
    const result = buildReasoning(
      snap({ strategy: { state: "disabled", state_label: "No Strategy", name: "Strategy pendiente" } }),
    );
    expect(result.headline).toBe("No Strategy");
    expect(result.tone).toBe("warn");
    expect(result.steps.find((step) => step.key === "strategy")?.status).toBe("fail");
    expect(result.verdict).toContain("The engine is alive, but it has no rule to apply: there is no strategy loaded, so there can be no signal.");
  });

  it("a risk lock uses the same phrase as the rest of the app, only once", () => {
    const result = buildReasoning(
      snap({
        risk: { blocked: true, block_reason: "daily_loss_limit", block_count: 4 },
      }),
    );
    expect(result.headline).toBe("Bloqueado");
    expect(result.tone).toBe("warn");
    expect(result.verdict).toBe(
      "You have already lost the maximum allowed today. Stop opening trades until the next session.",
    );
    expect(result.steps.find((step) => step.key === "risk")?.status).toBe("fail");
    // The count of rejections is given by the dated notice: repeating it here was noise.
    expect(result.veto).toBeNull();
    // The reason lives in the verdict, not also in the passing line.
    expect(result.steps.find((step) => step.key === "risk")?.detail).not.toContain("maximum allowed");
  });

  it("If the veto arises from another rule, the risk row notifies it", () => {
    const result = buildReasoning(
      snap({ risk: { blocked: true, block_reason: "position_open" } }),
    );
    const detail = result.steps.find((step) => step.key === "risk")?.detail ?? "";
    expect(detail).toContain("0/3 trades today \u00b7 daily loss 0.00 of 750.00 \u00b7 The veto comes from another risk rule");
  });

  it("if the veto is one of the figures in the row, it does not add the notice", () => {
    const result = buildReasoning(
      snap({ risk: { blocked: true, block_reason: "max_trades_reached" } }),
    );
    const detail = result.steps.find((step) => step.key === "risk")?.detail ?? "";
    expect(detail).not.toContain("0/3 trades today · daily loss 0.00 of 750.00 · The veto comes from another risk rule");
  });

  it("no blocking active yes names the rejections of the day", () => {
    const result = buildReasoning(snap({ risk: { block_count: 2 } }));
    expect(result.veto).toContain("Turned down 2 signals today due to risk.");
  });

  it('in pause it does not say "stopped": it is another state and it resumes differently', () => {
    const result = buildReasoning(snap({ status: "paused" }));
    expect(result.headline).toBe("Is paused");
    expect(result.verdict).toContain("Paused: It does not monitor the market until it resumes, so no signals are evaluated.");
  });

  it("with lock and open position warns that the position is still alive", () => {
    const result = buildReasoning(
      snap({
        risk: { blocked: true, block_reason: "daily_loss_limit", block_count: 1 },
        position: {
          symbol: "BTC",
          side: "long",
          units: 1,
          entry_price: 100,
          stop_price: 95,
          target_price: 110,
          opened_ts: "2026-11-23T11:00:00Z",
          unrealized: null,
          r_open: null,
        },
      }),
    );
    expect(result.headline).toBe("Bloqueado");
    expect(result.verdict).toContain("You have already lost the maximum allowed today. Stop opening trades until the next session. The compra opened on BTC It is still being managed with its stop.");
    expect(result.verdict).toContain("still being managed with its stop");
  });

  it("With an order on the way the decision is to wait, not \"watch\"", () => {
    const result = buildReasoning(
      snap({
        orders: [
          {
            id: "o1",
            symbol: "BTC",
            side: "long",
            units: 1,
            kind: "limit",
            price: 100,
            status: "pending",
            created_ts: "2026-11-23T11:00:00Z",
            stop_price: 95,
            target_price: 110,
            signal_key: "k1",
          },
        ],
      }),
    );
    expect(result.headline).toBe("Order in progress");
    expect(result.verdict).toContain("One Order in progress: another one will not open until it is executed or canceled.");
    expect(result.steps.find((step) => step.key === "execution")?.status).toBe("pass");
  });

  it("a force that is not a number does not invent conviction", () => {
    const result = buildReasoning(
      snap({
        strategy: {
          state: "armed",
          signal: {
            key: "k1",
            side: "long",
            strength: Number.NaN,
            reason: "ruptura canal 20",
            ts: "2026-11-23T12:00:00Z",
            valid_until: null,
            stop_price: 100,
            target_price: 110,
          },
        },
      }),
    );
    expect(result.conviction).toBeNull();
  });

  it("with sign publishes side, stop and the conviction that the strategy gives", () => {
    const result = buildReasoning(
      snap({
        strategy: {
          state: "armed",
          state_label: "Ruptura detectada",
          signal: {
            key: "k1",
            side: "long",
            strength: 0.82,
            reason: "ruptura canal 20",
            ts: "2026-11-23T12:00:00Z",
            valid_until: null,
            stop_price: 100,
            target_price: 110,
          },
        },
      }),
    );
    expect(result.headline).toBe("Signal");
    expect(result.tone).toBe("good");
    expect(result.conviction).toEqual({ label: "alta", value: 0.82 });
    expect(result.verdict).toContain("compra");
    expect(result.verdict).toContain("110.00");
    expect(result.steps.find((step) => step.key === "signal")?.status).toBe("pass");
  });

  it("with open position the active decision is the exit, not the entry", () => {
    const result = buildReasoning(
      snap({
        position: {
          symbol: "BTC",
          side: "short",
          units: 2,
          entry_price: 100,
          stop_price: 105,
          target_price: 90,
          opened_ts: "2026-11-23T11:00:00Z",
          unrealized: null,
          r_open: null,
        },
      }),
    );
    expect(result.headline).toBe("In position");
    expect(result.verdict).toContain("Active decision: managing the venta opened on BTC. Entrada 100.00, stop 105.00, objetivo 90.00.");
    expect(result.steps.find((step) => step.key === "execution")?.status).toBe("pass");
  });

  it("without candles the first step fails: there is nothing to evaluate", () => {
    const result = buildReasoning(snap({ data: { bars_available: 0 } }));
    const data = result.steps.find((step) => step.key === "data");
    expect(data?.status).toBe("fail");
    expect(data?.detail).toContain("synthetic \u00b7 No candlesticks: There is no market to evaluate.");
  });

  it("without blocking does not invent a veto", () => {
    expect(buildReasoning(snap()).veto).toBeNull();
  });

  it("the loss budget is that of the server, not one recalculated on equity", () => {
    const result = buildReasoning(snap({ risk: { equity: 26000, daily_pnl: 1000 } }));
    const detail = result.steps.find((step) => step.key === "risk")?.detail ?? "";
    // 750 comes from the initial capital (25,000 · 3%), not from today's equity (780)
    expect(detail).toContain("750.00");
    expect(detail).not.toContain("780.00");
  });

  it("If the server sends a different wall, that number wins", () => {
    const result = buildReasoning(
      snap({
        risk: {
          limits: {
            max_trades_per_day: 3,
            max_daily_loss_pct: 3,
            initial_capital: 25000,
            daily_loss_limit: 900,
          },
        },
      }),
    );
    const detail = result.steps.find((step) => step.key === "risk")?.detail ?? "";
    expect(detail).toContain("900.00");
    expect(detail).not.toContain("750.00");
  });

  it("without the server wall deducts it from the initial capital", () => {
    const result = buildReasoning(
      snap({
        risk: { limits: { max_trades_per_day: 3, max_daily_loss_pct: 3, initial_capital: 25000 } },
      }),
    );
    const detail = result.steps.find((step) => step.key === "risk")?.detail ?? "";
    expect(detail).toContain("750.00");
  });

  it("It does not date the loss wall, it says so, and it does not invent \"from 0.00\"", () => {
    const result = buildReasoning(snap({ risk: { limits: { max_trades_per_day: 3 } } }));
    const detail = result.steps.find((step) => step.key === "risk")?.detail ?? "";
    // "without limit" stated that the engine has no limit when what is missing is
    // the data in the snapshot; the text has to distinguish the two things.
    expect(detail).toContain("0/3 trades today · daily loss 0.00 · limit without data");
    expect(detail).not.toContain("no limit");
    expect(detail).not.toContain("de 0.00");
  });
});