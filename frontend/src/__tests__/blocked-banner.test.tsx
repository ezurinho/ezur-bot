import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

vi.mock("../api", () => ({
  api: { events: () => Promise.resolve([]) },
}));

import { BlockedBanner } from "../components/BlockedBanner";

function snapshot(blocked: boolean, reason: string | null): SnapshotData {
  return {
    risk: {
      equity: 25000,
      open_risk: 55,
      daily_pnl: 0,
      daily_trades: 2,
      blocked,
      block_reason: reason,
      block_count: blocked ? 1 : 0,
      limits: { loss_streak_cooldown_min: 45 },
    },
    position: blocked ? { symbol: "BTC" } : null,
  } as unknown as SnapshotData;
}

describe("aviso de por qué no opera", () => {
  it("tener una posición abierta no se pinta como bloqueo de riesgo", () => {
    render(<BlockedBanner snapshot={snapshot(true, "position_open")} />);
    expect(screen.getByText("Sin entradas nuevas por ahora")).toBeInTheDocument();
    expect(screen.queryByText("Bloqueo de riesgo activo")).not.toBeInTheDocument();
    expect(screen.getByText(/operación abierta se cierre/)).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("un freno de verdad sí se anuncia como bloqueo de riesgo", () => {
    render(<BlockedBanner snapshot={snapshot(true, "daily_loss_limit")} />);
    expect(screen.getByText("Bloqueo de riesgo activo")).toBeInTheDocument();
    expect(document.querySelector('[data-why="blocked"]')).not.toBeNull();
  });

  it("la cuenta de rechazos de 24 h se lee en el aviso", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_window = 3;
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText("rejections 24h: 3")).toBeInTheDocument();
  });

  it("la ultima puerta que rechazo se lee en el aviso", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      { ts: "2026-01-15T10:00:00Z", code: "cooldown_active", explain: "cooldown" },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText(/last rejection: cooldown_active/)).toBeInTheDocument();
    expect(
      document.querySelector('[data-rejection-last="cooldown_active"]'),
    ).not.toBeNull();
  });

  it("la edad del ultimo rechazo se lee en minutos", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      {
        ts: new Date(Date.now() - 3 * 60_000).toISOString(),
        code: "cooldown_active",
        explain: "cooldown",
      },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(
      screen.getByText("last rejection: cooldown_active (3m)"),
    ).toBeInTheDocument();
  });

  it("la edad del ultimo rechazo se lee en horas", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      {
        ts: new Date(Date.now() - 2 * 3_600_000).toISOString(),
        code: "cooldown_active",
        explain: "cooldown",
      },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(
      screen.getByText("last rejection: cooldown_active (2h)"),
    ).toBeInTheDocument();
  });

  it("la edad del ultimo rechazo se lee en dias", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      {
        ts: new Date(Date.now() - 3 * 86_400_000).toISOString(),
        code: "cooldown_active",
        explain: "cooldown",
      },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(
      screen.getByText("last rejection: cooldown_active (3d)"),
    ).toBeInTheDocument();
  });

  it("una marca rota muestra la puerta sin edad", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [
      { ts: "no es una fecha", code: "cooldown_active", explain: "cooldown" },
    ];
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText("last rejection: cooldown_active")).toBeInTheDocument();
    expect(screen.queryByText(/cooldown_active \(/)).not.toBeInTheDocument();
  });

  it("sin rechazos guardados no inventa una puerta", () => {
    const snap = snapshot(true, "daily_loss_limit");
    snap.risk.rejection_recent = [];
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.queryByText(/last rejection:/)).not.toBeInTheDocument();
  });

  it("una orden antigua cancelada no se pinta como alarma de riesgo", () => {
    render(<BlockedBanner snapshot={snapshot(true, "stale_order")} />);
    expect(screen.getByText("Sin entradas nuevas por ahora")).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("una señal vencida tampoco se pinta como alarma de riesgo", () => {
    render(<BlockedBanner snapshot={snapshot(true, "stale_signal")} />);
    expect(screen.getByText("Sin entradas nuevas por ahora")).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("un rechazo por notional mínimo es una retención, no una alarma", () => {
    render(<BlockedBanner snapshot={snapshot(true, "below_min_notional")} />);
    expect(screen.getByText("Sin entradas nuevas por ahora")).toBeInTheDocument();
    expect(document.querySelector('[data-why="hold"]')).not.toBeNull();
  });

  it("la guarda de ventaja enseña esperanza y coste, no solo el motivo", () => {
    const snap = snapshot(true, "edge_below_cost");
    snap.risk.edge = {
      expectancy_r: 0.03,
      cost_r: 0.049,
      timeframe: "15m",
      scope: "fuera de muestra",
      passes: false,
      reason: null,
      detail: "la esperanza medida no supera el coste por operación",
    };
    render(<BlockedBanner snapshot={snap} />);
    expect(screen.getByText("Bloqueo de riesgo activo")).toBeInTheDocument();
    expect(screen.getByText(/0\.030 R/)).toBeInTheDocument();
    expect(screen.getByText(/0\.049 R/)).toBeInTheDocument();
    expect(document.querySelector('[data-edge="blocked"]')).not.toBeNull();
  });

  it("sin bloqueo dice que puede operar", () => {
    render(<BlockedBanner snapshot={snapshot(false, null)} />);
    expect(screen.getByText("Puede operar.")).toBeInTheDocument();
  });
});
