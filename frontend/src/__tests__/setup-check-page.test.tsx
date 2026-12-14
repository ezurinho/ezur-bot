import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

let lastUpdate = Date.now() - 1_000;

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: {
      mode: "paper",
      instruments: [{ symbol: "BTCUSDT" }],
      risk: {
        daily_pnl: -80,
        daily_trades: 3,
        equity: 25008,
        open_risk: 0,
        limits: { daily_loss_limit: 500, max_trades_per_day: 8, risk_per_trade_pct: 1 },
      },
    },
    connection: "open",
    error: null,
    lastUpdate,
  }),
}));

vi.mock("../api", () => ({
  api: { update: vi.fn(), doctor: vi.fn() },
}));

import { api } from "../api";
import { SetupCheckPage } from "../pages/SetupCheck";

const update = vi.mocked(api.update);
const doctor = vi.mocked(api.doctor);

function updateInfo() {
  return {
    current: "0.1.70",
    latest: "0.1.70",
    available: false,
    url: null,
    notes: null,
    asset_name: null,
    asset_url: null,
    digest: null,
    checked_at: null,
    error: null,
  };
}

function doctorChecks() {
  return {
    ok: true,
    checks: [
      { label: "App files", value: "Dashboard and gates are present.", ok: true },
      { label: "Profile file", value: "Readable JSON with 6 top-level keys.", ok: true },
      { label: "Paper database", value: "Readable and consistent; 12 closed paper trades saved.", ok: true },
      { label: "Data folder", value: "Writable. 12.5 GB free.", ok: true },
    ],
  };
}

describe("Check my setup page", () => {
  beforeEach(() => {
    lastUpdate = Date.now() - 1_000;
    update.mockReset();
    doctor.mockReset();
    update.mockResolvedValue(updateInfo());
    doctor.mockResolvedValue(doctorChecks());
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
  });

  it("shows thirteen passing checks from saved state and the local files", async () => {
    render(<SetupCheckPage />);
    expect(await screen.findByText("13/13 checks pass")).toBeInTheDocument();
    expect(screen.getByText("Ready for paper.")).toBeInTheDocument();
    expect(screen.getByText("0.1.70 is the newest release.")).toBeInTheDocument();
    expect(screen.getByText(/Browser connected\. Paper engine\./)).toBeInTheDocument();
    expect(screen.getByText("Readable and consistent; 12 closed paper trades saved.")).toBeInTheDocument();
    expect(screen.getByText("Writable. 12.5 GB free.")).toBeInTheDocument();
    expect(
      screen.getByText("420 of 500 loss budget left; 5 of 8 trades left. 1 full-risk loss fits today. 170 left after one full-risk loss."),
    ).toBeInTheDocument();
  });

  it("copies the plain report and checks the release and files again", async () => {
    render(<SetupCheckPage />);
    await screen.findByText("13/13 checks pass");
    const clipboard = navigator.clipboard.writeText as ReturnType<typeof vi.fn>;

    fireEvent.click(screen.getByText("Copy report"));
    await waitFor(() => expect(clipboard).toHaveBeenCalledTimes(1));
    const report = String(clipboard.mock.calls[0][0]);
    expect(report).toContain("ezur bot · Check my setup");
    expect(report).toContain("PASS Installed version: 0.1.70");
    expect(report).toContain("PASS Data folder: Writable. 12.5 GB free.");
    expect(report.split("\n").filter((line) => line.startsWith("CHECK"))).toHaveLength(0);
    expect(
      await screen.findByText("Report copied. It contains saved state only."),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByText("Check again"));
    await waitFor(() => expect(update).toHaveBeenCalledTimes(2));
    expect(doctor).toHaveBeenCalledTimes(2);
    expect(await screen.findByText("Release and file checks are current.")).toBeInTheDocument();
  });

  it("turns the stale state line amber and does not claim ready", async () => {
    lastUpdate = Date.now() - 20_000;
    render(<SetupCheckPage />);
    expect(await screen.findByText("12/13 checks pass")).toBeInTheDocument();
    expect(
      screen.getByText(/Not updated for more than 15s\./),
    ).toBeInTheDocument();
    expect(screen.queryByText("Ready for paper.")).not.toBeInTheDocument();
  });

  it("shows a failed file check with its reason", async () => {
    doctor.mockResolvedValue({
      ok: false,
      checks: [
        { label: "App files", value: "Dashboard and gates are present.", ok: true },
        { label: "Profile file", value: "Readable JSON with 6 top-level keys.", ok: true },
        { label: "Paper database", value: "Readable and consistent; 12 closed paper trades saved.", ok: true },
        { label: "Data folder", value: "The data folder is not writable: /data", ok: false },
      ],
    });
    render(<SetupCheckPage />);

    expect(await screen.findByText("12/13 checks pass")).toBeInTheDocument();
    expect(screen.getByText("The data folder is not writable: /data")).toBeInTheDocument();
    expect(screen.getByText("1 check needs attention.")).toBeInTheDocument();
  });
});
