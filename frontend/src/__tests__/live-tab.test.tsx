import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { api } = vi.hoisted(() => ({
  api: {
    alerts: vi.fn(),
    config: vi.fn(),
    strategySchema: vi.fn(),
    liveStatus: vi.fn(),
    liveKill: vi.fn(),
    liveKillOff: vi.fn(),
    patchConfig: vi.fn(),
    alertsTest: vi.fn(),
  },
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { ConfigPage } from "../pages/Config";
import { ToastProvider } from "../toast";

const STATUS = {
  mode: "paper",
  broker: "okx",
  environment: "demo",
  can_start: false,
  live_enabled: false,
  adapter_implemented: true,
  confirmation_set: false,
  dry_run: true,
  keys_present: false,
  kill_switch: false,
  kill_switch_file: "data/LIVE_KILL",
  limits: {
    max_order_notional_usd: 100,
    max_position_notional_usd: 250,
    max_daily_loss_usd: 50,
    max_orders_per_day: 10,
    allowed_symbols: [],
    leverage: 1,
    margin_mode: "isolated",
    attach_tp_sl: true,
  },
  status: null,
};

beforeEach(() => {
  vi.clearAllMocks();
  api.alerts.mockResolvedValue({ enabled: false, reason: "unconfigured" });
  api.config.mockResolvedValue({});
  api.strategySchema.mockResolvedValue({ params_schema: { properties: {} } });
  api.liveStatus.mockResolvedValue(STATUS);
  api.liveKill.mockResolvedValue({ kill_switch: true, path: "data/LIVE_KILL" });
  api.liveKillOff.mockResolvedValue({ kill_switch: false, path: "data/LIVE_KILL" });
});

describe("live tab", () => {
  it("shows the live status and toggles the kill switch", async () => {
    api.liveStatus
      .mockResolvedValueOnce(STATUS)
      .mockResolvedValueOnce({ ...STATUS, kill_switch: true })
      .mockResolvedValueOnce(STATUS);

    render(
      <ToastProvider>
        <ConfigPage />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "live" }));
    await screen.findByText("Live trading (OKX)");
    expect(await screen.findByText("on (no real orders)")).toBeInTheDocument();
    expect(screen.getByText("missing")).toBeInTheDocument();
    expect(screen.getByText("100")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Stop live orders" }));
    await waitFor(() => expect(api.liveKill).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("ON: no orders")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Allow live orders again" }));
    await waitFor(() => expect(api.liveKillOff).toHaveBeenCalledTimes(1));
  });

  it("shows the funding status and the recent live orders", async () => {
    api.liveStatus.mockResolvedValue({
      ...STATUS,
      funding: {
        rate_bps_8h: 1.25,
        next_utc: "2026-12-23T16:00:00+00:00",
        filter_bps_8h: 3,
        source: "csv",
        file: "data/funding/BTCUSDT_funding_binance.csv",
      },
      recent_orders: [
        {
          ts: "2026-12-23T10:00:00+00:00",
          event: "dry_run_open",
          symbol: "BTC",
          side: "buy",
          size: 1,
          notional: 100,
        },
      ],
    });
    render(
      <ToastProvider>
        <ConfigPage />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "live" }));
    expect(await screen.findByText(/1\.25 bps per 8h/)).toBeInTheDocument();
    expect(screen.getByText(/next payment 16:00 UTC/)).toBeInTheDocument();
    expect(screen.getByText(/dry_run_open/)).toBeInTheDocument();
  });
});
