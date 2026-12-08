/**
 * The chart follows the newest candle until the operator changes the window.
 * A click inspects a candle, so it must not count; a drag or a wheel zoom does.
 */
export interface FollowController {
  follow: boolean;
  attach(host: HTMLElement): () => void;
  reset(): void;
}

export type RangeAction = "fit" | "keep" | "none";

/** What the chart should do to the visible window after new candles arrive. */
export function resolveRange(
  follow: boolean,
  previousRange: { from: number; to: number } | null,
  previousCount: number,
): RangeAction {
  if (follow || previousCount === 0) return "fit";
  return previousRange ? "keep" : "none";
}

export function createFollowController(threshold = 3): FollowController {
  let downX = 0;
  let downY = 0;
  let pressed = false;

  const controller: FollowController = {
    follow: true,
    attach(host: HTMLElement) {
      const onPointerDown = (event: MouseEvent) => {
        downX = event.clientX;
        downY = event.clientY;
        pressed = true;
      };
      const onPointerMove = (event: MouseEvent) => {
        if (!pressed) return;
        if (
          Math.abs(event.clientX - downX) > threshold ||
          Math.abs(event.clientY - downY) > threshold
        ) {
          controller.follow = false;
          pressed = false;
        }
      };
      const onPointerUp = () => {
        pressed = false;
      };
      const onWheel = () => {
        controller.follow = false;
      };

      host.addEventListener("pointerdown", onPointerDown);
      window.addEventListener("pointermove", onPointerMove);
      window.addEventListener("pointerup", onPointerUp);
      window.addEventListener("pointercancel", onPointerUp);
      host.addEventListener("wheel", onWheel, { passive: true });

      return () => {
        host.removeEventListener("pointerdown", onPointerDown);
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("pointerup", onPointerUp);
        window.removeEventListener("pointercancel", onPointerUp);
        host.removeEventListener("wheel", onWheel);
      };
    },
    reset() {
      controller.follow = true;
      pressed = false;
    },
  };

  return controller;
}
