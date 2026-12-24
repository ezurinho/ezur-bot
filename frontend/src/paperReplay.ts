import { timeframeMinutes } from "./idle";
import type { PaperGoalInfo, PaperReplayInfo, SnapshotData } from "./types";

function signedMoney(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  const sign = safe < 0 ? "-" : "+";
  return `${sign}$${Math.abs(safe).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function plainMoney(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  return `$${Math.abs(safe).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

/** One line with the replay result and whether it clears the paper test. */
export function paperReplayLine(replay: PaperReplayInfo): string {
  const trades = replay.trades ?? 0;
  const pf = (replay.profit_factor ?? 0).toFixed(2);
  const win = Math.round((replay.win_rate ?? 0) * 100);
  const net = signedMoney(replay.net ?? 0);
  const goal = replay.goal;
  const tail = goal?.reached
    ? `It clears the ${goal.target_trades}-trade test.`
    : goal
      ? `${goal.trades_to_go} ${goal.trades_to_go === 1 ? "trade" : "trades"} short of the test.`
      : "";
  return `${trades} trades, profit factor ${pf}, win rate ${win}%, net ${net}. ${tail}`.trim();
}

/** The replay window as two plain dates. */
export function paperReplayWindow(replay: PaperReplayInfo): string {
  const start = replay.window?.start?.slice(0, 10) ?? "";
  const end = replay.window?.end?.slice(0, 10) ?? "";
  if (!start || !end) return "";
  return `${start} to ${end}`;
}

/** Short chip for the replay goal: clears the test or how many trades are left. */
export function paperReplayChip(replay: PaperReplayInfo): { tone: "ok" | "wait"; label: string } {
  const goal = replay.goal;
  if (goal?.reached) return { tone: "ok", label: "clears the test" };
  const toGo = goal?.trades_to_go ?? 0;
  return { tone: "wait", label: `${toGo} ${toGo === 1 ? "trade" : "trades"} to go` };
}

/** The forward test (the gate) next to the replay (in-sample). */
export function paperReplayCompare(
  replay: PaperReplayInfo,
  forward: PaperGoalInfo | null | undefined,
): string {
  const target = replay.goal?.target_trades ?? forward?.target_trades ?? 40;
  const targetPf = replay.goal?.target_pf ?? forward?.target_pf ?? 1.335;
  const replayTrades = replay.trades ?? 0;
  const replayPf = (replay.profit_factor ?? 0).toFixed(2);
  const replayPart = `Replay (in-sample): ${replayTrades} trades, profit factor ${replayPf} against the ${targetPf} bar.`;
  if (!forward) return `The forward test is the gate. ${replayPart}`;
  const forwardPf = forward.profit_factor != null ? forward.profit_factor.toFixed(2) : "—";
  return `Forward test (the gate): ${forward.trades} of ${target} trades, profit factor ${forwardPf}. ${replayPart}`;
}

/** The replay costs and coins in one short line. */
export function paperReplayCosts(replay: PaperReplayInfo): string {
  const parts: string[] = [];
  if (replay.max_drawdown_pct != null) parts.push(`Max drawdown ${replay.max_drawdown_pct.toFixed(1)}%`);
  if (replay.fees != null) parts.push(`Fees ${plainMoney(replay.fees)}`);
  if (replay.funding != null) parts.push(`Funding ${signedMoney(replay.funding)}`);
  const coins = (replay.symbols ?? []).join(", ");
  if (coins) parts.push(`Coins ${coins}`);
  return parts.join(" · ");
}

/** What the risk mode means for the paper test. */
export function paperReplayAutoNote(
  mode: "auto" | "manual" | null,
): { tone: "warn" | "ok"; line: string } | null {
  if (mode === "auto") {
    return {
      tone: "warn",
      line: "Full auto is on: it changes the rules and risk, so the paper test no longer matches the tested rules. Turn Full auto off to run the tested rules.",
    };
  }
  if (mode === "manual") {
    return { tone: "ok", line: "Full auto is off: the bot runs the tested rules." };
  }
  return null;
}

/** Does the hidden engine see fresh candles and look at the market? */
export function paperReplayEngineCheck(
  snapshot: SnapshotData,
  nowMs: number,
): { state: "ok" | "wait" | "off"; line: string } {
  if (snapshot.status !== "running") {
    return { state: "off", line: "The bot is not running right now." };
  }
  const lastBar = snapshot.data?.last_bar_ts ?? null;
  const ts = lastBar ? Date.parse(lastBar) : Number.NaN;
  if (Number.isNaN(ts)) {
    return { state: "wait", line: "The bot is running but has no candle yet." };
  }
  const minutes = timeframeMinutes(snapshot.strategy?.timeframe);
  const ageMin = Math.max(0, (nowMs - ts) / 60_000);
  const when = new Date(ts).toISOString().slice(11, 16);
  const every =
    minutes >= 60
      ? `${Math.round(minutes / 60)} ${Math.round(minutes / 60) === 1 ? "hour" : "hours"}`
      : `${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
  if (ageMin > minutes + 180) {
    const hours = Math.round(ageMin / 60);
    return {
      state: "wait",
      line: `The bot is running but the last candle is old: ${when} UTC (${hours} h ago).`,
    };
  }
  return {
    state: "ok",
    line: `The bot is running and sees fresh data: last candle ${when} UTC. It checks the market every ${every}.`,
  };
}
