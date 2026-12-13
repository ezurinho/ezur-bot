import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({ api: {} }));

import { datasetNote } from "../pages/Lab";

describe("dataset quality at the end of a backtest", () => {
  it("stays quiet when the file has no holes", () => {
    expect(datasetNote({ gaps: 0, rows: 120 })).toBeNull();
    expect(datasetNote({ rows: 120 })).toBeNull();
  });

  it("names the missing bars so the result is not read as complete", () => {
    const note = datasetNote({ gaps: 2, rows: 120 });
    expect(note).toContain("2 bars");
    expect(note).toContain("inside a day");
  });

  it("uses the singular for one missing bar", () => {
    expect(datasetNote({ gaps: 1 })).toContain("1 bar ");
  });
});
