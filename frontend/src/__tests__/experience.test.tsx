import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { THEMES, ThemeProvider, useTheme } from "../theme";
import { ToastProvider, useToast } from "../toast";
import { CommandPalette, type PaletteItem } from "../components/CommandPalette";
import { AnimatedNumber } from "../components/AnimatedNumber";
import { Info } from "../components/Info";
import { ThemePicker } from "../components/ThemePicker";
import { Onboarding } from "../components/Onboarding";

describe("temas", () => {
  beforeEach(() => {
    window.localStorage.clear();
    delete document.documentElement.dataset.theme;
  });

  function Probe() {
    const { theme, setTheme } = useTheme();
    return (
      <>
        <span data-testid="theme">{theme}</span>
        <button type="button" onClick={() => setTheme("matrix")}>
          matrix
        </button>
      </>
    );
  }

  it("boots into wraith and writes it to the document", () => {
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    );
    expect(screen.getByTestId("theme")).toHaveTextContent("wraith");
    expect(document.documentElement.dataset.theme).toBe("wraith");
  });

  it("recuerda el tema elegido entre recargas", () => {
    window.localStorage.setItem("ezur.theme", "ember");
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    );
    expect(screen.getByTestId("theme")).toHaveTextContent("ember");
    expect(document.documentElement.dataset.theme).toBe("ember");
  });

  it("ignore a non-existent theme instead of running out of colors", () => {
    window.localStorage.setItem("ezur.theme", "neon-pink");
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    );
    expect(screen.getByTestId("theme")).toHaveTextContent("wraith");
  });

  it("publishes seven themes and they all have three samples", () => {
    expect(THEMES.map((item) => item.id)).toEqual([
      "wraith",
      "hud",
      "aurora",
      "ember",
      "matrix",
      "rgb",
      "daylight",
    ]);
    for (const theme of THEMES) expect(theme.swatch).toHaveLength(3);
  });

  it("the selector applies the theme and closes the menu", () => {
    render(
      <ThemeProvider>
        <ThemePicker />
      </ThemeProvider>,
    );
    act(() => {
      screen.getByLabelText(/Theme:/).click();
    });
    act(() => {
      screen.getByRole("menuitemradio", { name: /Aurora/ }).click();
    });
    expect(document.documentElement.dataset.theme).toBe("aurora");
    expect(screen.queryByRole("menu")).toBeNull();
  });
});

describe("avisos", () => {
  beforeEach(() => {
    vi.useRealTimers();
  });

  function Trigger() {
    const { push } = useToast();
    return (
      <button type="button" onClick={() => push({ title: "Engine stopped", tone: "good" })}>
        lanzar
      </button>
    );
  }

  it("shows the notice launched from any component", () => {
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    );
    act(() => {
      screen.getByRole("button", { name: "lanzar" }).click();
    });
    expect(screen.getByRole("status")).toHaveTextContent("Engine stopped");
  });

  it("It closes itself when its time is up", async () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    );
    act(() => {
      screen.getByRole("button", { name: "lanzar" }).click();
    });
    expect(screen.getAllByRole("status")).toHaveLength(1);
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(screen.queryAllByRole("status")).toHaveLength(0);
    vi.useRealTimers();
  });

  it("the close button removes it prematurely", () => {
    render(
      <ToastProvider>
        <Trigger />
      </ToastProvider>,
    );
    act(() => {
      screen.getByRole("button", { name: "lanzar" }).click();
    });
    act(() => {
      screen.getByRole("button", { name: "Close notice" }).click();
    });
    expect(screen.queryAllByRole("status")).toHaveLength(0);
  });
});

function mockMotion(reduce: boolean) {
  window.matchMedia = ((query: string) => ({
    matches: reduce && query.includes("reduce"),
    media: query,
    onchange: null,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}

describe("contadores animados", () => {
  it("with reduced movement write the final value without animation", () => {
    mockMotion(true);
    render(<AnimatedNumber value={1234.5} />);
    expect(screen.getByText("1,235")).toBeInTheDocument();
  });

  it("reaches the exact value when the animation ends", async () => {
    mockMotion(false);
    render(<AnimatedNumber value={250} />);
    await waitFor(() => expect(screen.getByText("250")).toBeInTheDocument());
  });

  it("arranca en el valor recibido, no en cero", () => {
    mockMotion(false);
    render(<AnimatedNumber value={98.5} />);
    expect(screen.getByText("99")).toBeInTheDocument();
  });
});

describe("explicaciones", () => {
  it("shows help text upon request", () => {
    render(<Info term="R" text="what you risk per operation" />);
    const dot = screen.getByRole("button", { name: /What is R/ });
    act(() => {
      dot.click();
    });
    expect(screen.getByRole("tooltip")).toHaveTextContent("what you risk per operation");
  });
});

describe("paleta de comandos", () => {
  const items: PaletteItem[] = [
    { id: "a", label: "Start", group: "Vista", run: vi.fn() },
    { id: "b", label: "Pause the engine", group: "Engine", hint: "paused", run: vi.fn() },
  ];

  it("filtra por subcadena", () => {
    render(<CommandPalette open items={items} onClose={() => undefined} />);
    const input = screen.getByLabelText("Search view or action");
    fireEvent.change(input, { target: { value: "pau" } });
    expect(screen.getAllByRole("option")).toHaveLength(1);
    expect(screen.getByText("Pause the engine")).toBeInTheDocument();
  });

  it("execute the active option with Enter", () => {
    const run = vi.fn();
    render(
      <CommandPalette open items={[{ id: "x", label: "stop the engine", group: "Engine", run }]} onClose={() => undefined} />,
    );
    const input = screen.getByLabelText("Search view or action");
    act(() => {
      input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    });
    expect(run).toHaveBeenCalled();
  });

  it("cerrada no renderiza nada", () => {
    const { container } = render(<CommandPalette open={false} items={items} onClose={() => undefined} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("graphics that explain", () => {
  it("underwater curve measures against the peak, not the start", async () => {
    const { drawdownCurve } = await import("../components/Underwater");
    const series = drawdownCurve([
      { equity: 100 },
      { equity: 120 },
      { equity: 90 },
      { equity: 130 },
    ]);
    expect(series[0]).toBe(0);
    expect(series[1]).toBe(0);
    expect(series[2]).toBeCloseTo(-25, 5);
    expect(series[3]).toBe(0);
  });

  it("without points it does not invent a curve", async () => {
    const { drawdownCurve } = await import("../components/Underwater");
    expect(drawdownCurve([])).toEqual([]);
  });

  it("The operation bar marks stop, entry and target", async () => {
    const { TradeRange } = await import("../components/TradeRange");
    const { container } = render(
      <TradeRange side="short" entry={100} stop={104} target={92} price={96} />,
    );
    const bar = container.querySelector("[data-trade-range]");
    expect(bar).not.toBeNull();
    expect(bar?.textContent).toContain("stop");
    expect(bar?.textContent).toContain("target");
    const dot = container.querySelector(".trade-range-price");
    expect(dot?.className).toContain("up");
  });

  it("in a short, the labels and zones follow the real axis", async () => {
    const { TradeRange } = await import("../components/TradeRange");
    const { container } = render(
      <TradeRange side="short" entry={100} stop={104} target={92} price={96} />,
    );
    // Axis 92..104: target on the left, stop on the right.
    const labels = container.querySelector(".trade-range-labels");
    expect(labels?.firstElementChild?.textContent).toContain("target");
    expect(labels?.lastElementChild?.textContent).toContain("stop");
    const loss = container.querySelector(".trade-range-loss") as HTMLElement;
    const win = container.querySelector(".trade-range-win") as HTMLElement;
    // Loss from entry (66.7%) to stop (100%), not from 0 to target.
    expect(parseFloat(loss.style.left)).toBeCloseTo(66.7, 0);
    expect(parseFloat(loss.style.width)).toBeCloseTo(33.3, 0);
    expect(parseFloat(win.style.left)).toBeCloseTo(0, 0);
    expect(parseFloat(win.style.width)).toBeCloseTo(66.7, 0);
  });

  it("aimless says it instead of drawing a false bar", async () => {
    const { TradeRange } = await import("../components/TradeRange");
    render(<TradeRange side="long" entry={100} stop={95} target={null} price={101} />);
    expect(screen.getByText(/No target defined/)).toBeInTheDocument();
  });

  it("without a price it does not blame the target", async () => {
    const { TradeRange } = await import("../components/TradeRange");
    render(<TradeRange side="long" entry={100} stop={95} target={110} price={null} />);
    expect(screen.getByText(/No current price/)).toBeInTheDocument();
    expect(screen.queryByText(/No target defined/)).not.toBeInTheDocument();
  });
});

describe("summary of the day in essential mode", () => {
  it("The history line at the beginning does not invent zeros or ties", async () => {
    const { historyFoot } = await import("../pages/Dashboard");
    expect(historyFoot({ trades: 0 })).toContain("No closures yet: no PF or hope to measure");
    expect(historyFoot({ trades: 4, wins: 4, losses: 0, profit_factor: 1, expectancy_r: 0.4 })).toBe(
      "History (4 closures): PF ∞ · 0 R",
    );
    expect(historyFoot({ trades: 4, wins: 2, losses: 2, profit_factor: 1.5, expectancy_r: 0.2 })).toBe(
      "History (4 closures): PF 2 · 0 R",
    );
    expect(historyFoot({ trades: 2 })).toBe("History (2 closures): PF — · —");
  });

  it("account winners, losers and the worst result", async () => {
    const { summarize } = await import("../pages/SimpleDashboard");
    const recap = summarize([
      { pnl_net: -10, exit_reason: "stop" },
      { pnl_net: 30, exit_reason: "target" },
      { pnl_net: -50, exit_reason: "stop" },
    ]);
    expect(recap.total).toBe(3);
    expect(recap.wins).toBe(1);
    expect(recap.losses).toBe(2);
    expect(recap.worst).toBe(-50);
    expect(recap.best).toBe(30);
    expect(recap.mainReason).toBe("stop");
  });

  it("without operations it invents no summary", async () => {
    const { summarize } = await import("../pages/SimpleDashboard");
    const recap = summarize([]);
    expect(recap.total).toBe(0);
    expect(recap.mainReason).toBeNull();
    expect(recap.fees).toBe(0);
    expect(recap.gross).toBe(0);
  });

  it("The \"today\" leaves out the operations of previous days", async () => {
    const { tradesSince } = await import("../pages/SimpleDashboard");
    const trades = [
      { id: 1, closed_ts: "2026-11-23T15:00:00Z", pnl_net: -10 },
      { id: 2, closed_ts: "2026-11-24T01:10:00Z", pnl_net: 12 },
      { id: 3, closed_ts: "2026-11-24T04:00:00Z", pnl_net: -3 },
    ];
    const today = tradesSince(trades, "2026-11-24T00:00:00Z");
    expect(today.map((trade) => trade.id)).toEqual([2, 3]);
  });

  it("without session date does not affirm \"today\"", async () => {
    const { tradesSince } = await import("../pages/SimpleDashboard");
    const trades = [{ id: 1, closed_ts: "2026-11-24T01:10:00Z", pnl_net: 12 }];
    expect(tradesSince(trades, null)).toEqual([]);
    expect(tradesSince(trades, "no-es-fecha")).toEqual([]);
  });

  it("separates commissions from the gross result", async () => {
    const { summarize } = await import("../pages/SimpleDashboard");
    const recap = summarize([
      { pnl_net: -10, fees: 3.5, exit_reason: "stop" },
      { pnl_net: 5, fees: 2.5, exit_reason: "target" },
    ]);
    expect(recap.fees).toBeCloseTo(6);
    // −10 + 5 + 6 = +1 before commissions: the rule won, the cost did not.
    expect(recap.gross).toBeCloseTo(1);
  });
});

describe("why don't you come in", () => {
  it("teaches the most repeated motif, not the last", async () => {
    const { dominantRejection } = await import("../reasons");
    expect(dominantRejection({ no_price: 2, stop_too_wide: 9 })).toEqual({
      code: "stop_too_wide",
      count: 9,
    });
  });

  it("without rejections do not invent a reason", async () => {
    const { dominantRejection } = await import("../reasons");
    expect(dominantRejection(undefined)).toBeNull();
    expect(dominantRejection({})).toBeNull();
  });

  it("a stop below the minimum is explained in words", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    expect(plainReason("stop_too_tight")).toContain("The required stop is tighter than the minimum allowed: Market noise would sweep it away before the idea could be fulfilled.");
    expect(unblockHint("stop_too_tight")).toContain("profile low");
  });

  it("a reason with zero rejections does not count", async () => {
    const { dominantRejection } = await import("../reasons");
    expect(dominantRejection({ no_price: 0 })).toBeNull();
  });
});

describe("cumshots without operations", () => {
  it("separates \"the risk ruled them out\" from \"the rule did not fire\"", async () => {
    const { explainEmptyRun } = await import("../pages/Lab");
    const rolled = explainEmptyRun(0, { stop_too_wide: 9, no_price: 1 });
    expect(rolled).toContain("No trades: risk rejected 10 signals. Most common: The required stop is wider than the maximum allowed. (9 times).");
    expect(rolled).toContain("No trades: risk rejected 10 signals. Most common: The required stop is wider than the maximum allowed. (9 times).");
    const silent = explainEmptyRun(0, undefined);
    expect(silent).toContain("No trades: The input rule was not satisfied on any candle in the dataset.");
    expect(silent).not.toContain("rejected");
  });

  it("with operations does not add explanation", async () => {
    const { explainEmptyRun } = await import("../pages/Lab");
    expect(explainEmptyRun(5, {})).toBeNull();
    expect(explainEmptyRun(1, { stop_too_wide: 3 })).toBeNull();
  });
});

describe("concentration phrase", () => {
  it("with few operations it warns that it is noise", async () => {
    const { concentrationNote } = await import("../pages/Stats");
    const note = concentrationNote({ trades: 6, wins: 1, top5_share: 1 });
    expect(note).toContain("noise");
    expect(note).toContain("a single trade");
  });

  it("without dependence on the five best, he says it without alarming", async () => {
    const { concentrationNote } = await import("../pages/Stats");
    const note = concentrationNote({ trades: 120, wins: 60, top5_share: 0.22 });
    expect(note).toContain("does not depend");
    expect(note).not.toContain("noise");
  });

  it("little concentration but negative sign without the five says it", async () => {
    const { concentrationNote } = await import("../pages/Stats");
    const note = concentrationNote({
      trades: 120,
      wins: 60,
      top5_share: 0.3,
      pnl_without_top5: -40,
    });
    expect(note).toContain("sign flips");
    expect(note).toContain("-40");
  });
});

describe("graph freshness", () => {
  const now = Date.parse("2026-11-23T05:00:00Z");

  it("a candle from a minute ago is live", async () => {
    const { marketFreshness } = await import("../utils");
    expect(marketFreshness("2026-11-23T04:59:10Z", now).tone).toBe("live");
  });

  it("ten minutes late is not live", async () => {
    const { marketFreshness } = await import("../utils");
    const fresh = marketFreshness("2026-11-23T04:50:00Z", now);
    expect(fresh.tone).toBe("lag");
    expect(fresh.label).toContain("10 min");
  });

  it("no data he says it and he doesn't pretend", async () => {
    const { marketFreshness } = await import("../utils");
    expect(marketFreshness(null, now)).toEqual({ tone: "none", label: "no data" });
  });

  it("an hour stopped is counted in hours", async () => {
    const { marketFreshness } = await import("../utils");
    const fresh = marketFreshness("2026-11-23T03:00:00Z", now);
    expect(fresh.tone).toBe("stale");
    expect(fresh.label).toContain("2 h");
  });
});

describe("feed drop and return notices", () => {
  it("the first observation does not warn", async () => {
    const { stallNotice } = await import("../utils");
    expect(stallNotice(undefined, "stale", "stopped 20 min ago")).toBeNull();
    expect(stallNotice(undefined, "live", "en vivo")).toBeNull();
  });

  it("When stopping, it warns once, with the details of the stop", async () => {
    const { stallNotice } = await import("../utils");
    const notice = stallNotice("live", "stale", "stopped 20 min ago");
    expect(notice?.tone).toBe("bad");
    expect(notice?.title).toBe("The market stopped coming");
    expect(notice?.detail).toContain("20 min");
  });

  it("seguir parado no repite el aviso", async () => {
    const { stallNotice } = await import("../utils");
    expect(stallNotice("stale", "stale", "stopped 40 min ago")).toBeNull();
  });

  it("on return it reports positively", async () => {
    const { stallNotice } = await import("../utils");
    const notice = stallNotice("stale", "live", "en vivo");
    expect(notice?.tone).toBe("good");
    expect(notice?.title).toBe("The feed is back");
  });

  it("a short delay is not a crash", async () => {
    const { stallNotice } = await import("../utils");
    expect(stallNotice("live", "lag", "retrasado 3 min")).toBeNull();
    expect(stallNotice("lag", "live", "en vivo")).toBeNull();
  });
});

describe("streak phrase depends on configured pause", () => {
  it("without pause it says it lasts until the next session", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    expect(plainReason("consecutive_losses", { lossStreakCooldownMin: 0 })).toContain("next session starts");
    expect(unblockHint("consecutive_losses", { lossStreakCooldownMin: 0 })).toContain("start of the next session");
  });

  it("with pause says how many minutes", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    const context = { lossStreakCooldownMin: 45 };
    expect(plainReason("consecutive_losses", context)).toContain("It failed several times in a row and is now paused: check the market again 45 minutes after the last trade. Each new loss restarts the pause.");
    expect(unblockHint("consecutive_losses", context)).toContain("45 min");
  });

  it("an outdated feed is explained without technical jargon", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    expect(plainReason("stale_data")).toContain("The market has gone too long without delivering new candlesticks. It doesn't open trades with outdated data.");
    expect(unblockHint("stale_data")).toContain("It will be unlocked when fresh candles arrive again.");
  });

  it("an old sign command is explained without technical jargon", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    expect(plainReason("stale_order")).toContain("The pending order took too long and was canceled: It does not execute an old signal.");
    expect(unblockHint("stale_order")).toContain("it unlocks with a new signal");
  });

  it("an expired sign is explained without technical jargon", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    expect(plainReason("stale_signal")).toContain("The signal expired before reaching the risk level: Do not open a trade with an old entry.");
    expect(plainReason("stale_signal")).toContain("The signal expired before reaching the risk level: Do not open a trade with an old entry.");
    expect(unblockHint("stale_signal")).toContain("it unlocks with a new signal");
  });

  it("a minimum notional rejection is explained without technical jargon", async () => {
    const { plainReason, unblockHint } = await import("../reasons");
    expect(plainReason("below_min_notional")).toContain("The order does not meet the minimum value of the instrument and was rejected.");
    expect(unblockHint("below_min_notional")).toContain("larger order");
  });

  it("no engine rejection falls under 'Technical reason'", async () => {
    const { plainReason } = await import("../reasons");
    // The codes returned by server/risk.py: must all have human phrase.
    const codes = [
      "emergency_active",
      "order_pending",
      "position_open",
      "max_trades_reached",
      "consecutive_losses",
      "no_price",
      "stale_data",
      "stale_order",
      "stale_signal",
      "below_min_notional",
      "gap_through_stop",
      "gap_through_target",
      "invalid_stop",
      "invalid_stop_side",
      "invalid_target_side",
      "stop_too_wide",
      "outside_window",
      "excluded_window",
      "daily_loss_limit",
      "daily_profit_limit",
      "cooldown_active",
      "size_below_minimum",
    ];
    for (const code of codes) {
      expect(plainReason(code)).not.toContain("Technical reason");
    }
  });
});

describe("Server rates are displayed as a percentage, not a fraction", () => {
  it("win_rate 0.333 is painted as 33.3%, not 0.33%", async () => {
    const { toEntries } = await import("../pages/Stats");
    const entries = toEntries({ win_rate: 0.3333, pnl_net: -512.23 });
    expect(entries.win_rate.format).toBe("pct");
    expect(entries.win_rate.value).toBeCloseTo(33.33, 2);
    expect(entries.pnl_net.value).toBeCloseTo(-512.23, 2);
    expect(entries.pnl_net.format).toBe("price");
  });

  it("The counts are integers and the distribution of the top 5 is a percentage", async () => {
    const { toEntries } = await import("../pages/Stats");
    const entries = toEntries({ trades: 9, wins: 3, top5_share: 1 });
    expect(entries.trades.format).toBe("text");
    expect(entries.trades.value).toBe(9);
    expect(entries.wins.format).toBe("text");
    expect(entries.top5_share.format).toBe("pct");
    expect(entries.top5_share.value).toBe(100);
  });
});

describe("server spans are not painted with internal keys", () => {
  it("the side and the abbreviated day are in English", async () => {
    const { bucketLabel } = await import("../pages/Stats");
    expect(bucketLabel("long")).toBe("buy");
    expect(bucketLabel("short")).toBe("sell");
    expect(bucketLabel("Mon")).toBe("Monday");
    expect(bucketLabel("wed")).toBe("Wednesday");
  });

  it("ISO hours, months and days are left as is", async () => {
    const { bucketLabel } = await import("../pages/Stats");
    expect(bucketLabel("01:00")).toBe("01:00");
    expect(bucketLabel("2026-11")).toBe("2026-11");
    expect(bucketLabel("2026-11-24")).toBe("2026-11-24");
  });
});

describe("the advantage card does not turn an average into a conclusion", () => {
  it("with short and medium negative sample says that there is no demonstrated advantage", async () => {
    const { evidenceNote } = await import("../pages/Stats");
    const note = evidenceNote({ trades: 9, expectancy_r: -0.59, expectancy_ci80_low: -1.08 });
    expect(note).toContain("9 trades");
    expect(note).toContain("With 9 trades the sample is short: useful to see the mechanics, not to conclude. The mean is negative (-1 R) and the 80% interval falls to -1 R: with this data there is no proven edge; the system is losing.");
  });

  it("a positive mean with the interval touching zero still proves nothing", async () => {
    const { evidenceNote } = await import("../pages/Stats");
    const note = evidenceNote({ trades: 60, expectancy_r: 0.2, expectancy_ci80_low: -0.05 });
    expect(note).toContain("touches zero");
    expect(note).toContain("The mean is positive (+0 R), but the 80% interval touches zero (0 R): the edge is not proven.");
  });

  it("It only has an advantage if the floor of the IC80 exceeds zero", async () => {
    const { evidenceNote } = await import("../pages/Stats");
    const note = evidenceNote({ trades: 120, expectancy_r: 0.3, expectancy_ci80_low: 0.05 });
    expect(note).toContain("signs of edge");
    expect(note).not.toContain("sample is short");
  });
});

describe("the \"today\" of the history uses the day of the session (UTC)", () => {
  it("cuts at midnight UTC even if the browser is in another zone", async () => {
    const { periodStart } = await import("../pages/History");
    const now = new Date("2026-11-24T05:00:00Z");
    expect(periodStart("today", now)).toBe("2026-11-24T00:00:00.000Z");
  });

  it("If the engine opens at another time, \"today\" begins at the opening of your session", async () => {
    const { periodStart } = await import("../pages/History");
    const now = new Date("2026-11-24T15:00:00Z");
    expect(periodStart("today", now, "2026-11-24T14:30:00+00:00")).toBe(
      "2026-11-24T14:30:00.000Z",
    );
  });

  it("\"everything\" does not impose a date", async () => {
    const { periodStart } = await import("../pages/History");
    expect(periodStart("all")).toBeUndefined();
  });

  it("\"current month\" starts on day 1 and is not the last 30 days", async () => {
    const { periodStart } = await import("../pages/History");
    const now = new Date("2026-11-24T05:00:00Z");
    expect(periodStart("month", now)).toBe("2026-11-01T00:00:00.000Z");
    expect(periodStart("30d", now)).toBe("2026-10-25T05:00:00.000Z");
  });
});

describe("onboarding describes the actual engine", () => {
  beforeEach(() => window.localStorage.clear());

  it("When it reaches the limit it stops opening, it does not turn off the bot", () => {
    render(<Onboarding />);
    expect(screen.getByText(/stop opening trades/)).toBeInTheDocument();
    expect(screen.queryByText(/se para/)).toBeNull();
    expect(screen.getByText(/is not validated/)).toBeInTheDocument();
    expect(screen.getByText(/Statistics/)).toBeInTheDocument();
  });
});

describe("server connection notices", () => {
  it("does not warn at startup", async () => {
    const { connectionNotice } = await import("../utils");
    expect(connectionNotice(false, "connecting").notice).toBeNull();
    expect(connectionNotice(false, "open").notice).toBeNull();
  });

  it("When the connection drops, it warns only once, without repeating each retry", async () => {
    const { connectionNotice } = await import("../utils");
    const first = connectionNotice(false, "closed");
    expect(first.notice?.tone).toBe("bad");
    expect(first.notice?.title).toContain("No connection to ezur");
    expect(first.down).toBe(true);

    const retry = connectionNotice(first.down, "closed");
    expect(retry.notice).toBeNull();
    const beat = connectionNotice(retry.down, "connecting");
    expect(beat.notice).toBeNull();
    expect(beat.down).toBe(true);
  });

  it("When you return, it warns positively and resets the latch.", async () => {
    const { connectionNotice } = await import("../utils");
    const back = connectionNotice(true, "open");
    expect(back.notice?.title).toBe("Connection restored with ezur");
    expect(back.notice?.tone).toBe("good");
    expect(back.down).toBe(false);
    expect(connectionNotice(back.down, "open").notice).toBeNull();
  });
});

describe("legible risk limits", () => {
  it("translates the server keys and puts a unit on them", async () => {
    const { limitEntries } = await import("../utils");
    const rows = limitEntries({
      daily_loss_limit: -22.5,
      max_daily_loss_pct: 3,
      loss_streak_cooldown_min: 30,
      max_trades_per_day: 3,
    });
    const byKey = Object.fromEntries(rows.map((row) => [row.key, row]));
    expect(byKey.daily_loss_limit.label).toBe("Daily loss wall");
    // A money limit shows its cents: 22.50 is not 23.
    expect(byKey.daily_loss_limit.value).toBe("-22.50");
    expect(byKey.max_daily_loss_pct.value).toBe("3%");
    expect(byKey.loss_streak_cooldown_min.value).toBe("30 min");
    // The caps are integer counts: "3.00 operations" does not exist.
    expect(byKey.max_trades_per_day.value).toBe("3");
  });

  it("with soft brakes the streak is described as a brake, not a pause", async () => {
    const { limitEntries } = await import("../utils");
    const rows = limitEntries({
      soft_brake_at: 600,
      loss_streak_cooldown_min: 45,
      no_trade_after_consecutive_losses: 3,
    });
    const byKey = Object.fromEntries(rows.map((row) => [row.key, row]));
    expect(byKey.loss_streak_cooldown_min.label).toBe("Cooldown after a loss streak");
    expect(byKey.no_trade_after_consecutive_losses.label).toBe("Brake after N losses");
  });

  it("a new key appears readable instead of disappearing", async () => {
    const { limitEntries } = await import("../utils");
    const rows = limitEntries({ max_position_units: 12 });
    expect(rows[0].label).toBe("max position units");
    expect(rows[0].value).toBe("12");
  });
});

describe("open operation forecast", () => {
  it("says the two figures in money and warns that they are gross", async () => {
    const { positionOutlook } = await import("../pages/SimpleDashboard");
    const text = positionOutlook(61.04, 2.5);
    expect(text).toContain("If it hits the stop it loses 61");
    expect(text).toContain("gains 153");
    expect(text).toContain("3 R");
    expect(text).toContain("before fees");
  });

  it("without objective does not invent a prize figure", async () => {
    const { positionOutlook } = await import("../pages/SimpleDashboard");
    const text = positionOutlook(40, null);
    expect(text).toContain("loses 40");
    expect(text).not.toContain("target");
  });

  it("measures the target in R from the entry, stop and target", async () => {
    const { positionRewardRatio } = await import("../pages/SimpleDashboard");
    expect(
      positionRewardRatio({ entry_price: 100, stop_price: 90, target_price: 130 }),
    ).toBe(3);
    // A short has the stop above the entry; the distance is absolute.
    expect(
      positionRewardRatio({ entry_price: 100, stop_price: 110, target_price: 70 }),
    ).toBe(3);
    expect(
      positionRewardRatio({ entry_price: 100, stop_price: 100, target_price: 130 }),
    ).toBeNull();
    expect(
      positionRewardRatio({ entry_price: 100, stop_price: 90, target_price: null }),
    ).toBeNull();
    expect(
      positionRewardRatio({ entry_price: 100, stop_price: 90, target_price: 100 }),
    ).toBeNull();
  });
});

describe("cropped history", () => {
  it("It doesn't say anything while the entire list fits", async () => {
    const { rowsNote } = await import("../pages/History");
    expect(rowsNote(0)).toBeNull();
    expect(rowsNote(199)).toBeNull();
  });

  it("When you reach the limit, it warns that there may be more and how to see it", async () => {
    const { rowsNote } = await import("../pages/History");
    const note = rowsNote(200);
    expect(note).toContain("200");
    expect(note).toContain("Reached the limit of 200: older trades may exist. Narrow the period or use the CSV (up to 5000 rows) to see them.");
    expect(note).toContain("CSV");
  });
});

describe("cropped laboratory history", () => {
  it("It doesn't say anything while the entire list fits", async () => {
    const { historyNote } = await import("../pages/Lab");
    expect(historyNote(0)).toBeNull();
    expect(historyNote(8)).toBeNull();
  });

  it("with more runs than holes, it says how many there are in total", async () => {
    const { historyNote } = await import("../pages/Lab");
    const note = historyNote(12);
    expect(note).toContain("8");
    expect(note).toContain("12");
  });

  it("with the page cropped, it does not present the crop as a total", async () => {
    const { historyNote } = await import("../pages/Lab");
    const note = historyNote(25, 8, true);
    expect(note).toContain("at least");
    expect(note).toContain("25");
    expect(note).not.toContain("in total");
  });
});

describe("session schedule with two zones", () => {
  it("gives the window in UTC in addition to the browser time", async () => {
    const { sessionWindow } = await import("../utils");
    const window = sessionWindow("2026-11-24T00:00:00Z", "2026-11-24T23:59:00Z");
    expect(window?.utc).toBe("00:00 → 23:59");
    expect(window?.local).toContain("→");
  });

  it("without valid dates it does not invent a schedule", async () => {
    const { sessionWindow } = await import("../utils");
    expect(sessionWindow("", "x")).toBeNull();
  });
});

describe("equity curve reference", () => {
  it("use actual initial capital, not first closing loaded", async () => {
    const { baselineLine } = await import("../components/EquityChart");
    const line = baselineLine([{ equity: 24400 }, { equity: 24500 }], 25000);
    expect(line).toEqual({ price: 25000, title: "initial capital" });
  });

  it("Without initial capital, what is the line?", async () => {
    const { baselineLine } = await import("../components/EquityChart");
    expect(baselineLine([{ equity: 24400 }], null)).toEqual({
      price: 24400,
      title: "first closure loaded",
    });
    expect(baselineLine([], null)).toBeNull();
  });
});

describe("risk help with real capital", () => {
  it("calculates the amount on the capital that arrives, not on a fixed one", async () => {
    const { riskHelp } = await import("../pages/SimpleSettings");
    expect(riskHelp(1, 25000)).toContain("250");
    expect(riskHelp(0.5, 24510.3)).toContain("123");
  });

  it("without capital it does not teach an invented number", async () => {
    const { riskHelp } = await import("../pages/SimpleSettings");
    const text = riskHelp(1, null);
    expect(text).not.toMatch(/\d{2,}[.,]\d{2}/);
  });
});

describe("summary labels", () => {
  it("translates the keys and leaves a new one legible", async () => {
    const { toEntries } = await import("../pages/Stats");
    const entries = toEntries({ profit_factor: 0.35, new_metric: 1 });
    expect(entries.profit_factor.label).toBe("Profit factor");
    expect(entries.new_metric.label).toBe("new metric");
  });
});

describe("expanded summary units", () => {
  it("The P&L without top 5 is money and the duration is in minutes", async () => {
    const { toEntries } = await import("../pages/Stats");
    const entries = toEntries({ pnl_without_top5: -702.3, avg_duration_minutes: 128, r_total: -4.98 });
    expect(entries.pnl_without_top5.format).toBe("price");
    expect(entries.avg_duration_minutes.format).toBe("duration");
    expect(entries.r_total.label).toBe("Total R");
  });

  it("Impossible closures are counted as integers and with their name", async () => {
    const { toEntries } = await import("../pages/Stats");
    const entry = toEntries({ impossible_durations: 2 }).impossible_durations;
    expect(entry.label).toBe("Impossible closures");
    expect(entry.format).toBe("text");
  });

  it("a profit factor without losses is said to be infinite, not 1.00", async () => {
    const { toEntries } = await import("../pages/Stats");
    const entry = toEntries({ trades: 3, wins: 3, losses: 0, profit_factor: 1 }).profit_factor;
    expect(entry.value).toBe("∞ (lossless)");
    expect(entry.format).toBe("text");
    // With real losses the server number rules as is.
    const normal = toEntries({ trades: 4, wins: 2, losses: 2, profit_factor: 1.5 }).profit_factor;
    expect(normal.value).toBe(1.5);
    expect(normal.format).toBe("number");
  });

  it("the laboratory applies the same rule as Statistics", async () => {
    const { pfText, pfTitle } = await import("../pages/Lab");
    expect(pfText({ wins: 5, losses: 0, profit_factor: 1 })).toBe("∞");
    expect(pfTitle({ wins: 5, losses: 0, profit_factor: 1 })).toContain("No losses yet: the profit factor has no denominator");
    expect(pfText({ wins: 3, losses: 2, profit_factor: 1.37 })).toBe("1");
    expect(pfText({ wins: 0, losses: 0, profit_factor: 0 })).toBe("0");
    expect(pfTitle({ wins: 3, losses: 2, profit_factor: 1.37 })).toBeUndefined();
  });
});