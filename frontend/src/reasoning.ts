/**
 * The engine's reasoning, explained step by step.
 *
 * There is no model behind it: each sentence comes from a field in the snapshot
 * (`strategy.state`, `risk.block_reason`, `signal`, `rejection`…) and of the
 * Codes already translated in `reasons.ts`. That's an advantage, not a shortcoming:
 * it can be audited step by step and never says anything that the data doesn't say. For
 * The card bears the “deterministic” stamp.
 *
 * What the card does add compared to the console is order: the decision
 * first, the why later, and explicitly state what the engine **did not** do.
 */

import { plainReason } from "./reasons";
import { phaseLabel, qualityLabel, sideLabel } from "./utils";
import type { SnapshotData } from "./types";

export type StepStatus = "pass" | "fail" | "warn" | "idle";

export interface ReasoningStep {
  key: string;
  label: string;
  status: StepStatus;
  detail: string;
}

export interface Conviction {
  label: "high" | "medium" | "low";
  /** 0..1 as published by the strategy; never invented. */
  value: number;
}

export interface Reasoning {
  tone: "good" | "warn" | "bad" | "neutral";
  /** Two or three words: the status of the decision. */
  headline: string;
  /** A sentence with the main reason. */
  verdict: string;
  conviction: Conviction | null;
  steps: ReasoningStep[];
  /** What the engine decided not to do, if recorded. */
  veto: string | null;
}

const STRATEGY_STATES: Record<string, StepStatus> = {
  disabled: "fail",
  warmup: "warn",
  scanning: "pass",
  armed: "pass",
  in_position: "pass",
  starting: "warn",
};

function band(value: number | null): Conviction | null {
  if (value === null || Number.isNaN(value)) return null;
  const label = value >= 0.7 ? "high" : value >= 0.45 ? "medium" : "low";
  return { label, value };
}

function money(value: number): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function seconds(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) return "no data";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  const s = Math.round(ms / 1000);
  if (s < 90) return `${s} s`;
  return `${Math.round(s / 60)} min`;
}

/**
 * `context.lossStreakCooldownMin` comes from `risk.limits`, just like in the rest
 * from the UI: the same phrase for the same code on all screens.
 */
export function buildReasoning(snapshot: SnapshotData): Reasoning {
  const { strategy, risk, position, orders, session, data, status } = snapshot;
  const context = { lossStreakCooldownMin: risk.limits?.loss_streak_cooldown_min ?? 0 };
  const signal = strategy.signal;

  const maxTrades = risk.limits?.max_trades_per_day ?? 0;
  const maxLossPct = risk.limits?.max_daily_loss_pct ?? 0;
  // The wall comes from the server because the engine applies it to the capital.
  // initial; calculating it here based on the equity of the day would give another number and the
  // The same screen would show two different limits. The local calculation is the backup.
  const initialCapital = risk.limits?.initial_capital ?? null;
  const budget =
    risk.limits?.daily_loss_limit ??
    (initialCapital !== null && maxLossPct > 0 ? (initialCapital * maxLossPct) / 100 : null);

  const steps: ReasoningStep[] = [
    {
      key: "data",
      label: "Data",
      // A stopped engine has no feed: that's not a data failure, it's the
      // status requested by the operator. Red is reserved for the live engine
      // that was left without a market.
      status:
        status === "stopped" && data.bars_available === 0
          ? "idle"
          : data.quality === "ok" && data.bars_available > 0
            ? "pass"
            : data.bars_available > 0
              ? "warn"
              : "fail",
      detail:
        data.bars_available > 0
          ? `${data.provider} · ${data.bars_available} candles · last one ${seconds(data.staleness_ms)} · quality ${qualityLabel(data.quality)}`
          : status === "stopped"
            ? `${data.provider} · Engine stopped: no live feed`
            : `${data.provider} · No candlesticks: There is no market to evaluate.`,
    },
    {
      key: "session",
      label: "Session",
      status: session.is_open ? "pass" : "fail",
      detail: `${session.label || "No Session"} · phase ${phaseLabel(session.phase)}${session.is_open ? "" : "· market closed"}`,
    },
    {
      key: "strategy",
      label: "Strategy",
      status: STRATEGY_STATES[strategy.state] ?? "idle",
      detail: `${strategy.name || strategy.id} · ${strategy.state_label || strategy.state}`,
    },
    {
      key: "signal",
      label: "Signal",
      status: signal ? "pass" : strategy.rejection ? "fail" : "idle",
      detail: signal
        ? `${sideLabel(signal.side)} · ${signal.reason ?? "rule met"} · stop ${money(signal.stop_price)}${signal.target_price !== null ? ` · target ${money(signal.target_price)}` : ""}`
        : strategy.rejection
          ? `${strategy.rejection.code}: ${strategy.rejection.message ?? "rejected"}`
          : "no entry rule is met for this candle",
    },
    {
      key: "risk",
      label: "Risk",
      status: risk.blocked ? "fail" : "pass",
      // Only measures: the reason in words goes in the verdict, once. If the
      // veto arises from a rule that does not appear in this row (open position,
      // cooldown…), a warning is given: an ✗ next to healthy numbers is read as a failure.
      detail:
        `${risk.daily_trades}${maxTrades ? `/${maxTrades}` : ""} trades today · daily loss ${money(Math.min(0, risk.daily_pnl))} ${budget === null ? "· limit without data" : `of ${money(budget)}`}` +
        (risk.blocked &&
        risk.block_reason !== "max_trades_reached" &&
        risk.block_reason !== "daily_loss_limit"
          ? " · The veto comes from another risk rule"
          : ""),
    },
    {
      key: "execution",
      label: "Execution",
      status: position || orders.length ? "pass" : "idle",
      detail: position
        ? `${sideLabel(position.side)} opened on ${position.symbol} · ${position.units} u · risk ${money(risk.open_risk)}`
        : orders.length
          ? `${orders.length} ${orders.length === 1 ? "order" : "orders"} in progress`
          : "nothing in progress",
    },
  ];

  // With the block active, the count is already given by the dated notice above;
  // Here, it only contributes when the block is no longer there and the history of the day remains.
  const veto =
    !risk.blocked && risk.block_count > 0
      ? `Turned down ${risk.block_count} ${risk.block_count === 1 ? "cue" : "signals"} today due to risk.`
      : null;

  const base = { conviction: band(signal?.strength ?? null), steps, veto };

  if (status !== "running") {
    const paused = status === "paused";
    return {
      ...base,
      tone: status === "error" ? "bad" : "neutral",
      headline: status === "error" ? "Unsuccessful" : paused ? "Is paused" : "Parado",
      verdict: paused
        ? "Paused: It does not monitor the market until it resumes, so no signals are evaluated."
        : "It does not evaluate the market while it is not running: any signal that arrives now is discarded without being executed.",
    };
  }

  if (strategy.state === "disabled") {
    return {
      ...base,
      tone: "warn",
      headline: "No Strategy",
      verdict:
        "The engine is alive, but it has no rule to apply: there is no strategy loaded, so there can be no signal.",
    };
  }

  if (risk.blocked) {
    // A lock does not close the open position: if there is one, it is said, or the
    // The operator would believe that nothing remains to be managed.
    const managing = position
      ? ` The ${sideLabel(position.side)} opened on ${position.symbol} It is still being managed with its stop.`
      : "";
    return {
      ...base,
      tone: "warn",
      headline: "Blocked",
      verdict: plainReason(risk.block_reason, context) + managing,
    };
  }

  if (position) {
    return {
      ...base,
      tone: "good",
      headline: "In position",
      verdict: `Active decision: managing the ${sideLabel(position.side)} opened on ${position.symbol}. Entry ${money(position.entry_price)}, stop ${money(position.stop_price)}${position.target_price !== null ? `, target ${money(position.target_price)}` : ""}.`,
    };
  }

  if (orders.length > 0) {
    return {
      ...base,
      tone: "neutral",
      headline: "Order in progress",
      verdict: `${orders.length === 1 ? "One Order" : `${orders.length} orders`} in progress: another one will not open until it is executed or canceled.`,
    };
  }

  if (signal) {
    return {
      ...base,
      tone: "good",
      headline: "Signal",
      verdict: `${signal.reason ?? "Rule met"}: ${sideLabel(signal.side)} with a stop at ${money(signal.stop_price)}${signal.target_price !== null ? ` and target ${money(signal.target_price)}` : ""}.`,
    };
  }

  if (strategy.rejection) {
    return {
      ...base,
      tone: "warn",
      headline: "Rechazada",
      verdict: `${strategy.rejection.code}: ${strategy.rejection.message ?? "The strategy discarded the signal."}`,
    };
  }

  return {
    ...base,
    tone: "neutral",
    headline: "Vigilando",
    verdict: "No entry rule is being met right now. Doing nothing is also a decision: waiting is the job.",
  };
}