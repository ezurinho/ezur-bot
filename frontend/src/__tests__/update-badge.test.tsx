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

import { VersionBadge, shortNotes, shortNotesList } from "../components/VersionBadge";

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
      digest: "sha256:" + "a".repeat(64),
      error: null,
    });
    installUpdate.mockResolvedValue({ installed: true, version: "0.2.0", restart: true });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.1.60 → v0.2.0"));
    const sha = document.querySelector("[data-update-sha]") as HTMLElement;
    expect(sha.textContent).toContain("SHA-256");
    expect(sha.getAttribute("title")).toBe("a".repeat(64));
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

  it("lists up to three short changelog lines without duplicates", () => {
    expect(
      shortNotesList("# 0.2.0\n- one\n- **two**\n- one\n- three\n- four\n"),
    ).toEqual(["one", "two", "three"]);
    expect(shortNotesList(null)).toEqual([]);
    expect(shortNotesList("- a very long line that should be cut somewhere", 1, 12)).toEqual([
      "a very long…",
    ]);
    // Plain release bodies skip the version title and keep bullets when present.
    expect(shortNotesList("**ezur bot 0.1.73**\n\nInstall steps\n- faster smoke\n- calmer log")).toEqual([
      "faster smoke",
      "calmer log",
    ]);
    expect(shortNotesList("ezur bot 0.1.73\n\nDownload the exe")).toEqual(["Download the exe"]);
  });

  it("prefers the shipped changelog when the running version is the latest", async () => {
    update.mockResolvedValue({
      current: "0.1.73",
      latest: "0.1.73",
      available: false,
      url: null,
      notes: "ezur bot 0.1.73\n\nDownload the exe and run it",
      local_notes: "Add an **auto preset** card to Essential settings.",
      error: null,
    });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.1.73"));
    expect(screen.getByText("Add an auto preset card to Essential settings.")).toBeInTheDocument();
    expect(screen.queryByText("Download the exe and run it")).not.toBeInTheDocument();
  });

  it("shows the short changelog list in the popover", async () => {
    update.mockResolvedValue({
      current: "0.1.73",
      latest: "0.2.0",
      available: true,
      url: "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.0",
      notes: "# 0.2.0\n- faster smoke\n- fixed exit\n- calmer log\n- fourth line",
      asset_url: null,
      error: null,
    });
    const { container } = render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.1.73 → v0.2.0"));
    const items = container.querySelectorAll("[data-update-notes] li");
    expect(items).toHaveLength(3);
    expect(items[0].textContent).toBe("faster smoke");
    expect(items[2].textContent).toBe("calmer log");
  });

  it("says that auto-update is on and shows when it is installing", async () => {
    update.mockResolvedValue({
      current: "0.2.64",
      latest: "0.2.65",
      available: true,
      installable: true,
      url: "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.65",
      notes: "- auto update",
      asset_url: "https://example.com/ezur.exe",
      digest: "sha256:" + "a".repeat(64),
      auto_update: true,
      auto_state: "idle",
      error: null,
    });
    const { unmount } = render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.2.64 → v0.2.65"));
    expect(screen.getByText("auto-update is on: new versions install by themselves.")).toBeInTheDocument();
    unmount();

    update.mockResolvedValue({
      current: "0.2.64",
      latest: "0.2.65",
      available: true,
      installable: true,
      url: "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.65",
      notes: "- auto update",
      asset_url: "https://example.com/ezur.exe",
      digest: "sha256:" + "a".repeat(64),
      auto_update: true,
      auto_state: "downloading",
      error: null,
    });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.2.64 → v0.2.65"));
    expect(screen.getByText("installing the new version…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "installing…" })).toBeDisabled();
  });

  it("shows the blocked reason and hides the install button for an unsigned release", async () => {
    update.mockResolvedValue({
      current: "0.2.64",
      latest: "0.2.65",
      available: true,
      installable: false,
      url: "https://github.com/ezurinho/ezur-bot/releases/tag/v0.2.65",
      notes: "- auto update",
      asset_url: "https://example.com/ezur.exe",
      digest: "sha256:" + "a".repeat(64),
      signature_ok: false,
      blocked_reason: "bad release signature",
      auto_update: true,
      auto_state: "blocked",
      auto_error: "bad release signature",
      error: null,
    });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.2.64 → v0.2.65"));
    expect(screen.getByText("bad release signature")).toBeInTheDocument();
    expect(screen.getByText("auto-update is waiting: bad release signature")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "install and restart" })).not.toBeInTheDocument();
  });

  it("says when auto-update is off", async () => {
    update.mockResolvedValue({
      current: "0.2.65",
      latest: "0.2.65",
      available: false,
      url: null,
      notes: null,
      auto_update: false,
      auto_state: "off",
      error: null,
    });
    render(<VersionBadge />);
    fireEvent.click(await screen.findByText("v0.2.65"));
    expect(screen.getByText("auto-update is off.")).toBeInTheDocument();
  });
});
