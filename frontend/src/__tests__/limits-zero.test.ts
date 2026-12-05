import { describe, expect, it } from "vitest";

import { countCap, limitEntries } from "../utils";

describe("limites apagados", () => {
  it("un tope en cero se lee como sin tope, no como un maximo real", () => {
    const rows = limitEntries({
      max_trades_per_day: 0,
      no_trade_after_consecutive_losses: 0,
    });
    expect(rows.find((row) => row.key === "max_trades_per_day")?.value).toBe("sin tope");
    expect(rows.find((row) => row.key === "no_trade_after_consecutive_losses")?.value).toBe(
      "sin freno",
    );
  });

  it("un tope real se sigue mostrando", () => {
    expect(limitEntries({ max_trades_per_day: 3 })[0].value).toBe("3");
  });

  it("countCap distingue el tope apagado del maximo real", () => {
    expect(countCap(0)).toBeNull();
    expect(countCap(undefined)).toBeNull();
    expect(countCap(3)).toBe(3);
  });
});
