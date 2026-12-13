import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

let lastUpdate = Date.now() - 1_000;

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: { mode: "paper", instruments: [{ symbol: "BTCUSDT" }] },
    connection: "open",
    error: null,
    lastUpdate,
  }),
}));

vi.mock("../api", () => ({
  api: { update: vi.fn() },
}));

import { api } from "../api";
import { SetupCheckPage } from "../pages/SetupCheck";

const update = vi.mocked(api.update);

function updateInfo() {
  return {
    current: "0.1.66",
    latest: "0.1.66",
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

describe("Check my setup page", () => {
  beforeEach(() => {
    lastUpdate = Date.now() - 1_000;
    update.mockReset();
    update.mockResolvedValue(updateInfo());
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
  });

  it("shows six passing checks from saved state", async () => {
    render(<SetupCheckPage />);
    expect(await screen.findByText("6/6 checks pass")).toBeInTheDocument();
    expect(screen.getByText("Ready for paper.")).toBeInTheDocument();
    expect(screen.getByText("0.1.66 is the newest release.")).toBeInTheDocument();
    expect(screen.getByText(/Browser connected\. Paper engine\./)).toBeInTheDocument();
  });

  it("copies the plain report and checks the release again", async () => {
    render(<SetupCheckPage />);
    await screen.findByText("6/6 checks pass");
    const clipboard = navigator.clipboard.writeText as ReturnType<typeof vi.fn>;

    fireEvent.click(screen.getByText("Copy report"));
    await waitFor(() => expect(clipboard).toHaveBeenCalledTimes(1));
    const report = String(clipboard.mock.calls[0][0]);
    expect(report).toContain("ezur bot · Check my setup");
    expect(report).toContain("PASS Installed version: 0.1.66");
    expect(report.split("\n").filter((line) => line.startsWith("CHECK"))).toHaveLength(0);
    expect(
      await screen.findByText("Report copied. It contains saved state only."),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByText("Check again"));
    await waitFor(() => expect(update).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("Release check is current.")).toBeInTheDocument();
  });

  it("turns the stale state line amber and does not claim ready", async () => {
    lastUpdate = Date.now() - 20_000;
    render(<SetupCheckPage />);
    expect(await screen.findByText("5/6 checks pass")).toBeInTheDocument();
    expect(
      screen.getByText(/Not updated for more than 15s\./),
    ).toBeInTheDocument();
    expect(screen.queryByText("Ready for paper.")).not.toBeInTheDocument();
  });
});
