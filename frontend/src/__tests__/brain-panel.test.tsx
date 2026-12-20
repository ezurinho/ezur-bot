import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { BrainPayload } from "../brain";
import { actionWord, curveValues, presetFromBase, presetMoves } from "../brain";

const brain = vi.fn();
const panicOn = vi.fn();
const panicOff = vi.fn();
const setAutoMode = vi.fn();

vi.mock("../api", () => ({
  api: {
    brain: () => brain(),
    panicOn: () => panicOn(),
    panicOff: () => panicOff(),
    setAutoMode: (mode: "auto" | "manual") => setAutoMode(mode),
  },
}));

import { BrainPanel } from "../components/BrainPanel";

function payload(overrides: Partial<BrainPayload> = {}): BrainPayload {
  return {
    decision: {
      sentence: "Scanning paper: win rate 55%, risk 1.25% per trade.",
      tone: "ok",
      action: "trade",
      reasons: ["paper", "expectancy +0.15R"],
      panic: false,
      bucket: "midday",
    },
    panic: { on: false, reasons: [], drawdown_pct: 1.0, daily_loss_pct: 0.4, loss_streak: 0 },
    manual_panic: false,
    today: { trades: 2, wins: 1, losses: 1, pnl: 80, best: 120, worst: -40, sentence: "2 trades today: 1 won, 1 lost, up 80.", day: "2026-12-17" },
    preset: {
      risk_per_trade_pct: 1.25,
      max_daily_loss_pct: 3.5,
      max_trades_per_day: 4,
      no_trade_after_consecutive_losses: 0,
      cooldown_minutes: 0,
      max_concurrent_positions: 1,
      reasons: ["win rate and expectancy positive: one step up"],
      bucket: "midday",
      base: { risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3 },
      basis: { trades: 25, min_sample: 10, win_rate_pct: 55, expectancy_r: 0.15, profit_factor: 1.4, drawdown_pct: 2, loss_streak: 1, volatility: 0.9, bucket: "midday" },
      explained: [
        { label: "edge", tone: "good", text: "win rate 55.0% · expectancy +0.15R · profit factor 1.40 over 25 closed trades" },
        { label: "session", tone: "plain", text: "midday hour: no time trim" },
      ],
    },
    risk_now: { risk_per_trade_pct: 1.0, max_trades_per_day: 3, max_daily_loss_pct: 3.0 },
    stats: { trades: 25, win_rate: 0.55, expectancy_r: 0.15, profit_factor: 1.4, max_loss_streak: 1, max_drawdown: 500 },
    ...overrides,
  };
}

describe("brain panel", () => {
  beforeEach(() => {
    brain.mockReset();
    panicOn.mockReset();
    panicOff.mockReset();
  });

  it("shows the one-sentence decision, today's summary and the live preset move", async () => {
    brain.mockResolvedValue(payload());
    render(<BrainPanel />);
    const sentence = await screen.findByText("Scanning paper: win rate 55%, risk 1.25% per trade.");
    expect(sentence).toBeInTheDocument();
    expect(screen.getByText("trading")).toBeInTheDocument();
    expect(screen.getByText("2 trades today: 1 won, 1 lost, up 80.")).toBeInTheDocument();
    expect(screen.getByText("live: 1% → 1.25% · 4 trades/day")).toBeInTheDocument();
    expect(screen.getByText("+80")).toBeInTheDocument();
    expect(screen.getByText("55% win")).toBeInTheDocument();
  });

  it("turns panic mode on and back off against the API", async () => {
    brain
      .mockResolvedValueOnce(payload())
      .mockResolvedValue(
        payload({
          decision: { ...payload().decision, tone: "bad", action: "brake", panic: true, sentence: "Panic mode: not trading because panic mode on." },
          manual_panic: true,
        }),
      );
    panicOn.mockResolvedValue({ panic: true });
    render(<BrainPanel />);
    fireEvent.click(await screen.findByRole("button", { name: "panic mode" }));
    await waitFor(() => expect(panicOn).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByText("Panic mode: not trading because panic mode on.")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: "resume" })).toBeInTheDocument();
  });

  it("draws the three Brain charts from real curves and shows the effect of each change", async () => {
    brain.mockResolvedValue(
      payload({
        curves: {
          equity: [["2026-12-18T10:00:00+00:00", 10000], ["2026-12-18T11:00:00+00:00", 10500], ["2026-12-18T13:00:00+00:00", 10290]],
          drawdown: [["2026-12-18T10:00:00+00:00", 0], ["2026-12-18T11:00:00+00:00", 0], ["2026-12-18T13:00:00+00:00", 2]],
          risk: [["2026-12-18T13:05:00+00:00", 0.5], ["2026-12-18T13:10:00+00:00", 0.5]],
          equity_now: 10290,
          drawdown_now_pct: 2,
          peak: 10500,
          points: 3,
        },
        auto_changes: [
          {
            ts: "2026-12-18T13:05:00+00:00",
            line: "risk 1.0% -> 0.5%",
            changed: { risk_per_trade_pct: [1, 0.5] },
            before: { risk_per_trade_pct: 1 },
            after: { risk_per_trade_pct: 0.5 },
            effect: "each trade risks 0.5% instead of 1.0%",
            reasons: ["low win rate: half size"],
            numbers: { trades: 30, win_rate: 32, expectancy_r: 0.08, profit_factor: 1.05, drawdown_pct: 4.5, loss_streak: 4, volatility: 1.2, bucket: "midday" },
          },
        ],
      }),
    );
    render(<BrainPanel />);
    await screen.findByText("Scanning paper: win rate 55%, risk 1.25% per trade.");
    const charts = document.querySelector("[data-brain-charts]");
    expect(charts).toBeTruthy();
    expect(charts?.getAttribute("data-points")).toBe("3");
    expect(document.querySelector('[data-brain-chart="equity"] svg')).toBeTruthy();
    expect(document.querySelector('[data-brain-chart="drawdown"] svg')).toBeTruthy();
    expect(document.querySelector('[data-brain-chart="risk"] svg')).toBeTruthy();
    expect(screen.getByText("effect: each trade risks 0.5% instead of 1.0%")).toBeInTheDocument();
    expect(document.querySelector('[data-brain-chart-now="drawdown"]')?.textContent).toBe("2.0%");
  });

  it("shows a clear empty state instead of a fake chart when the book is empty", async () => {
    brain.mockResolvedValue(payload({ curves: { equity: [], drawdown: [], risk: [], equity_now: null, drawdown_now_pct: 0, peak: 10000, points: 0 } }));
    render(<BrainPanel />);
    await screen.findByText("Scanning paper: win rate 55%, risk 1.25% per trade.");
    expect(screen.getByText("no closed trades yet")).toBeInTheDocument();
    expect(document.querySelector("[data-brain-chart=\"equity\"] svg")).toBeNull();
  });

  it("explains what the Auto preset changed from base and shows the real numbers behind it", async () => {
    brain.mockResolvedValue(payload());
    render(<BrainPanel />);
    await screen.findByText("Scanning paper: win rate 55%, risk 1.25% per trade.");
    const block = document.querySelector("[data-brain-preset-why]");
    expect(block?.getAttribute("data-basis-trades")).toBe("25");
    expect(document.querySelector("[data-brain-from-base]")?.textContent).toBe(
      "from base: risk 1% → 1.25% · 3 → 4 trades/day · daily cap 3% → 3.5%",
    );
    expect(screen.getByText("win rate 55.0% · expectancy +0.15R · profit factor 1.40 over 25 closed trades")).toBeInTheDocument();
    expect(document.querySelector('[data-preset-evidence="session"]')?.textContent).toContain("midday hour");
    expect(document.querySelector("[data-brain-preset-rule]")?.textContent).toContain("win rate and expectancy positive: one step up");
  });

  it("switches Manual/Auto from the Brain header and reloads the brain", async () => {
    setAutoMode.mockReset();
    setAutoMode.mockResolvedValue({ mode: "manual", live: false, changes: [], risk_now: { risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3 } });
    brain
      .mockResolvedValueOnce(payload({ auto_mode: "auto" }))
      .mockResolvedValue(payload({ auto_mode: "manual" }));
    render(<BrainPanel />);
    const manual = await screen.findByRole("button", { name: "manual" });
    fireEvent.click(manual);
    await waitFor(() => expect(setAutoMode).toHaveBeenCalledWith("manual"));
    await waitFor(() => expect(document.querySelector("[data-brain-mode]")?.getAttribute("data-brain-mode")).toBe("manual"));
    expect(manual.getAttribute("aria-pressed")).toBe("true");
  });

  it("says the preset is at base when nothing moved", async () => {
    const p = payload();
    brain.mockResolvedValue(
      payload({
        preset: { ...p.preset, risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3, reasons: ["normal band: base preset"], explained: [{ label: "edge", tone: "plain", text: "win rate 48.0% · expectancy +0.04R · profit factor 1.10 over 25 closed trades" }] },
      }),
    );
    render(<BrainPanel />);
    await screen.findByText("Scanning paper: win rate 55%, risk 1.25% per trade.");
    expect(document.querySelector("[data-brain-from-base]")?.textContent).toBe("at base preset: no change");
    expect(document.querySelector("[data-brain-preset-rule]")?.textContent).toContain("normal band: base preset");
  });

  it("shows the resume button when panic is already on", async () => {
    brain.mockResolvedValue(
      payload({
        decision: { ...payload().decision, tone: "bad", action: "brake", panic: true, sentence: "Panic mode: not trading because 4 losses in a row." },
      }),
    );
    panicOff.mockResolvedValue({ panic: false });
    render(<BrainPanel />);
    fireEvent.click(await screen.findByRole("button", { name: "resume" }));
    await waitFor(() => expect(panicOff).toHaveBeenCalledTimes(1));
  });
});

describe("brain helpers", () => {
  it("names the action in plain words", () => {
    expect(actionWord("trade")).toBe("trading");
    expect(actionWord("brake")).toBe("brake");
    expect(actionWord("wait")).toBe("waiting");
    expect(actionWord("off")).toBe("off");
  });

  it("curveValues returns only finite numbers from one series", () => {
    const curves = { equity: [["a", 1], ["b", Number.NaN], ["c", 3]] as [string, number][], drawdown: [], risk: [], equity_now: 3, drawdown_now_pct: 0, peak: 3, points: 2 };
    expect(curveValues(curves, "equity")).toEqual([1, 3]);
    expect(curveValues(curves, "risk")).toEqual([]);
    expect(curveValues(undefined, "equity")).toEqual([]);
  });

  it("presetFromBase lists only the fields that moved from the base preset", () => {
    const p = payload();
    expect(presetFromBase(p.preset)).toEqual(["risk 1% → 1.25%", "3 → 4 trades/day", "daily cap 3% → 3.5%"]);
    expect(
      presetFromBase({ ...p.preset, risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3, no_trade_after_consecutive_losses: 2, cooldown_minutes: 45 }),
    ).toEqual(["brake after 2 losses", "45 min cooldown"]);
    expect(presetFromBase({ ...p.preset, basis: { ...p.preset.basis!, trades: 0 } })).toEqual([]);
    expect(presetFromBase({ ...p.preset, base: undefined })).toEqual([]);
  });

  it("presetMoves is null when the preset equals the running risk", () => {
    const p = payload();
    expect(presetMoves(p.preset, p.risk_now)).toBe("1% → 1.25% · 4 trades/day");
    expect(presetMoves({ ...p.preset, risk_per_trade_pct: 1.0, max_trades_per_day: 3 }, p.risk_now)).toBeNull();
  });
});

describe("brain forward vs base note", () => {
  it("shows the honest forward record against the 40-trade bar", async () => {
    const base = payload();
    brain.mockResolvedValue(
      payload({
        preset: {
          ...base.preset,
          forward: {
            trades: 7,
            min_trades: 40,
            profit_factor: 1.1,
            win_rate_pct: 42.9,
            expectancy_r: 0.12,
            min_profit_factor: 1.335,
            costs: "real and double",
            clears: false,
            text: "forward: 7 closed · PF 1.10 · 42.9% win · +0.12R · base preset stays (7/40 closed trades; the bar: 40 closed trades with PF above 1.335 on real and double costs)",
          },
        },
      }),
    );
    const { container } = render(<BrainPanel />);
    await screen.findByText(/base preset stays/);
    const note = container.querySelector("[data-brain-forward]");
    expect(note).not.toBeNull();
    expect(note?.getAttribute("data-forward-trades")).toBe("7");
    expect(note?.getAttribute("data-forward-clears")).toBe("no");
  });
});
