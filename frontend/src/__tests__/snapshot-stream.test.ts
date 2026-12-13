import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { connectSnapshotStream } from "../api";

class FakeSocket {
  static made: FakeSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  clapped = false;

  constructor(public url: string) {
    FakeSocket.made.push(this);
  }

  close() {
    this.clapped = true;
    this.onclose?.();
  }

  succeed() {
    this.onopen?.();
  }

  error() {
    this.onerror?.();
  }
}

/** One tick of the stream, so the retry delay is deterministic. */
const jitter = () => vi.spyOn(Math, "random").mockReturnValue(0.5);

beforeEach(() => {
  FakeSocket.made = [];
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.useFakeTimers();
  jitter();
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function stream(timing?: { baseMs?: number; maxMs?: number }) {
  return connectSnapshotStream(() => undefined, () => undefined, timing);
}

describe("reconnecting the snapshot stream", () => {
  it("waits twice as long after each failed attempt", () => {
    const stop = stream();

    FakeSocket.made[0].close();
    vi.advanceTimersByTime(1_999);
    expect(FakeSocket.made).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(FakeSocket.made).toHaveLength(2);

    FakeSocket.made[1].close();
    vi.advanceTimersByTime(3_999);
    expect(FakeSocket.made).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(FakeSocket.made).toHaveLength(3);
    stop();
  });

  it("starts from the short wait again after a connection works", () => {
    const stop = stream();

    FakeSocket.made[0].close();
    vi.advanceTimersByTime(2_000);
    FakeSocket.made[1].succeed();
    FakeSocket.made[1].close();
    vi.advanceTimersByTime(2_000);

    expect(FakeSocket.made).toHaveLength(3);
    stop();
  });

  it("does not let a replaced socket close the new one", () => {
    const stop = stream();

    const first = FakeSocket.made[0];
    first.close();
    vi.advanceTimersByTime(2_000);
    const second = FakeSocket.made[1];

    first.error();

    expect(second.clapped).toBe(false);
    stop();
  });

  it("caps the wait instead of growing without a limit", () => {
    const stop = stream({ baseMs: 100, maxMs: 300 });

    FakeSocket.made[0].close();
    vi.advanceTimersByTime(100);
    FakeSocket.made[1].close();
    vi.advanceTimersByTime(200);
    FakeSocket.made[2].close();
    vi.advanceTimersByTime(300);

    expect(FakeSocket.made).toHaveLength(4);
    stop();
  });

  it("stops opening sockets after the caller unsubscribes", () => {
    const stop = stream();
    FakeSocket.made[0].close();
    stop();
    vi.advanceTimersByTime(60_000);

    expect(FakeSocket.made).toHaveLength(1);
  });
});
