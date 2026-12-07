import { useState } from "react";
import { api } from "../api";
import { useToast } from "../toast";

interface Props {
  action: "start" | "pause" | "stop" | "close" | "cancel" | "emergency";
  label: string;
}

const ENDPOINTS: Record<Props["action"], () => Promise<unknown>> = {
  start: () => api.bot("start"),
  pause: () => api.bot("pause"),
  stop: () => api.bot("stop"),
  close: () => api.closePosition(),
  cancel: () => api.cancelOrders(),
  emergency: () => api.emergency(true),
};

const SUCCESS: Record<Props["action"], string> = {
  start: "Engine resumed",
  pause: "Engine paused",
  stop: "Engine stopped",
  close: "Closed position",
  cancel: "Canceled orders",
  emergency: "Parada de emergencia activada",
};

export function DispatchButton({ action, label }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { push } = useToast();

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      const result = (await ENDPOINTS[action]()) as
        | { closed?: boolean; count?: number }
        | undefined;
      // The server says if there was something to close: announce “position closed”
      // when it responds `closed: false` it is inventing the operation.
      if (action === "close" && result?.closed === false) {
        push({
          title: "There was no open position",
          detail: "Nothing was closed: the position was already closed.",
          tone: "warn",
        });
        return;
      }
      if (action === "cancel" && result?.count === 0) {
        push({
          title: "There were no pending orders",
          detail: "Nothing was cancelled: the queue was already empty.",
          tone: "warn",
        });
        return;
      }
      if (action === "cancel" && result?.count) {
        push({
          title: SUCCESS[action],
          detail: `${result.count} ${result.count === 1 ? "pending order" : "orders pendientes"}.`,
          tone: "good",
        });
        return;
      }
      push({ title: SUCCESS[action], tone: action === "emergency" ? "warn" : "good" });
    } catch (cause) {
      const message = (cause as Error).message;
      setError(message);
      push({ title: `${label}: no se pudo`, detail: message, tone: "bad" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="dispatch">
      <button
        type="button"
        className={`btn btn-${action}`}
        onClick={run}
        disabled={busy}
        data-action={action}
      >
        {busy ? "…" : label}
      </button>
      {error ? <span className="tone-bad small">{error}</span> : null}
    </span>
  );
}