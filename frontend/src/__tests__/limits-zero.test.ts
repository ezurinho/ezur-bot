import { describe, expect, it } from "vitest";

import { countCap, limitEntries } from "../utils";

describe("limites apagados", () => {
  it("a stop at zero is read as no cap, not as a real maximum", () => {
    const rows = limitEntries({
      max_trades_per_day: 0,
      no_trade_after_consecutive_losses: 0,
    });
    expect(rows.find((row) => row.key === "max_trades_per_day")?.value).toBe("Uncapped");
    expect(rows.find((row) => row.key === "no_trade_after_consecutive_losses")?.value).toBe(
      "No Brake",
    );
  });

  it("a real stop is still showing", () => {
    expect(limitEntries({ max_trades_per_day: 3 })[0].value).toBe("3");
  });

  it("countCap distinguishes the off cap from the real maximum", () => {
    expect(countCap(0)).toBeNull();
    expect(countCap(undefined)).toBeNull();
    expect(countCap(3)).toBe(3);
  });
});
