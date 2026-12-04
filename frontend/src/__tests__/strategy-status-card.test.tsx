import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { StrategyStatusCard } from "../components/StrategyStatusCard";
import type { SnapshotData } from "../types";

describe("StrategyStatusCard", () => {
  it("muestra validación, tono de métrica y una sola hora de evaluación", () => {
    const snapshot = {
      status: "running",
      strategy: {
        id: "reference",
        name: "Referencia",
        version: "0.1.0",
        timeframe: "15m",
        state: "scanning",
        state_label: "Buscando",
        phases: [
          {
            key: "warmup",
            label: "Calentamiento",
            status: "done",
            ts: "2026-11-28T15:00:00Z",
            detail: "29/23 velas",
          },
          {
            key: "trigger",
            label: "Disparo",
            status: "pending",
            ts: "2026-11-28T15:00:00Z",
            detail: "sin cruce",
            missing: "cruce SMA9/SMA21",
            since: "2026-11-28T15:00:00Z",
            age_bars: 34,
            changes: 2,
            history: [
              { status: "done", ts: "2026-11-28T06:30:00Z" },
              { status: "active", ts: "2026-11-28T14:00:00Z" },
              { status: "pending", ts: "2026-11-28T15:00:00Z" },
            ],
          },
        ],
        metrics: {
          spread: {
            label: "Separación",
            value: -103.73,
            format: "price",
            unit: "$",
            tone: "bad",
            group: null,
          },
        },
        signal: null,
        rejection: null,
      },
      promotion: { required: true, passed: false, size_factor: 0.25 },
    } as unknown as SnapshotData;

    const { container } = render(<StrategyStatusCard snapshot={snapshot} showMetrics />);
    const card = container.querySelector<HTMLElement>("[data-strategy-status]")!;

    expect(card.className).toContain("is-neutral");
    expect(card.querySelector(".strategy-status-head .strategy-status-badge")?.className).toContain(
      "is-neutral",
    );

    const validation = screen.getByRole("link", { name: /Promoción rechazada/ });
    expect(validation.getAttribute("href")).toBe("#promotion");
    expect(validation.textContent).toContain("Promoción rechazada · riesgo ×0.25");

    const metric = card.querySelector('[data-metric="spread"] b');
    expect(metric?.className).toContain("tone-bad");

    const missing = card.querySelector("[data-strategy-missing]");
    expect(missing?.textContent).toContain("Falta: cruce SMA9/SMA21");
    expect(card.querySelectorAll("[data-strategy-missing]")).toHaveLength(1);

    const age = card.querySelector("[data-strategy-age]");
    expect(age?.textContent).toContain("34 velas en espera");
    expect(age?.textContent).toContain("2 cambios");

    const history = card.querySelector("[data-strategy-history]");
    expect(history?.textContent).toContain("historial: cumplido → en curso → en espera");

    const times = card.querySelectorAll("time");
    expect(times).toHaveLength(1);
    expect(times[0].textContent).toBe("15:00 UTC");
    expect(times[0].getAttribute("datetime")).toBe("2026-11-28T15:00:00Z");
    expect(card.textContent).toContain("evaluado 15:00 UTC");

    // La tarjeta no reabre la traza: solo fases, métricas y la puerta.
    expect(card.textContent).not.toContain("Sesión");
    expect(card.textContent).not.toContain("Datos");
    expect(card.textContent).not.toContain("Riesgo");
  });
});
