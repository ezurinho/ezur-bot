import { afterEach, describe, expect, it, vi } from "vitest";
import { createHistoryLoop } from "../chart/history";

describe("chart history refresh", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("does not start a second request while the first is still pending", async () => {
    vi.useFakeTimers();
    let finish: (value: { candles: number[] }) => void = () => {};
    const load = vi.fn(
      () =>
        new Promise<{ candles: number[] }>((resolve) => {
          finish = resolve;
        }),
    );
    const onSuccess = vi.fn();
    const onError = vi.fn();
    const loop = createHistoryLoop({
      load,
      onLoading: vi.fn(),
      onSuccess,
      onError,
    });

    loop.start();
    expect(load).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(15_000);
    expect(load).toHaveBeenCalledTimes(1);

    finish({ candles: [1, 2] });
    await vi.advanceTimersByTimeAsync(0);
    expect(onSuccess).toHaveBeenCalledWith({ candles: [1, 2] });

    await vi.advanceTimersByTimeAsync(5_000);
    expect(load).toHaveBeenCalledTimes(2);
    loop.stop();
  });

  it("reports a failed fetch and retries on the next interval", async () => {
    vi.useFakeTimers();
    const load = vi
      .fn<() => Promise<{ candles: number[] }>>()
      .mockRejectedValueOnce(new Error("feed offline"))
      .mockResolvedValueOnce({ candles: [3] });
    const onSuccess = vi.fn();
    const onError = vi.fn();
    const loop = createHistoryLoop({
      load,
      onLoading: vi.fn(),
      onSuccess,
      onError,
    });

    loop.start();
    await vi.advanceTimersByTimeAsync(0);
    expect(onError).toHaveBeenCalledWith(expect.objectContaining({ message: "feed offline" }));
    expect(onSuccess).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(5_000);
    expect(load).toHaveBeenCalledTimes(2);
    expect(onSuccess).toHaveBeenCalledWith({ candles: [3] });
    loop.stop();
  });
});
