import { describe, expect, it } from "vitest";
import {
  isInstallingState,
  isNewerTag,
  shouldCheckUpdate,
  shouldReloadForVersion,
  UPDATE_INSTALL_POLL_MS,
  UPDATE_INTERVAL_MS,
  UPDATE_MIN_GAP_MS,
} from "../updateSchedule";

describe("update schedule", () => {
  it("checks on open and then never more than once per minute on focus bursts", () => {
    expect(shouldCheckUpdate(null, 1000)).toBe(true);
    expect(shouldCheckUpdate(1000, 1000 + UPDATE_MIN_GAP_MS - 1)).toBe(false);
    expect(shouldCheckUpdate(1000, 1000 + UPDATE_MIN_GAP_MS)).toBe(true);
  });

  it("keeps a ten minute periodic check", () => {
    expect(UPDATE_INTERVAL_MS).toBe(10 * 60 * 1000);
    expect(shouldCheckUpdate(0, UPDATE_INTERVAL_MS)).toBe(true);
  });

  it("shows the update only when the published tag is newer than the running version", () => {
    expect(isNewerTag("v0.2.09", "0.2.08")).toBe(true);
    expect(isNewerTag("0.2.09", "v0.2.08")).toBe(true);
    expect(isNewerTag("v0.2.08", "0.2.08")).toBe(false);
    expect(isNewerTag("v0.2.07", "0.2.08")).toBe(false);
    expect(isNewerTag("v1.0.0", "0.9.99")).toBe(true);
    expect(isNewerTag(null, "0.2.08")).toBe(false);
    expect(isNewerTag("v0.2.08", null)).toBe(false);
  });

  it("reloads only when the server answers with a different version", () => {
    expect(shouldReloadForVersion("0.2.64", "0.2.65")).toBe(true);
    expect(shouldReloadForVersion("0.2.65", "0.2.65")).toBe(false);
    expect(shouldReloadForVersion(null, "0.2.65")).toBe(false);
    expect(shouldReloadForVersion("0.2.64", null)).toBe(false);
    expect(shouldReloadForVersion("", "0.2.65")).toBe(false);
  });

  it("polls fast only while the automatic updater downloads or installs", () => {
    expect(isInstallingState("downloading")).toBe(true);
    expect(isInstallingState("installing")).toBe(true);
    expect(isInstallingState("idle")).toBe(false);
    expect(isInstallingState("blocked")).toBe(false);
    expect(isInstallingState(null)).toBe(false);
    expect(UPDATE_INSTALL_POLL_MS).toBe(2000);
  });
});
