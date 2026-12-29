import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { RepoAgentInfo, SnapshotData } from "../types";
import { repoAgentBlockedLines, repoAgentKindLines, repoAgentLine, repoAgentTitle } from "../repoAgent";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    journal: vi.fn(),
    trades: vi.fn(),
    autoMode: vi.fn(),
    setAutoMode: vi.fn(),
    brain: vi.fn(),
    health: vi.fn(),
    repoAgent: vi.fn(),
    runRepoAgent: vi.fn(),
  };
  return new Proxy(known, {
    get(target, key) {
      if (typeof key === "string" && !(key in target)) {
        target[key] = vi.fn().mockResolvedValue(undefined);
      }
      return target[key as string];
    },
  });
});

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    lastUpdate: Date.now(),
    refresh: () => undefined,
  }),
}));
vi.mock("../api", () => ({ api }));

import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { RepoAgentRow } from "../components/RepoAgentRow";
import { SimpleDashboard } from "../pages/SimpleDashboard";

const INFO: RepoAgentInfo = {
  available: true,
  report_line: "agent: Sync version spots · hit rate 67% (4/6) · 1 blocked",
  hit_rate: 4 / 6,
  wins: 4,
  tries: 6,
  blocked: [{ kind: "fix_docs_index", context: "docs/README.md", failures: 2, since: "2026-12-29T20:00:00Z" }],
  per_kind: {
    fix_version_consistency: { wins: 4, losses: 2, tries: 6, rate: 5 / 8, last: "2026-12-29T20:10:00Z" },
  },
  last: {
    ts: "2026-12-29T20:10:00Z",
    kind: "fix_version_consistency",
    context: "version-files",
    title: "Sync version spots",
    ok: true,
    detail: "updated 4 version files to 0.25.0",
  },
  memory_path: ".agent/memory.json",
};

function snapshot(): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-29:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-29T00:00:00Z",
      close_ts: "2026-12-29T23:59:59Z",
      phase: "open",
    },
    data: {
      provider: "public",
      quality: "ok",
      last_bar_ts: new Date(Date.now() - 60_000).toISOString(),
      staleness_ms: 0,
      bars_available: 8,
    },
    instruments: [
      {
        symbol: "BTC",
        role: "primary",
        enabled: true,
        tick_size: 0.1,
        tick_value: 0.001,
        point_value: null,
        currency: "USDT",
        decimals: 2,
      },
    ],
    quotes: {
      BTC: {
        last: 59_417.2,
        bid: 59_417.1,
        ask: 59_417.2,
        change: 40.9,
        change_pct: 0.07,
        ts: new Date().toISOString(),
      },
    },
    chart: {
      primary: "BTC",
      timeframe: "15m",
      timeframes: ["15m"],
      candles: [],
      series: [],
      zones: [],
      markers: [],
    },
    strategy: {
      id: "reference",
      name: "Reference (unvalidated)",
      version: "0.1.0",
      state: "idle",
      state_label: "Engine stopped",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
      rejections: {},
    },
    position: null,
    orders: [],
    risk: {
      equity: 25_000,
      open_risk: 0,
      daily_pnl: 0,
      daily_trades: 0,
      blocked: false,
      block_reason: null,
      block_count: 0,
      limits: {
        initial_capital: 25_000,
        risk_per_trade_pct: 1,
        max_daily_loss_pct: 2,
        daily_loss_limit: 500,
        max_trades_per_day: 8,
        loss_streak_cooldown_min: 240,
      },
    },
    promotion: null,
    stats: { closed: { trades: 0 }, equity: [{ equity: 24_900 }, { equity: 25_000 }] },
    day_stats: { trades: 0 },
    rejections: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "en" },
  } as unknown as SnapshotData;
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.repoAgent.mockResolvedValue(INFO);
  api.runRepoAgent.mockResolvedValue({
    report_line: "agent: Verify data manifests · hit rate 80% (4/5) · 0 blocked",
    memory: { hit_rate: 0.8, wins: 4, tries: 5, blocked: [], last: { title: "Verify data manifests", ok: true } },
  });
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.brain.mockResolvedValue({ forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 } });
  api.health.mockResolvedValue({ storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" } });
});

describe("repo agent line helpers", () => {
  it("uses the backend line and builds the same format when it is missing", () => {
    expect(repoAgentLine(INFO)).toBe("agent: Sync version spots · hit rate 67% (4/6) · 1 blocked");
    expect(repoAgentLine({ ...INFO, report_line: undefined })).toBe(
      "agent: Sync version spots · hit rate 67% (4/6) · 1 blocked",
    );
    expect(repoAgentLine(null)).toBe("agent: nothing to do · hit rate 0% (0/0) · 0 blocked");
  });

  it("lists the learned kinds, the blocked actions and the tooltip", () => {
    expect(repoAgentKindLines(INFO)).toEqual(["fix_version_consistency: 4/6 wins, rate 63%"]);
    expect(repoAgentBlockedLines(INFO)).toEqual(["fix_docs_index (docs/README.md) after 2 failures"]);
    const title = repoAgentTitle(INFO);
    expect(title).toContain("Memory: .agent/memory.json");
    expect(title).toContain("fix_docs_index");
  });
});

describe("the repo agent row", () => {
  it("shows one line and runs a cycle by hand", async () => {
    const { container } = render(<RepoAgentRow />);
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    const row = container.querySelector("[data-repo-agent]") as HTMLElement;
    expect(row.querySelector("[data-repo-agent-line]")?.textContent).toBe(INFO.report_line);
    expect(row.getAttribute("data-agent-blocked-count")).toBe("1");
    fireEvent.click(row.querySelector("[data-repo-agent-run]") as HTMLButtonElement);
    await waitFor(() => expect(api.runRepoAgent).toHaveBeenCalledWith(false));
    await waitFor(() =>
      expect(row.querySelector("[data-repo-agent-line]")?.textContent).toBe(
        "agent: Verify data manifests · hit rate 80% (4/5) · 0 blocked",
      ),
    );
  });

  it("shows the row on the Simple home", async () => {
    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );
    await screen.findByText("recent closes");
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    expect(container.querySelector("[data-repo-agent-line]")?.textContent).toBe(
      "agent: Sync version spots · hit rate 67% (4/6) · 1 blocked",
    );
  });

  it("hides the run button when the server cannot run the agent", async () => {
    api.repoAgent.mockResolvedValue({ ...INFO, available: false });
    const { container } = render(
      <ThemeProvider>
        <RepoAgentRow />
      </ThemeProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    expect(container.querySelector("[data-repo-agent-run]")).toBeNull();
    expect(container.querySelector("[data-repo-agent]")?.getAttribute("data-agent-available")).toBe("no");
  });
});
