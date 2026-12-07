import { describe, expect, it } from "vitest";

import { buildStrategyStatus } from "../strategyStatus";
import type { Phase, SnapshotData, StrategyBlock } from "../types";

/**
 * The card reads `status` and `strategy`, and optionally `promotion` and
 * `risk.edge` for the validation chip. Does not read session, feed, position or
 * orders: the partial fixture makes it explicit.
 */
function snap(
  strategy: Partial<StrategyBlock>,
  status: SnapshotData["status"] = "running",
  extra: Record<string, unknown> = {},
): SnapshotData {
  return {
    status,
    strategy: {
      id: "test",
      name: "Strategy de prueba",
      version: "1.0.0",
      state: "scanning",
      state_label: "Buscando",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
      ...strategy,
    },
    ...extra,
  } as unknown as SnapshotData;
}

function phase(
  key: string,
  label: string,
  detail: string | null,
  status: Phase["status"] = "done",
  extra: Partial<Phase> = {},
): Phase {
  return { key, label, status, ts: "2026-11-28T15:00:00Z", detail, ...extra };
}

describe("buildStrategyStatus", () => {
  it("paints the phases of each strategy, without shared fixed steps", () => {
    const reference = buildStrategyStatus(
      snap({
        name: "Referencia",
        phases: [
          phase("warmup", "Calentamiento", "29/23 candles"),
          phase("bias", "Sesgo", "short (59315.20 vs 59418.93)"),
          phase("trigger", "Disparo", "without crossing", "pending"),
        ],
      }),
    );

    const donchian = buildStrategyStatus(
      snap({
        name: "Donchian",
        phases: [
          phase("warmup", "Calentamiento", "80/55 candles"),
          phase("range", "Rango de apertura", "59,000.00 – 59,500.00"),
          phase("trigger", "Ruptura", "without break", "pending"),
        ],
      }),
    );

    expect(reference.steps.map((step) => [step.key, step.title, step.detail])).toEqual([
      ["warmup", "Calentamiento", "29/23 candles"],
      ["bias", "Sesgo", "short (59315.20 vs 59418.93)"],
      ["trigger", "Disparo", "without crossing"],
    ]);
    expect(reference.steps.map((step) => step.tone)).toEqual(["done", "done", "waiting"]);
    expect(reference.badgeTone).toBe("neutral");
    expect(reference.steps[0].ageBars).toBeNull();
    expect(reference.steps[0].changes).toBe(0);
    expect(reference.steps[0].history).toEqual([]);

    expect(donchian.steps.map((step) => [step.key, step.title, step.detail])).toEqual([
      ["warmup", "Calentamiento", "80/55 candles"],
      ["range", "Rango de apertura", "59,000.00 – 59,500.00"],
      ["trigger", "Ruptura", "without break"],
    ]);

    // The bias is from the reference; the rank, from Donchian. If the card
    // search for fixed keys again, one of the two lists would lose its phase.
    expect(donchian.steps.map((step) => step.key)).not.toContain("bias");
    expect(reference.steps.map((step) => step.key)).not.toContain("range");

    // A single evaluation, that of the last phase; It is not repeated per row.
    expect(reference.evaluated).toBe("15:00 UTC");
    expect(reference.evaluatedIso).toBe("2026-11-28T15:00:00Z");
    expect(reference.validation).toBeNull();
  });

  it("with an open position the badge says in position and not Waiting", () => {
    const result = buildStrategyStatus(
      snap({ state: "in_position", state_label: "In position", phases: [] }),
    );

    expect(result.badge).toBe("In position");
    expect(result.badgeTone).toBe("good");
  });

  it("exposes the gap that the strategy publishes, without inventing it", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          phase("trigger", "Disparo", "without crossing", "pending", {
            missing: "SMA9/SMA21 cross",
          }),
          phase("bias", "Sesgo", "flat", "done"),
        ],
      }),
    );

    expect(result.steps[0].missing).toBe("SMA9/SMA21 cross");
    expect(result.steps[1].missing).toBeNull();
  });

  it("takes the time of the most recent phase", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          { ...phase("warmup", "Calentamiento", "29/23 candles"), ts: "2026-11-28T14:00:00Z" },
          { ...phase("trigger", "Disparo", "without crossing", "pending"), ts: "2026-11-28T15:30:00Z" },
        ],
      }),
    );

    expect(result.evaluated).toBe("15:30 UTC");
    expect(result.evaluatedIso).toBe("2026-11-28T15:30:00Z");
  });

  it("reads age and history from backend, without calculating them", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          phase("trigger", "Disparo", "without crossing", "pending", {
            since: "2026-11-28T15:00:00Z",
            age_bars: 34,
            changes: 1,
            history: [
              { status: "active", ts: "2026-11-28T14:00:00Z" },
              { status: "pending", ts: "2026-11-28T15:00:00Z" },
            ],
          }),
        ],
      }),
    );

    expect(result.steps[0].since).toBe("2026-11-28T15:00:00Z");
    expect(result.steps[0].ageBars).toBe(34);
    expect(result.steps[0].changes).toBe(1);
    expect(result.steps[0].history.map((event) => event.tone)).toEqual([
      "active",
      "waiting",
    ]);
  });

  it("a rejection is counted as a warning, not a made-up step", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          phase("warmup", "Calentamiento", "29/23 candles"),
          phase("trigger", "Ruptura", "without break", "pending"),
        ],
        rejection: { code: "stop_too_wide", message: "stop de 3.2 ATR" },
      }),
    );

    expect(result.steps.map((step) => step.key)).toEqual(["warmup", "trigger"]);
    expect(result.notice).toBe(
      "The strategy rejected a signal: The required stop is wider than the maximum allowed.",
    );
    expect(result.badgeTone).toBe("warn");
  });

  it("The badge follows the phases and status, not just the engine", () => {
    const failed = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "no entry", "failed")] }),
    );
    expect(failed.badgeTone).toBe("warn");

    const done = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "lista", "done")] }),
    );
    expect(done.badgeTone).toBe("good");

    const paused = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "no entry", "pending")] }, "paused"),
    );
    expect(paused.badgeTone).toBe("warn");

    const error = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "no entry", "pending")] }, "error"),
    );
    expect(error.badgeTone).toBe("bad");
  });

  it("the validation chip leaves promotion and edge, without adding steps", () => {
    const rejected = buildStrategyStatus(
      snap(
        { phases: [phase("trigger", "Disparo", "without crossing", "pending")] },
        "running",
        { promotion: { required: true, passed: false, size_factor: 0.25 } },
      ),
    );

    expect(rejected.validation).toEqual({
      tone: "warn",
      text: "Promotion rejected · risk ×0.25",
      href: "#promotion",
    });
    expect(rejected.steps.map((step) => step.key)).toEqual(["trigger"]);

    const edge = buildStrategyStatus(
      snap(
        { phases: [phase("trigger", "Disparo", "without crossing", "pending")] },
        "running",
        { risk: { edge: { passes: false } } },
      ),
    );

    expect(edge.validation).toEqual({
      tone: "warn",
      text: "Edge below cost",
      href: null,
    });
  });
});