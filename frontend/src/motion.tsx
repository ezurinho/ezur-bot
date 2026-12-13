import { useEffect, useRef, useState } from "react";

/** Motion is a preference, not a decoration: honour the OS switch. */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(() => {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  });

  useEffect(() => {
    if (!window.matchMedia) return;
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const listener = (event: MediaQueryListEvent) => setReduced(event.matches);
    query.addEventListener("change", listener);
    return () => query.removeEventListener("change", listener);
  }, []);

  return reduced;
}

const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);

/**
 * Animate a number from its previous value to the new one.
 *
 * Money that jumps is money you cannot read. A 500 ms ease means the eye follows
 * the change instead of re-reading the whole cell, and `tabular-nums` keeps the
 * digits from shifting width while it runs.
 */
export function useCountUp(value: number, durationMs = 520): number {
  const reduced = usePrefersReducedMotion();
  const [display, setDisplay] = useState(value);
  // What is on screen right now, not the last value an animation finished on.
  // A snapshot can arrive mid-animation; restarting from the old target made
  // the number jump backwards before moving forward again.
  const displayRef = useRef(value);
  const frameRef = useRef(0);

  useEffect(() => {
    if (reduced || !Number.isFinite(value)) {
      displayRef.current = value;
      setDisplay(value);
      return;
    }
    const from = displayRef.current;
    if (from === value) {
      setDisplay(value);
      return;
    }
    const start = performance.now();
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / durationMs);
      const next = progress < 1 ? from + (value - from) * easeOut(progress) : value;
      displayRef.current = next;
      setDisplay(next);
      if (progress < 1) {
        frameRef.current = requestAnimationFrame(step);
      }
    };
    frameRef.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frameRef.current);
  }, [value, durationMs, reduced]);

  return display;
}

/** Keeps the previous render's value: the flash needs to know it changed. */
export function usePrevious<T>(value: T): T | undefined {
  const ref = useRef<T | undefined>(undefined);
  useEffect(() => {
    ref.current = value;
  }, [value]);
  return ref.current;
}
