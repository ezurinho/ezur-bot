import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";

export type ToastTone = "info" | "good" | "bad" | "warn";

export interface ToastAction {
  label: string;
  run: () => void;
}

export interface ToastInput {
  title: string;
  detail?: string;
  tone?: ToastTone;
  /** Milliseconds on screen. 0 keeps it until dismissed. */
  ttl?: number;
  /** One button that answers the notice, e.g. "open History". */
  action?: ToastAction;
}

interface Toast extends ToastInput {
  id: number;
}

interface ToastContextValue {
  push: (toast: ToastInput) => number;
  dismiss: (id: number) => void;
  toasts: Toast[];
}

const ToastContext = createContext<ToastContextValue | null>(null);

const DEFAULT_TTL = 4200;

/**
 * One notice with its own timer. Hovering or focusing it pauses the countdown
 * so a notice with a button never disappears under the pointer; leaving it
 * resumes with the time that was left.
 */
function ToastItem({ toast, onDismiss }: { toast: Toast; onDismiss: (id: number) => void }) {
  const [paused, setPaused] = useState(false);
  const remaining = useRef(toast.ttl ?? 0);
  const startedAt = useRef(0);
  const ttl = toast.ttl ?? 0;

  useEffect(() => {
    if (ttl <= 0 || paused) return;
    startedAt.current = Date.now();
    const timer = window.setTimeout(() => onDismiss(toast.id), remaining.current);
    return () => {
      window.clearTimeout(timer);
      remaining.current = Math.max(0, remaining.current - (Date.now() - startedAt.current));
    };
  }, [paused, toast.id, ttl, onDismiss]);

  return (
    <div
      className={`toast toast-${toast.tone ?? "info"}`}
      role="status"
      data-toast
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <div className="toast-body">
        <strong>{toast.title}</strong>
        {toast.detail ? <span>{toast.detail}</span> : null}
        {toast.action ? (
          <button
            type="button"
            className="toast-action"
            data-toast-action
            onClick={() => {
              toast.action?.run();
              onDismiss(toast.id);
            }}
          >
            {toast.action.label}
          </button>
        ) : null}
      </div>
      <button
        type="button"
        className="toast-close"
        onClick={() => onDismiss(toast.id)}
        aria-label="Close notice"
      >
        ×
      </button>
      {ttl > 0 ? (
        <span
          className="toast-timer"
          style={{ animationDuration: `${ttl}ms`, animationPlayState: paused ? "paused" : "running" }}
          aria-hidden="true"
        />
      ) : null}
    </div>
  );
}

/**
 * Feedback where the eye is, not where the button is.
 *
 * Every control used to report success by doing nothing and failure by growing
 * the button row. A toast says what happened, disappears on its own, and never
 * steals focus (`role="status"`, not `alert`).
 */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const push = useCallback((input: ToastInput) => {
    const id = nextId.current++;
    const toast: Toast = { tone: "info", ttl: DEFAULT_TTL, ...input, id };
    setToasts((current) => [...current.slice(-3), toast]);
    return id;
  }, []);

  const value = useMemo<ToastContextValue>(() => ({ push, dismiss, toasts }), [push, dismiss, toasts]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="toast-stack" aria-live="polite" aria-atomic="false">
        {toasts.map((toast) => (
          <ToastItem key={toast.id} toast={toast} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) throw new Error("useToast must be used inside ToastProvider");
  return context;
}
