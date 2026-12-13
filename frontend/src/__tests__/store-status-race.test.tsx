import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const state = vi.hoisted(() => ({
  resolveStatus: null as null | ((message: unknown) => void),
  pushStream: null as null | ((data: unknown) => void),
}));

vi.mock("../api", () => ({
  api: {
    status: () =>
      new Promise((resolve) => {
        state.resolveStatus = resolve;
      }),
  },
  connectSnapshotStream: (
    onSnapshot: (data: unknown) => void,
    onState: (state: string) => void,
  ) => {
    state.pushStream = onSnapshot;
    onState("open");
    return () => undefined;
  },
}));

import { StoreProvider, useStore } from "../store";

function snapshot(dailyPnl: number): SnapshotData {
  return { risk: { daily_pnl: dailyPnl } } as unknown as SnapshotData;
}

function Probe() {
  const { snapshot: current } = useStore();
  return <span data-testid="pnl">{current ? current.risk.daily_pnl : "none"}</span>;
}

beforeEach(() => {
  state.resolveStatus = null;
  state.pushStream = null;
});

describe("first load of the store", () => {
  it("keeps a socket snapshot when the HTTP status replies later", async () => {
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    );

    act(() => state.pushStream?.(snapshot(5)));
    expect(screen.getByTestId("pnl")).toHaveTextContent("5");

    await act(async () => {
      state.resolveStatus?.({ data: snapshot(1) });
      await Promise.resolve();
    });

    expect(screen.getByTestId("pnl")).toHaveTextContent("5");
  });

  it("uses the HTTP status when no snapshot has arrived yet", async () => {
    render(
      <StoreProvider>
        <Probe />
      </StoreProvider>,
    );
    expect(screen.getByTestId("pnl")).toHaveTextContent("none");

    await act(async () => {
      state.resolveStatus?.({ data: snapshot(2) });
      await Promise.resolve();
    });
    expect(screen.getByTestId("pnl")).toHaveTextContent("2");

    act(() => state.pushStream?.(snapshot(3)));
    expect(screen.getByTestId("pnl")).toHaveTextContent("3");
  });
});
