import { describe, expect, it } from "vitest";

import { ageLabel, linkBanner, snapshotAgeLabel } from "../utils";

describe("age of data", () => {
  it("does not say \"0 s ago\": a newly arrived data is \"just now\"", () => {
    expect(ageLabel(0)).toBe("just now");
    expect(ageLabel(2_000)).toBe("just now");
  });

  it("counts seconds, minutes and hours with its unit", () => {
    expect(ageLabel(42_000)).toBe("42 s ago");
    expect(ageLabel(5 * 60_000)).toBe("5 min ago");
    expect(ageLabel(3 * 3_600_000)).toBe("3 h ago");
  });

  it("a clock going backwards does not produce negative ages", () => {
    expect(ageLabel(-30_000)).toBe("just now");
  });
});

describe("dead link poster", () => {
  const now = 1_800_000_000_000;

  it("with the connection open there is no sign", () => {
    expect(linkBanner("open", now - 1_000, now)).toBeNull();
  });

  it("on the first load no data no crash is announced", () => {
    // The pages already show its skeleton; an "offline" here would be
    // premature and would alarm before knowing if there is a link.
    expect(linkBanner("connecting", null, now)).toBeNull();
  });

  it("closed no data says there is nothing to show", () => {
    const banner = linkBanner("closed", null, now);
    expect(banner?.tone).toBe("bad");
    expect(banner?.title).toBe("No connection to ezur");
    expect(banner?.detail).toContain("No data from the engine has arrived yet: there is nothing to show.");
  });

  it("closed with data date the last snapshot and warns that nothing is updated", () => {
    const banner = linkBanner("closed", now - 95_000, now);
    expect(banner?.tone).toBe("bad");
    expect(banner?.detail).toContain("The data on the screen is from 2 min ago: nothing is being updated.");
    expect(banner?.detail).not.toContain("95 ago");
  });

  it("reconnecting with previous data is amber, not red: it retries itself", () => {
    const banner = linkBanner("connecting", now - 20_000, now);
    expect(banner?.tone).toBe("warn");
    expect(banner?.title).toBe("Reconnecting with ezur");
    expect(banner?.detail).toContain("The data on the screen is from 20 s ago. It retries on its own; until it returns, nothing is updated.");
  });
});

describe("silence on an open socket", () => {
  const now = 1_800_000_000_000;

  it("says nothing while the snapshots keep arriving", () => {
    expect(snapshotAgeLabel("open", now - 2_000, now)).toBeNull();
  });

  it("names the wait when the socket is open but no snapshot arrives", () => {
    // A 60 s gap between 1m candles is normal: only 150 s of silence is stale.
    expect(snapshotAgeLabel("open", now - 42_000, now)).toBeNull();
    expect(snapshotAgeLabel("open", now - 200_000, now)).toBe("last data 3 min ago");
  });

  it("leaves a closed link to its own banner", () => {
    expect(snapshotAgeLabel("closed", now - 42_000, now)).toBeNull();
    expect(snapshotAgeLabel("open", null, now)).toBeNull();
  });
});