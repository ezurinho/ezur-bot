import { describe, expect, it } from "vitest";

import { buildStrategyStatus } from "../strategyStatus";
import type { Phase, SnapshotData, StrategyBlock } from "../types";

/**
 * La tarjeta solo lee `status` y `strategy`; el resto del snapshot no
 * participa. El fixture parcial lo deja explícito: si algún día vuelve a
 * depender de sesión, feed o riesgo, este test no lo va a tapar.
 */
function snap(
  strategy: Partial<StrategyBlock>,
  status: SnapshotData["status"] = "running",
): SnapshotData {
  return {
    status,
    strategy: {
      id: "test",
      name: "Estrategia de prueba",
      version: "1.0.0",
      state: "scanning",
      state_label: "Buscando",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
      ...strategy,
    },
  } as unknown as SnapshotData;
}

function phase(
  key: string,
  label: string,
  detail: string | null,
  status: Phase["status"] = "done",
): Phase {
  return { key, label, status, ts: "2026-11-28T15:00:00Z", detail };
}

describe("buildStrategyStatus", () => {
  it("pinta las fases de cada estrategia, sin pasos fijos compartidos", () => {
    const reference = buildStrategyStatus(
      snap({
        name: "Referencia",
        phases: [
          phase("warmup", "Calentamiento", "29/23 velas"),
          phase("bias", "Sesgo", "short (59315.20 vs 59418.93)"),
          phase("trigger", "Disparo", "sin cruce", "pending"),
        ],
      }),
    );

    const donchian = buildStrategyStatus(
      snap({
        name: "Donchian",
        phases: [
          phase("warmup", "Calentamiento", "80/55 velas"),
          phase("range", "Rango de apertura", "59,000.00 – 59,500.00"),
          phase("trigger", "Ruptura", "sin ruptura", "pending"),
        ],
      }),
    );

    expect(reference.steps.map((step) => [step.key, step.title, step.detail])).toEqual([
      ["warmup", "Calentamiento", "29/23 velas"],
      ["bias", "Sesgo", "short (59315.20 vs 59418.93)"],
      ["trigger", "Disparo", "sin cruce"],
    ]);
    expect(reference.steps.map((step) => step.tone)).toEqual(["done", "done", "waiting"]);

    expect(donchian.steps.map((step) => [step.key, step.title, step.detail])).toEqual([
      ["warmup", "Calentamiento", "80/55 velas"],
      ["range", "Rango de apertura", "59,000.00 – 59,500.00"],
      ["trigger", "Ruptura", "sin ruptura"],
    ]);

    // El sesgo es de la referencia; el rango, de Donchian. Si la tarjeta
    // volviera a buscar claves fijas, una de las dos listas perdería su fase.
    expect(donchian.steps.map((step) => step.key)).not.toContain("bias");
    expect(reference.steps.map((step) => step.key)).not.toContain("range");
  });

  it("un rechazo se cuenta como aviso, no como un paso inventado", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          phase("warmup", "Calentamiento", "29/23 velas"),
          phase("trigger", "Ruptura", "sin ruptura", "pending"),
        ],
        rejection: { code: "stop_too_wide", message: "stop de 3.2 ATR" },
      }),
    );

    expect(result.steps.map((step) => step.key)).toEqual(["warmup", "trigger"]);
    expect(result.notice).toBe(
      "La estrategia descartó una señal: El stop necesario es más ancho del máximo permitido.",
    );
    expect(result.badgeTone).toBe("warn");
  });
});
