export interface HistoryLoop {
  start(): void;
  stop(): void;
}

interface Options<T> {
  load: () => Promise<T>;
  onLoading: () => void;
  onSuccess: (value: T) => void;
  onError: (error: Error) => void;
  intervalMs?: number;
}

/**
 * Refresh history on a timer without stacking requests. A fetch slower than
 * the interval used to be cancelled by the next tick before it could paint,
 * which left the chart loading forever on a slow API.
 */
export function createHistoryLoop<T>({
  load,
  onLoading,
  onSuccess,
  onError,
  intervalMs = 5_000,
}: Options<T>): HistoryLoop {
  let stopped = false;
  let inFlight = false;
  let timer: number | null = null;

  const tick = async () => {
    if (stopped || inFlight) return;
    inFlight = true;
    onLoading();
    try {
      const value = await load();
      if (!stopped) onSuccess(value);
    } catch (cause) {
      if (!stopped) onError(cause instanceof Error ? cause : new Error(String(cause)));
    } finally {
      inFlight = false;
    }
  };

  return {
    start() {
      if (stopped) return;
      void tick();
      timer = window.setInterval(() => void tick(), intervalMs);
    },
    stop() {
      stopped = true;
      if (timer !== null) window.clearInterval(timer);
      timer = null;
    },
  };
}
