import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AnimatedNumber } from "../components/AnimatedNumber";

describe("animated numbers", () => {
  let frames = new Map<number, FrameRequestCallback>();
  let nextId = 1;

  const nextFrame = (time: number) => {
    const entry = [...frames.entries()][0];
    if (!entry) throw new Error("no frame was queued");
    frames.delete(entry[0]);
    entry[1](time);
  };

  beforeEach(() => {
    frames = new Map();
    nextId = 1;
    vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
      const id = nextId++;
      frames.set(id, callback);
      return id;
    });
    vi.stubGlobal("cancelAnimationFrame", (id: number) => {
      frames.delete(id);
    });
    vi.spyOn(performance, "now").mockReturnValue(0);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("keeps the shown value when a newer value arrives mid-animation", () => {
    const { rerender } = render(<AnimatedNumber value={100} />);
    rerender(<AnimatedNumber value={200} />);

    act(() => {
      nextFrame(260);
    });
    expect(screen.getByText("188")).toBeInTheDocument();

    rerender(<AnimatedNumber value={300} />);
    act(() => {
      // First frame of the new animation; it must start at 188, not at 100.
      nextFrame(16);
    });
    expect(Number(screen.getByText(/^\d+$/).textContent)).toBeGreaterThanOrEqual(188);
  });

  it("carries the exact amount for the tooltip, not the rounded frame", () => {
    render(<AnimatedNumber value={1234.56} title="1,234.56" />);
    expect(screen.getByText("1,235")).toHaveAttribute("title", "1,234.56");
  });

  it("a non-finite value is shown as missing data, not as NaN", () => {
    const { rerender } = render(<AnimatedNumber value={Number.NaN} />);
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.queryByText(/NaN/)).not.toBeInTheDocument();

    rerender(<AnimatedNumber value={Number.POSITIVE_INFINITY} />);
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.queryByText(/Infinity/)).not.toBeInTheDocument();
  });
});