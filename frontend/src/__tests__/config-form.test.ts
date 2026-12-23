import { describe, expect, it } from "vitest";

import {
  instrumentsFromConfig,
  numericError,
  paramsForm,
  paramsPayload,
  scheduleError,
  sizingForm,
  sizingPayload,
  withContextInstrument,
} from "../pages/Config";

const PROPERTIES = {
  fast: { type: "integer", title: "Fast", default: 9 },
  stop_atr: { type: "number", title: "Stop Atr", default: 1.5 },
};

describe("strategy parameters form", () => {
  it("opens with what the engine uses, not with the schematic defaults", () => {
    const form = paramsForm(PROPERTIES, { fast: 7, stop_atr: 6 });
    expect(form).toEqual({ fast: "7", stop_atr: "6" });
  });

  it("without saved values ​​it falls to the default of the scheme", () => {
    expect(paramsForm(PROPERTIES, undefined)).toEqual({ fast: "9", stop_atr: "1.5" });
  });

  it("converts numeric to number and respects the decimal point", () => {
    const payload = paramsPayload(PROPERTIES, { fast: "7", stop_atr: "1,25" }, {});
    expect(payload).toEqual({ fast: 7, stop_atr: 1.25 });
  });

  it("an empty field keeps the current value instead of sending the default", () => {
    const payload = paramsPayload(PROPERTIES, { fast: "", stop_atr: "2" }, {
      fast: 7,
      stop_atr: 6,
    });
    expect(payload).toEqual({ fast: 7, stop_atr: 2 });
  });

  it("does not invent parameters that the schema does not declare", () => {
    const payload = paramsPayload(PROPERTIES, { fast: "7", ghost: "1" }, {});
    expect(Object.keys(payload)).toEqual(["fast"]);
  });
});

const PRIMARY = {
  symbol: "BTC",
  role: "primary" as const,
  venue_symbol: "BTC-USDT",
  enabled: true,
  tick_size: 0.01,
  tick_value: 0.00001,
  point_value: null,
  currency: "USDT",
  decimals: 2,
  session_template: "CRYPTO24",
};

describe("lista de instrumentos", () => {
  it("read the entire configuration file, not the snapshot", () => {
    const items = instrumentsFromConfig({ instruments: { items: [PRIMARY], primary: "BTC" } });
    expect(items).toEqual([PRIMARY]);
    expect(instrumentsFromConfig(null)).toBeNull();
    expect(instrumentsFromConfig({ instruments: {} })).toBeNull();
  });

  it("The new instrument copies the primary contract and is out of context", () => {
    const result = withContextInstrument([PRIMARY], "ETH-USDT", "");
    expect("items" in result).toBe(true);
    if (!("items" in result)) return;
    expect(result.items).toHaveLength(2);
    expect(result.items[1]).toMatchObject({
      symbol: "ETH-USDT",
      role: "context",
      venue_symbol: null,
      enabled: true,
      tick_size: PRIMARY.tick_size,
      tick_value: PRIMARY.tick_value,
      session_template: "CRYPTO24",
    });
    expect(result.items[0]).toEqual(PRIMARY);
  });

  it("the written square is saved as is", () => {
    const result = withContextInstrument([PRIMARY], "ETH", "ETH-USDT");
    if (!("items" in result)) throw new Error("esperaba lista");
    expect(result.items[1].venue_symbol).toBe("ETH-USDT");
  });

  it("reject empty or repeated ysymbols instead of saving them", () => {
    const blank = withContextInstrument([PRIMARY], "", "");
    expect(blank).toEqual({ error: "Write the symbol of the instrument." });
    const duplicate = withContextInstrument([PRIMARY], "btc", "");
    expect("error" in duplicate).toBe(true);
    if ("error" in duplicate) expect(duplicate.error).toContain("btc");
  });
});

const RISK_LABELS = { risk_per_trade_pct: "Risk per operation (%)" };

describe("advanced forms guards", () => {
  it("an empty field is not saved as zero", () => {
    expect(numericError({ risk_per_trade_pct: "" }, RISK_LABELS)).toContain(
      "Risk per operation",
    );
  });

  it("rechaza texto y negativos", () => {
    expect(numericError({ risk_per_trade_pct: "dos" }, RISK_LABELS)).toContain('"Risk per operation (%)" is not a number.');
    expect(numericError({ risk_per_trade_pct: "-1" }, RISK_LABELS)).toContain("negative");
  });

  it("acepta la coma decimal", () => {
    expect(numericError({ risk_per_trade_pct: "0,25" }, RISK_LABELS)).toBeNull();
  });

  it("unformatted or impossible time stops before saving", () => {
    const labels = { session_close_time: "Logout" };
    expect(scheduleError({ session_close_time: "9" }, labels)).toContain("HH:MM");
    expect(scheduleError({ session_close_time: "25:00" }, labels)).toContain('"Logout" is not a valid time (00:00–23:59).');
    expect(scheduleError({ session_close_time: "23:59" }, labels)).toBeNull();
  });
});
describe("position sizing form", () => {
  it("opens with the values the engine uses now", () => {
    const form = sizingForm({
      sizing: "vol_target",
      target_vol_annual: 0.3,
      kelly_fraction: 0.25,
      short_risk_factor: 0.7,
      max_gross_leverage: 2,
    });
    expect(form).toEqual({
      sizing: "vol_target",
      target_vol_annual: "30",
      kelly_fraction: "0.25",
      short_risk_factor: "0.7",
      max_gross_leverage: "2",
    });
  });

  it("writes the target volatility as a fraction and keeps empty leverage off", () => {
    const result = sizingPayload({
      sizing: "vol_target",
      target_vol_annual: "20",
      kelly_fraction: "0.5",
      short_risk_factor: "1",
      max_gross_leverage: "",
    });
    expect(result.error).toBeNull();
    expect(result.patch).toEqual({
      sizing: "vol_target",
      target_vol_annual: 0.2,
      kelly_fraction: 0.5,
      short_risk_factor: 1,
      max_gross_leverage: null,
    });
  });

  it("a vol target without a target does not save", () => {
    const result = sizingPayload({
      sizing: "vol_target",
      target_vol_annual: "",
      kelly_fraction: "0.5",
      short_risk_factor: "1",
      max_gross_leverage: "",
    });
    expect(result.error).toContain("target volatility");
  });

  it("rejects a Kelly fraction above one and a short factor of zero", () => {
    const kelly = sizingPayload({
      sizing: "kelly",
      target_vol_annual: "",
      kelly_fraction: "1.5",
      short_risk_factor: "1",
      max_gross_leverage: "",
    });
    expect(kelly.error).toContain("Kelly fraction");
    const short = sizingPayload({
      sizing: "fixed_fractional",
      target_vol_annual: "",
      kelly_fraction: "0.5",
      short_risk_factor: "0",
      max_gross_leverage: "",
    });
    expect(short.error).toContain("Short risk factor");
  });
});
