import { describe, expect, it } from "vitest";

import { buildStrategyStatus } from "../strategyStatus";
import type { Phase, SnapshotData, StrategyBlock } from "../types";

/**
 * La tarjeta lee `status` y `strategy`, y opcionalmente `promotion` y
 * `risk.edge` para el chip de validación. No lee sesión, feed, posición ni
 * órdenes: el fixture parcial lo deja explícito.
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
    expect(reference.badgeTone).toBe("neutral");
    expect(reference.steps[0].ageBars).toBeNull();
    expect(reference.steps[0].changes).toBe(0);
    expect(reference.steps[0].history).toEqual([]);

    expect(donchian.steps.map((step) => [step.key, step.title, step.detail])).toEqual([
      ["warmup", "Calentamiento", "80/55 velas"],
      ["range", "Rango de apertura", "59,000.00 – 59,500.00"],
      ["trigger", "Ruptura", "sin ruptura"],
    ]);

    // El sesgo es de la referencia; el rango, de Donchian. Si la tarjeta
    // volviera a buscar claves fijas, una de las dos listas perdería su fase.
    expect(donchian.steps.map((step) => step.key)).not.toContain("bias");
    expect(reference.steps.map((step) => step.key)).not.toContain("range");

    // Una sola evaluación, la de la última fase; no se repite por fila.
    expect(reference.evaluated).toBe("15:00 UTC");
    expect(reference.evaluatedIso).toBe("2026-11-28T15:00:00Z");
    expect(reference.validation).toBeNull();
  });

  it("con una posición abierta el badge dice En posición y no En espera", () => {
    const result = buildStrategyStatus(
      snap({ state: "in_position", state_label: "En posición", phases: [] }),
    );

    expect(result.badge).toBe("En posición");
    expect(result.badgeTone).toBe("good");
  });

  it("expone el faltante que publica la estrategia, sin inventarlo", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          phase("trigger", "Disparo", "sin cruce", "pending", {
            missing: "cruce SMA9/SMA21",
          }),
          phase("bias", "Sesgo", "flat", "done"),
        ],
      }),
    );

    expect(result.steps[0].missing).toBe("cruce SMA9/SMA21");
    expect(result.steps[1].missing).toBeNull();
  });

  it("toma la hora de la fase más reciente", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          { ...phase("warmup", "Calentamiento", "29/23 velas"), ts: "2026-11-28T14:00:00Z" },
          { ...phase("trigger", "Disparo", "sin cruce", "pending"), ts: "2026-11-28T15:30:00Z" },
        ],
      }),
    );

    expect(result.evaluated).toBe("15:30 UTC");
    expect(result.evaluatedIso).toBe("2026-11-28T15:30:00Z");
  });

  it("lee la edad y el historial del backend, sin calcularlos", () => {
    const result = buildStrategyStatus(
      snap({
        phases: [
          phase("trigger", "Disparo", "sin cruce", "pending", {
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

  it("el badge sigue las fases y el estado, no solo el motor", () => {
    const failed = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "sin entrada", "failed")] }),
    );
    expect(failed.badgeTone).toBe("warn");

    const done = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "lista", "done")] }),
    );
    expect(done.badgeTone).toBe("good");

    const paused = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "sin entrada", "pending")] }, "paused"),
    );
    expect(paused.badgeTone).toBe("warn");

    const error = buildStrategyStatus(
      snap({ phases: [phase("trigger", "Disparo", "sin entrada", "pending")] }, "error"),
    );
    expect(error.badgeTone).toBe("bad");
  });

  it("el chip de validación sale de promotion y edge, sin agregar pasos", () => {
    const rejected = buildStrategyStatus(
      snap(
        { phases: [phase("trigger", "Disparo", "sin cruce", "pending")] },
        "running",
        { promotion: { required: true, passed: false, size_factor: 0.25 } },
      ),
    );

    expect(rejected.validation).toEqual({
      tone: "warn",
      text: "Promoción rechazada · riesgo ×0.25",
      href: "#promotion",
    });
    expect(rejected.steps.map((step) => step.key)).toEqual(["trigger"]);

    const edge = buildStrategyStatus(
      snap(
        { phases: [phase("trigger", "Disparo", "sin cruce", "pending")] },
        "running",
        { risk: { edge: { passes: false } } },
      ),
    );

    expect(edge.validation).toEqual({
      tone: "warn",
      text: "Edge por debajo del coste",
      href: null,
    });
  });
});
