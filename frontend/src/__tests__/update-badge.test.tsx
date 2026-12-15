import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const update = vi.fn();
const installUpdate = vi.fn();

vi.mock("../api", () => ({
  api: {
    update: () => update(),
    installUpdate: () => installUpdate(),
  },
}));

import { VersionBadge, shortNotes } from "../components/VersionBadge";

describe("update chip", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
    update.mockReset();
    installUpdate.mockReset();
  });

  it("shows the running version and opens the release notes", async () => {
    update.mockResolvedValue({
      current: "0.1.60",
      latest: "0.2.0",
      available: true,
      url: "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.0",
      notes: "# 0.2.0\n- faster smoke\n- fixed exit",
      asset_url: null,
      error: null,
    });
    render(<VersionBadge />);
    const chip = await screen.findByText("v0.1.60 → v0.2.0");
    fireEvent.click(chip);
    expect(screen.getByText("faster smoke")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "release page" })).toHaveAttribute(
      "href",
      "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.0",
    );
  });

  it("installs the asset when the release carries one", async () => {
    update.mockResolvedValue({
      current: "0.1.60",
      latest: "0.2.0",
      available: true,
      url: "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.0",
      notes: "0.2.0",
      asset_url: "https://example.com/ezur.exe",
      error: null,
    });
    installUpdate.mockResolvedValue({ installed: true, version: "0.2.0", restart: true });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.1.60 → v0.2.0"));
    fireEvent.click(screen.getByRole("button", { name: "install and restart" }));
    await waitFor(() => expect(installUpdate).toHaveBeenCalledTimes(1));
  });

  it("falls back to the shipped changelog when the release has no body", async () => {
    update.mockResolvedValue({
      current: "0.1.73",
      latest: null,
      available: false,
      url: null,
      notes: null,
      local_notes: "Add a flat **loss ladder** under the runway.",
      error: "URLError: offline",
    });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.1.73"));
    expect(screen.getByText("Add a flat loss ladder under the runway.")).toBeInTheDocument();
  });

  it("closes the notes with Escape and returns the focus", async () => {
    update.mockResolvedValue({
      current: "0.1.73",
      latest: null,
      available: false,
      url: null,
      notes: "# 0.1.73\n- faster smoke",
      error: null,
    });
    render(<VersionBadge />);
    const chip = await screen.findByText("v0.1.73");
    fireEvent.click(chip);
    expect(screen.getByRole("dialog", { name: "update notes" })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "update notes" })).not.toBeInTheDocument();
    expect(chip).toHaveFocus();
  });

  it("keeps the version visible when the check fails", async () => {
    update.mockResolvedValue({
      current: "0.1.60",
      latest: null,
      available: false,
      url: null,
      notes: null,
      error: "URLError: offline",
    });
    render(<VersionBadge />);
    expect(await screen.findByText("v0.1.60")).toBeInTheDocument();
  });

  it("shortens the first useful release line", () => {
    expect(shortNotes("# release\n\n- **fast** smoke")).toBe("fast smoke");
    expect(shortNotes("")).toBe("");
    expect(shortNotes(null)).toBe("");
  });
});
