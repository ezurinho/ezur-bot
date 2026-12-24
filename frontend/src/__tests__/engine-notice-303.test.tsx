import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";
import type { LinkState } from "../utils";

const api = vi.hoisted(() => ({
  trades: vi.fn(() => Promise.resolve([{ symbol: "BTC", side: "long", pnl_net: 180, r_multiple: 3 }])),
}));

vi.mock("../api", () => ({ api }));

import { EngineBanner } from "../components/EngineBanner";
import { engineBanner, tradeClosedNotice } from "../engineNotice";
import { ToastProvider, useToast } from "../toast";
import { useEngineNotices } from "../useEngineNotices";

function snapshot(
  status: SnapshotData["status"],
  dailyTrades: number,
  quality: string = "ok",
  lastBarTs: string = new Date().toISOString(),
): SnapshotData {
  return {
    status,
    risk: { daily_trades: dailyTrades },
    data: { quality, last_bar_ts: lastBarTs },
  } as unknown as SnapshotData;
}

function Harness({
  snap,
  connection = "open",
  onOpenHistory = () => undefined,
}: {
  snap: SnapshotData;
  connection?: LinkState;
  onOpenHistory?: () => void;
}) {
  const { push } = useToast();
  const banner = useEngineNotices(snap, connection, Date.now(), Date.now(), push, onOpenHistory);
  return banner ? <EngineBanner info={banner} onOpen={onOpenHistory} /> : null;
}

beforeEach(() => {
  vi.clearAllMocks();
  api.trades.mockImplementation(() =>
    Promise.resolve([{ symbol: "BTC", side: "long", pnl_net: 180, r_multiple: 3 }]),
  );
});

describe("engine banner helper", () => {
  it("stays quiet while the engine runs or the link is down", () => {
    expect(engineBanner("running", "open", false)).toBeNull();
    expect(engineBanner(null, "open", false)).toBeNull();
    expect(engineBanner("stopped", "closed", false)).toBeNull();
    expect(engineBanner("stopped", "connecting", false)).toBeNull();
    expect(engineBanner("stopped", "open", true)).toBeNull();
  });

  it("names the stopped, paused and error conditions with what to do", () => {
    expect(engineBanner("stopped", "open", false)).toEqual({
      tone: "warn",
      title: "The engine is stopped",
      detail: "No new paper trades until it starts again.",
      action: "open Start",
    });
    expect(engineBanner("paused", "open", false)).toEqual({
      tone: "warn",
      title: "The engine is paused",
      detail: "No new paper trades while it is paused.",
      action: "open Start",
    });
    expect(engineBanner("error", "open", false)).toEqual({
      tone: "bad",
      title: "The engine has an error",
      detail: "Open Start to see the message and start it again.",
      action: "open Start",
    });
  });
});

describe("trade closed notice", () => {
  it("shows the newest trade result and the R multiple", () => {
    const win = tradeClosedNotice(1, { symbol: "BTC", side: "long", pnl_net: 180, r_multiple: 3 });
    expect(win.title).toBe("BTC buy closed +180.00");
    expect(win.detail).toBe("+3.00R · The result is in Home and History.");
    expect(win.tone).toBe("good");
    expect(win.ttl).toBe(8000);

    const loss = tradeClosedNotice(1, { symbol: "ETH", side: "short", pnl_net: -30, r_multiple: -0.5 });
    expect(loss.title).toBe("ETH sell closed -30.00");
    expect(loss.detail).toBe("-0.50R · The result is in Home and History.");
    expect(loss.tone).toBe("info");
  });

  it("falls back to the plain count without a readable trade", () => {
    expect(tradeClosedNotice(1, null).title).toBe("A trade was closed");
    expect(tradeClosedNotice(1, { symbol: "BTC", side: "long" }).title).toBe("A trade was closed");
    expect(tradeClosedNotice(1, { symbol: "BTC", side: "long", pnl_net: 10 }).detail).toBe(
      "The result is in Home and History.",
    );
    const many = tradeClosedNotice(3, { symbol: "BTC", side: "long", pnl_net: 10 });
    expect(many.title).toBe("3 trades closed");
    expect(many.tone).toBe("info");
  });
});

describe("engine banner on screen", () => {
  it("shows the stopped condition and opens Start", () => {
    const onOpen = vi.fn();
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("stopped", 0)} onOpenHistory={onOpen} />
      </ToastProvider>,
    );
    const banner = view.container.querySelector("[data-engine-banner]");
    expect(banner).not.toBeNull();
    expect(banner?.getAttribute("data-engine-banner")).toBe("warn");
    expect(banner?.textContent).toContain("The engine is stopped.");
    expect(banner?.textContent).toContain("No new paper trades until it starts again.");
    fireEvent.click(view.container.querySelector("[data-engine-banner-open]")!);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  it("hides the banner while the engine runs", () => {
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 0)} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-engine-banner]")).toBeNull();
  });
});

describe("new trade toast", () => {
  it("shows the trade result and opens History from the toast", async () => {
    const onOpenHistory = vi.fn();
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 0)} onOpenHistory={onOpenHistory} />
      </ToastProvider>,
    );
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 1)} onOpenHistory={onOpenHistory} />
      </ToastProvider>,
    );
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("BTC buy closed +180.00"));
    expect(api.trades).toHaveBeenCalledWith({ limit: 1 });
    expect(screen.getByRole("status")).toHaveTextContent("+3.00R · The result is in Home and History.");
    const action = view.container.querySelector("[data-toast-action]") as HTMLButtonElement;
    expect(action.textContent).toBe("open History");
    fireEvent.click(action);
    expect(onOpenHistory).toHaveBeenCalledTimes(1);
    expect(view.container.querySelector("[data-toast]")).toBeNull();
  });

  it("keeps the plain notice when the trade cannot be read", async () => {
    api.trades.mockRejectedValueOnce(new Error("offline"));
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 0)} />
      </ToastProvider>,
    );
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 1)} />
      </ToastProvider>,
    );
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("A trade was closed"));
    expect(screen.getByRole("status")).toHaveTextContent("The result is in Home and History.");
  });

  it("groups several trades closed at once", async () => {
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 1)} />
      </ToastProvider>,
    );
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 3)} />
      </ToastProvider>,
    );
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("2 trades closed"));
  });

  it("does not fire on the first snapshot or when the count goes down", async () => {
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 2)} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 0)} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
    expect(api.trades).not.toHaveBeenCalled();
  });
});

describe("toast timer", () => {
  function Trigger() {
    const { push } = useToast();
    return (
      <button
        type="button"
        onClick={() =>
          push({
            title: "BTC buy closed +180.00",
            detail: "+3.00R",
            tone: "good",
            ttl: 1000,
            action: { label: "open History", run: () => undefined },
          })
        }
      >
        launch
      </button>
    );
  }

  it("pauses while the pointer is over the toast and resumes after", () => {
    vi.useFakeTimers();
    try {
      render(
        <ToastProvider>
          <Trigger />
        </ToastProvider>,
      );
      act(() => {
        screen.getByRole("button", { name: "launch" }).click();
      });
      const toast = document.querySelector("[data-toast]") as HTMLElement;
      act(() => {
        vi.advanceTimersByTime(600);
      });
      fireEvent.mouseEnter(toast);
      act(() => {
        vi.advanceTimersByTime(5000);
      });
      expect(document.querySelector("[data-toast]")).not.toBeNull();
      fireEvent.mouseLeave(toast);
      act(() => {
        vi.advanceTimersByTime(500);
      });
      expect(document.querySelector("[data-toast]")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("pauses while a button inside the toast has focus", () => {
    vi.useFakeTimers();
    try {
      render(
        <ToastProvider>
          <Trigger />
        </ToastProvider>,
      );
      act(() => {
        screen.getByRole("button", { name: "launch" }).click();
      });
      const action = document.querySelector("[data-toast-action]") as HTMLButtonElement;
      fireEvent.focus(action);
      act(() => {
        vi.advanceTimersByTime(5000);
      });
      expect(document.querySelector("[data-toast]")).not.toBeNull();
      fireEvent.blur(action);
      act(() => {
        vi.advanceTimersByTime(1000);
      });
      expect(document.querySelector("[data-toast]")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("feed stall toast", () => {
  it("warns once when the feed goes stale and once when it comes back", () => {
    const live = new Date().toISOString();
    const stale = new Date(Date.now() - 20 * 60_000).toISOString();
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 0, "ok", live)} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 0, "stale", stale)} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")?.textContent).toContain(
      "The market stopped coming",
    );
    // Still stale on the next snapshot: no second toast.
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 0, "stale", new Date(Date.now() - 25 * 60_000).toISOString())} />
      </ToastProvider>,
    );
    expect(view.container.querySelectorAll("[data-toast]").length).toBe(1);
    view.rerender(
      <ToastProvider>
        <Harness snap={snapshot("running", 0, "ok", new Date().toISOString())} />
      </ToastProvider>,
    );
    const texts = Array.from(view.container.querySelectorAll("[data-toast]")).map(
      (node) => node.textContent ?? "",
    );
    expect(texts.some((text) => text.includes("The feed is back"))).toBe(true);
  });

  it("does not call a healthy 4h candle stale", () => {
    // The server grades quality with the timeframe: ok even when the last
    // candle closed hours ago. The wall-clock label alone must not warn.
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 0, "ok", new Date(Date.now() - 3 * 3600_000).toISOString())} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
  });

  it("stays quiet while the link is down", () => {
    const stale = new Date(Date.now() - 20 * 60_000).toISOString();
    const view = render(
      <ToastProvider>
        <Harness snap={snapshot("running", 0, "stale", stale)} connection="closed" />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
  });
});
