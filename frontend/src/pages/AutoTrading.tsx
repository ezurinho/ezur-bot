import { useCallback, useEffect, useState } from "react";
import { api, type AutoModeResponse } from "../api";
import type { BrainPayload, BrainPreset } from "../brain";
import { presetFromBase, presetMoves, presetProgress, actionWord, blockedReason, rText, sparkGeometry, signedValue, equityChangeText, feedClock, feedText, feedTone } from "../brain";
import { paperReplayCompare, paperReplayLine, paperReplayWindow } from "../paperReplay";
import {
  researchClosest,
  researchCompare,
  researchEngineLine,
  researchFamilies,
  researchHeadline,
  researchIdeasLine,
  researchMonteCarloLine,
  researchRiskCells,
  researchRiskLine,
  researchVerdict,
} from "../research";
import type { AgentInfo, PaperGoalInfo, PaperReplayInfo, ResearchInfo } from "../types";
import {
  agentBlockedLine,
  agentBucketLines,
  agentClosestLine,
  agentHeadline,
  agentJournalLine,
  agentMemoryLine,
  agentProposalExpected,
  agentProposalRule,
  agentProposalTone,
  agentProposalVerdict,
  agentProposalWhy,
  agentRollbackRows,
  agentScheduleLine,
  agentVersionLine,
} from "../agent";
import { useToast } from "../toast";

function shortNumber(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return String(Math.round(value * 100) / 100);
}

function when(ts: string): string {
  return ts ? ts.replace("T", " ").slice(5, 16) : "";
}

/**
 * Auto Trading: the preset that tunes itself.
 *
 * There is no "use this preset" button here on purpose. In Auto the engine
 * recomputes the risk preset from the real closed book (win rate, losing
 * streak, drawdown, volatility, session hour) on every publish and applies it
 * by itself. With fewer than 10 closed trades it keeps the base preset and
 * continues alone. This page only shows what the engine decided and why.
 */
export function AutoTrading() {
  const { push } = useToast();
  const [mode, setMode] = useState<AutoModeResponse | null>(null);
  const [brain, setBrain] = useState<BrainPayload | null>(null);
  const [replay, setReplay] = useState<PaperReplayInfo | null>(null);
  const [forwardGoal, setForwardGoal] = useState<PaperGoalInfo | null>(null);
  const [research, setResearch] = useState<ResearchInfo | null>(null);
  const [agent, setAgent] = useState<AgentInfo | null>(null);
  const [agentBusy, setAgentBusy] = useState(false);
  const [replayBusy, setReplayBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [view, setView] = useState<"simple" | "advanced">("simple");

  const load = useCallback(() => {
    Promise.all([api.autoMode?.(), api.brain?.(), api.paperReplay?.(), api.paperGoal?.(), api.research?.(), api.agent?.()])
      .then(([nextMode, nextBrain, nextReplay, nextForward, nextResearch, nextAgent]) => {
        if (nextMode) setMode(nextMode);
        if (nextBrain) setBrain(nextBrain);
        if (nextReplay && typeof nextReplay === "object") setReplay(nextReplay);
        if (nextForward && typeof nextForward === "object") setForwardGoal(nextForward);
        if (nextResearch && typeof nextResearch === "object") setResearch(nextResearch);
        if (nextAgent && typeof nextAgent === "object") setAgent(nextAgent);
        setError(null);
      })
      .catch((cause: unknown) => {
        setError(cause instanceof Error && cause.message ? cause.message : "could not read the auto trading state");
      });
  }, []);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 15_000);
    return () => window.clearInterval(timer);
  }, [load]);

  const choose = async (next: "auto" | "manual") => {
    if (busy || !mode || next === mode.mode) return;
    setBusy(true);
    try {
      const result = await api.setAutoMode(next);
      setMode(result);
      push({
        title: result.mode === "auto" ? "Auto mode on" : "Manual mode on",
        detail:
          result.mode === "auto"
            ? "The bot tunes risk, daily loss, trades per day, brake and cooldown from live results."
            : "Risk stays at the values you saved until you switch back to Auto.",
        tone: "good",
      });
      load();
    } catch (cause) {
      push({
        title: "Could not change the risk mode",
        detail: cause instanceof Error ? cause.message : "could not save the risk mode",
        tone: "bad",
      });
    } finally {
      setBusy(false);
    }
  };

  const runReplay = async (force: boolean) => {
    if (replayBusy || typeof api.runPaperReplay !== "function") return;
    setReplayBusy(true);
    try {
      const next = await api.runPaperReplay(force);
      if (next && typeof next === "object") setReplay(next);
    } catch (cause) {
      push({
        title: "Could not run the replay",
        detail: cause instanceof Error ? cause.message : "could not run the replay",
        tone: "bad",
      });
    } finally {
      setReplayBusy(false);
    }
  };

  const runAgent = async () => {
    if (agentBusy || agent?.running || typeof api.runAgent !== "function") return;
    setAgentBusy(true);
    try {
      const result = await api.runAgent(3);
      push({
        title: result.started ? "Round started" : "A round is already running",
        detail: result.started
          ? "The agent reads the journal, writes the ideas down first, then the gate tests them on the 7-year candles."
          : "Wait for the running round to finish.",
        tone: result.started ? "good" : "info",
      });
      load();
    } catch (cause) {
      push({
        title: "Could not start the round",
        detail: cause instanceof Error ? cause.message : "could not start the round",
        tone: "bad",
      });
    } finally {
      setAgentBusy(false);
    }
  };

  const rollbackAgent = async (versionId: number, version: string) => {
    if (agentBusy || typeof api.rollbackAgent !== "function") return;
    setAgentBusy(true);
    try {
      const result = await api.rollbackAgent(versionId);
      if (result.agent && typeof result.agent === "object") setAgent(result.agent);
      push({
        title: "Strategy rolled back",
        detail: `The strategy is back on ${version}. Risk settings did not change.`,
        tone: "good",
      });
      load();
    } catch (cause) {
      push({
        title: "Could not roll back",
        detail: cause instanceof Error ? cause.message : "could not roll back the strategy",
        tone: "bad",
      });
    } finally {
      setAgentBusy(false);
    }
  };

  const active = mode?.mode ?? brain?.auto_mode ?? "auto";
  const risk = brain?.risk_now ?? mode?.risk_now ?? null;
  const preset: BrainPreset | null = brain?.preset ?? null;
  const changes = mode?.changes ?? brain?.auto_changes ?? [];
  const forward = preset?.forward ?? null;
  const fromBase = preset ? presetFromBase(preset) : [];
  const moves = preset && risk ? presetMoves(preset, risk) : null;
  const basis = preset?.basis;
  const explained = preset?.explained ?? [];
  const progress = presetProgress(preset);
  const today = brain?.today ?? null;
  const blocked = blockedReason(brain?.decision);
  const feed = brain?.feed ?? null;
  const feedLine = feedText(feed);
  const feedStateTone = feedTone(feed);
  const feedTime = feedClock(feed);
  const recent = brain?.forward_trades ?? [];
  const equity = brain?.forward_equity ?? null;
  const spark = equity ? sparkGeometry(equity.points) : null;
  const equityText = equityChangeText(equity);
  const researchReady = Boolean(research?.available);
  const researchChip = researchReady && research ? researchVerdict(research) : null;
  const researchClosestRows = researchReady && research ? researchClosest(research) : [];
  const researchFamilyRows = researchReady && research ? researchFamilies(research) : [];
  const researchMc = researchReady && research ? researchMonteCarloLine(research) : "";
  const researchRiskRows = researchReady && research ? researchRiskCells(research) : [];
  const researchRiskText = researchReady && research ? researchRiskLine(research) : "";
  const agentReady = Boolean(agent?.available);
  const agentWins = agentReady ? agentBucketLines(agent?.attribution?.top_wins) : [];
  const agentMistakes = agentReady ? agentBucketLines(agent?.attribution?.top_mistakes) : [];
  const agentRollbacks = agentReady ? agentRollbackRows(agent) : [];

  return (
    <div className={`page auto-trading auto-view-${view}`} data-auto-trading data-mode={active} data-view={view}>
      <div className="auto-title-row">
        <h2 className="page-title">Auto Trading</h2>
        <div className="auto-view-switch" role="group" aria-label="detail level">
          <button
            type="button"
            className={view === "simple" ? "on" : ""}
            aria-pressed={view === "simple"}
            data-auto-view="simple"
            onClick={() => setView("simple")}
          >
            Summary
          </button>
          <button
            type="button"
            className={view === "advanced" ? "on" : ""}
            aria-pressed={view === "advanced"}
            data-auto-view="advanced"
            onClick={() => setView("advanced")}
          >
            Full
          </button>
        </div>
      </div>
      <p className="simple-lead">
        {view === "simple"
          ? "The paper bot in one place: feed freshness, today's result and how far the preset sample is. Switch to Full for every number and change."
          : "One bot, one engine. In Auto it reads its own closed results and moves the risk by itself; there is nothing to press. With fewer than 10 closed trades it keeps the base preset and keeps running."}
      </p>

      {error ? (
        <p className="tone-bad small" data-auto-trading-error>
          {error}
        </p>
      ) : null}

      {feedLine ? (
        <p
          className={`auto-feed tone-${feedStateTone}`}
          data-auto-feed
          data-feed-state={String(feed?.state ?? "unknown")}
          role="status"
          aria-live="polite"
          title="Time and age of the last candle the engine received. A stale feed blocks new entries."
        >
          <i className="auto-feed-dot" aria-hidden="true" /> {feedLine}
          {feedTime ? (
            <span className="auto-feed-clock" data-auto-feed-clock>
              · data {feedTime}
            </span>
          ) : null}
        </p>
      ) : null}

      {blocked ? (
        <p
          className={`auto-blocked tone-${brain?.decision?.tone ?? "watch"}`}
          data-auto-blocked
          data-blocked-action={blocked.action}
          role="status"
          aria-live="polite"
        >
          <b className="auto-blocked-tag">{actionWord(blocked.action)}</b> {blocked.sentence}
          {blocked.reasons.length ? <span className="auto-blocked-reasons"> · {blocked.reasons.join(" · ")}</span> : null}
        </p>
      ) : null}

      <section className="card auto-hero" data-auto-hero>
        <header className="card-header">
          <h3>risk mode</h3>
          <div className="auto-mode-switch" role="group" aria-label="risk mode">
            <button
              type="button"
              className={active === "manual" ? "on" : ""}
              aria-pressed={active === "manual"}
              data-auto-trading-mode="manual"
              onClick={() => void choose("manual")}
              disabled={busy || !mode}
            >
              Manual
            </button>
            <button
              type="button"
              className={active === "auto" ? "on" : ""}
              aria-pressed={active === "auto"}
              data-auto-trading-mode="auto"
              onClick={() => void choose("auto")}
              disabled={busy || !mode}
            >
              Auto
            </button>
          </div>
        </header>
        <p className="auto-mode-note" data-auto-trading-state>
          {active === "auto"
            ? "Auto is on: on every closed trade the bot recomputes the preset and applies it itself. No button, no confirmation."
            : "Manual: you set the risk values. Auto changes nothing until you switch back to Auto."}
        </p>
        {risk ? (
          <dl className="auto-grid" data-auto-trading-values>
            <div className="auto-cell">
              <dt>risk per trade</dt>
              <dd>{shortNumber(risk.risk_per_trade_pct)}%</dd>
            </div>
            <div className="auto-cell">
              <dt>daily loss cap</dt>
              <dd>{shortNumber(risk.max_daily_loss_pct)}%</dd>
            </div>
            <div className="auto-cell">
              <dt>trades per day</dt>
              <dd>{risk.max_trades_per_day}</dd>
            </div>
          </dl>
        ) : null}
      </section>

      <section className="card auto-preset-card" data-auto-trading-preset>
        <header className="card-header">
          <h3>what the preset is now</h3>
          {preset ? (
            <span className={`chip${fromBase.length ? " chip-on" : ""}`} data-auto-from-base={fromBase.length ? "moved" : "base"}>
              {fromBase.length ? `from base: ${fromBase.join(" · ")}` : "at base preset: no change"}
            </span>
          ) : null}
        </header>
        {preset ? (
          <>
            <div className="auto-advanced">
            <dl className="auto-grid">
              <div className="auto-cell">
                <dt>risk per trade</dt>
                <dd>{shortNumber(preset.risk_per_trade_pct)}%</dd>
              </div>
              <div className="auto-cell">
                <dt>daily loss limit</dt>
                <dd>{shortNumber(preset.max_daily_loss_pct)}%</dd>
              </div>
              <div className="auto-cell">
                <dt>trades per day</dt>
                <dd>{preset.max_trades_per_day}</dd>
              </div>
              <div className="auto-cell">
                <dt>brake after losses</dt>
                <dd>{preset.no_trade_after_consecutive_losses || "off"}</dd>
              </div>
              <div className="auto-cell">
                <dt>cooldown</dt>
                <dd>{preset.cooldown_minutes ? `${preset.cooldown_minutes} min` : "off"}</dd>
              </div>
            </dl>
            {moves ? (
              <p className="auto-hero-line" data-auto-trading-moves>
                Running engine has the base values, the preset moved it to: {moves}
              </p>
            ) : null}
            <ul className="auto-reasons" data-auto-trading-reasons>
              {(preset.reasons ?? []).map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
            {explained.length ? (
              <ul className="auto-evidence" data-auto-trading-evidence>
                {explained.map((row: { label: string; tone?: string; text: string }) => (
                  <li key={`${row.label}-${row.tone}`} data-preset-evidence={row.label} className={`tone-${row.tone}`}>
                    <span className="auto-muted">{row.label}</span> {row.text}
                  </li>
                ))}
              </ul>
            ) : null}
            {basis ? (
              <p className="auto-muted small" data-auto-trading-basis>
                sample: {basis.trades} closed trades · win rate {shortNumber(basis.win_rate_pct)}% · expectancy{" "}
                {shortNumber(basis.expectancy_r)}R · drawdown {shortNumber(basis.drawdown_pct)}% · volatility{" "}
                {basis.volatility ?? "n/a"}
              </p>
            ) : null}
            {forward ? (
              <p
                className={`auto-forward${forward.clears ? " clears" : ""}`}
                data-auto-trading-forward
                data-forward-trades={forward.trades}
                data-forward-clears={forward.clears ? "yes" : "no"}
              >
                <b>forward vs base</b> {forward.text}
              </p>
            ) : null}
            </div>
            {progress ? (
              <div className="auto-progress" data-auto-trading-progress>
                <p className="auto-progress-head" data-auto-progress-headline>
                  {progress.headline}
                </p>
                <div className="auto-bar-row" data-auto-bar="sample">
                  <span className="auto-bar-label">preset sample</span>
                  <div
                    className="auto-bar"
                    role="progressbar"
                    aria-valuemin={0}
                    aria-valuemax={progress.sampleNeed}
                    aria-valuenow={Math.min(progress.sampleTrades, progress.sampleNeed)}
                    aria-label={`preset sample ${progress.sampleTrades} of ${progress.sampleNeed} closed trades`}
                  >
                    <i style={{ width: `${progress.samplePct}%` }} />
                  </div>
                  <span className="auto-bar-value">
                    {Math.min(progress.sampleTrades, progress.sampleNeed)}/{progress.sampleNeed}
                  </span>
                </div>
                <div className={`auto-bar-row${progress.forwardClears ? " clears" : ""}`} data-auto-bar="forward" data-forward-pct={progress.forwardPct}>
                  <span className="auto-bar-label">forward bar</span>
                  <div
                    className="auto-bar"
                    role="progressbar"
                    aria-valuemin={0}
                    aria-valuemax={progress.forwardNeed}
                    aria-valuenow={Math.min(progress.forwardTrades, progress.forwardNeed)}
                    aria-label={`forward bar ${progress.forwardTrades} of ${progress.forwardNeed} closed trades`}
                  >
                    <i style={{ width: `${progress.forwardPct}%` }} />
                  </div>
                  <span className="auto-bar-value">
                    {Math.min(progress.forwardTrades, progress.forwardNeed)}/{progress.forwardNeed}
                  </span>
                </div>
              </div>
            ) : null}
          </>
        ) : (
          <p className="muted small">Reading the live preset…</p>
        )}
      </section>

      {today ? (
        <section className="card auto-today-card" data-auto-trading-today data-today-trades={today.trades} data-today-pnl={today.pnl}>
          <header className="card-header">
            <h3>today on the paper book</h3>
            <span className="chip" data-auto-today-day>
              {today.day || "today"}
            </span>
          </header>
          <p className="auto-hero-line" data-auto-trading-today-line>
            {today.sentence}
          </p>
          <dl className="auto-grid">
            <div className="auto-cell">
              <dt>trades</dt>
              <dd>{today.trades}</dd>
            </div>
            <div className="auto-cell">
              <dt>won / lost</dt>
              <dd>
                {today.wins} / {today.losses}
              </dd>
            </div>
            <div className="auto-cell">
              <dt>net pnl</dt>
              <dd className={today.pnl > 0 ? "tone-good" : today.pnl < 0 ? "tone-bad" : undefined}>
                {today.pnl > 0 ? "+" : ""}
                {shortNumber(today.pnl)}
              </dd>
            </div>
            <div className="auto-cell">
              <dt>best / worst</dt>
              <dd>
                {shortNumber(today.best)} / {shortNumber(today.worst)}
              </dd>
            </div>
          </dl>
        </section>
      ) : null}

      <section
        className="card auto-replay-card auto-advanced"
        data-auto-replay
        data-replay-available={replay?.available ? "yes" : "no"}
        data-replay-computing={replay?.computing ? "yes" : "no"}
      >
        <header className="card-header">
          <h3>paper replay on 2026 candles</h3>
          {replay?.available ? (
            <span className={`chip${replay.goal?.reached ? " chip-on" : ""}`} data-auto-replay-chip>
              {replay.goal?.reached ? "clears the test" : `${replay.goal?.trades_to_go ?? 0} to go`}
            </span>
          ) : null}
        </header>
        {replay?.available ? (
          <>
            <p className="auto-hero-line" data-auto-replay-line>
              {paperReplayLine(replay)}
            </p>
            <p className="auto-replay-vs" data-auto-replay-vs>
              {paperReplayCompare(replay, forwardGoal)}
            </p>
            <dl className="auto-grid" data-auto-replay-numbers>
              <div className="auto-cell">
                <dt>window</dt>
                <dd>{paperReplayWindow(replay) || "—"}</dd>
              </div>
              <div className="auto-cell">
                <dt>coins</dt>
                <dd>{(replay.symbols ?? []).join(" · ") || "—"}</dd>
              </div>
              <div className="auto-cell">
                <dt>win rate</dt>
                <dd>{Math.round((replay.win_rate ?? 0) * 100)}%</dd>
              </div>
              <div className="auto-cell">
                <dt>net</dt>
                <dd>{shortNumber(replay.net ?? 0)}</dd>
              </div>
              <div className="auto-cell">
                <dt>max drawdown</dt>
                <dd>{shortNumber(replay.max_drawdown_pct ?? 0)}%</dd>
              </div>
              <div className="auto-cell">
                <dt>fees / funding</dt>
                <dd>
                  {shortNumber(replay.fees ?? 0)} / {shortNumber(replay.funding ?? 0)}
                </dd>
              </div>
            </dl>
            <p className="auto-muted small" data-auto-replay-note>
              {replay.note}
            </p>
            <div className="auto-replay-actions">
              <button
                type="button"
                className="btn ghost"
                data-auto-replay-run
                disabled={replayBusy || replay.computing}
                onClick={() => void runReplay(true)}
              >
                {replay.computing ? "Replaying…" : "Run replay again"}
              </button>
            </div>
          </>
        ) : replay?.computing ? (
          <p className="muted small" data-auto-replay-computing>
            Replaying the same rules on 2026 candles… It takes about a minute and runs once.
          </p>
        ) : (
          <>
            <p className="muted small" data-auto-replay-empty>
              The replay has not run yet. It uses the same rules and costs on 2026 candles, before
              the sealed holdout.
            </p>
            <div className="auto-replay-actions">
              <button
                type="button"
                className="btn ghost"
                data-auto-replay-run
                disabled={replayBusy}
                onClick={() => void runReplay(false)}
              >
                Run replay
              </button>
            </div>
          </>
        )}
      </section>

      {researchReady && research ? (
        <section
          className="card auto-research-card auto-advanced"
          data-auto-research
          data-research-round={research.round ?? ""}
          data-research-ship={research.decision?.ship ? "yes" : "no"}
          data-research-tested={research.tested ?? 0}
          data-research-passed={research.passed ?? 0}
        >
          <header className="card-header">
            <h3>research lab</h3>
            {researchChip ? (
              <span
                className={`chip${researchChip.tone === "ok" ? " chip-on" : ""}`}
                data-auto-research-chip
                data-research-chip-tone={researchChip.tone}
              >
                round {research.round} · {researchChip.label}
              </span>
            ) : null}
          </header>
          <p className="auto-hero-line" data-auto-research-line>
            {researchHeadline(research)}
          </p>
          <p className="auto-muted small" data-auto-research-ideas>
            {researchIdeasLine(research)}
          </p>
          <dl className="auto-grid" data-auto-research-numbers>
            <div className="auto-cell">
              <dt>ideas tested</dt>
              <dd>{research.tested ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>passed every bar</dt>
              <dd>{research.passed ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>baseline CAGR</dt>
              <dd>{shortNumber(research.baseline?.cagr7 ?? 0)}%</dd>
            </div>
            <div className="auto-cell">
              <dt>baseline max DD</dt>
              <dd>{shortNumber(research.baseline?.max_drawdown_pct ?? 0)}%</dd>
            </div>
            <div className="auto-cell">
              <dt>engine match</dt>
              <dd>{research.engine_match ? "yes" : "no"}</dd>
            </div>
            <div className="auto-cell">
              <dt>window</dt>
              <dd>
                {(research.window?.start ?? "").slice(0, 10)} to {(research.window?.end ?? "").slice(0, 10)}
              </dd>
            </div>
          </dl>
          <p className="auto-research-compare" data-auto-research-compare>
            {researchCompare(research)}
          </p>
          {researchFamilyRows.length ? (
            <ul className="auto-research-families" data-auto-research-families>
              {researchFamilyRows.map((row) => (
                <li
                  key={row.family}
                  className={row.passes ? "auto-family auto-family-pass" : "auto-family"}
                  data-research-family={row.family}
                  data-research-family-pass={row.passes ? "yes" : "no"}
                  title={row.why || undefined}
                >
                  <b>{row.label}</b> {row.passes ? "passed" : "failed"}
                </li>
              ))}
            </ul>
          ) : null}
          {researchClosestRows.length ? (
            <ul className="auto-research-list" data-auto-research-closest>
              {researchClosestRows.map((row) => (
                <li key={row.name} data-research-idea={row.name}>
                  <b>{row.name}</b> {row.text}
                </li>
              ))}
            </ul>
          ) : null}
          <p className="auto-muted small" data-auto-research-engine>
            {researchEngineLine(research)}
          </p>
          {researchMc ? (
            <p className="auto-muted small" data-auto-research-mc>
              {researchMc}
            </p>
          ) : null}
          <p className="auto-muted small" data-auto-research-note>
            {research.note}
          </p>
        </section>
      ) : null}

      {agentReady && agent ? (
        <section
          className="card auto-agent-card auto-advanced"
          data-auto-agent
          data-agent-running={agent.running ? "yes" : "no"}
          data-agent-memory={agent.memory?.total ?? 0}
          data-agent-proposals={agent.proposals?.length ?? 0}
        >
          <header className="card-header">
            <h3>AI research</h3>
            <span className="chip" data-auto-agent-chip>
              {agent.running ? "running" : `${agent.memory?.total ?? 0} ideas in memory`}
            </span>
          </header>
          <p className="auto-hero-line" data-auto-agent-line>
            {agentHeadline(agent)}
          </p>
          {agent.running ? (
            <p className="auto-muted small" data-auto-agent-progress>
              {agent.progress?.detail || agent.progress?.stage || "Working…"}
            </p>
          ) : null}
          <p className="auto-muted small" data-auto-agent-journal>
            {agentJournalLine(agent)}
          </p>
          <dl className="auto-grid" data-auto-agent-numbers>
            <div className="auto-cell">
              <dt>closed trades read</dt>
              <dd>{agent.attribution?.trades ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>skipped signals</dt>
              <dd>{agent.attribution?.skipped ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>ideas in memory</dt>
              <dd>{agent.memory?.total ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>failed ideas</dt>
              <dd>{agent.memory?.failed ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>prior trials counted</dt>
              <dd>{agent.memory?.prior_trials ?? 0}</dd>
            </div>
            <div className="auto-cell">
              <dt>active version</dt>
              <dd>{agent.active_version?.version ?? "baseline"}</dd>
            </div>
          </dl>
          <div className="auto-agent-learned">
            <div className="auto-agent-block" data-auto-agent-wins>
              <span className="auto-agent-title">what worked</span>
              {agentWins.length ? (
                <ul className="auto-agent-list">
                  {agentWins.map((line, index) => (
                    <li key={`win-${index}`} className="auto-agent-row auto-agent-row-good">
                      {line}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="auto-muted small">No clear win yet.</p>
              )}
            </div>
            <div className="auto-agent-block" data-auto-agent-mistakes>
              <span className="auto-agent-title">what went wrong</span>
              {agentMistakes.length ? (
                <ul className="auto-agent-list">
                  {agentMistakes.map((line, index) => (
                    <li key={`miss-${index}`} className="auto-agent-row auto-agent-row-bad">
                      {line}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="auto-muted small">No clear mistake yet.</p>
              )}
            </div>
          </div>
          {(agent.proposals ?? []).length ? (
            <ul className="auto-agent-proposals" data-auto-agent-proposal-list>
              {(agent.proposals ?? []).map((proposal) => (
                <li key={proposal.id} className="auto-agent-proposal" data-auto-agent-proposal={proposal.id}>
                  <div className="auto-agent-proposal-head">
                    <b>{proposal.name}</b>
                    <span
                      className={`chip${agentProposalTone(proposal) === "ok" ? " chip-on" : ""}`}
                      data-auto-agent-proposal-status={proposal.status}
                    >
                      {proposal.status === "passed" ? "passed" : "failed"}
                    </span>
                  </div>
                  <p className="auto-muted small">{agentProposalRule(proposal)}</p>
                  <p className="auto-muted small">{agentProposalWhy(proposal)}</p>
                  <p className="auto-muted small">{agentProposalExpected(proposal)}</p>
                  <p className="auto-agent-verdict">{agentProposalVerdict(proposal)}</p>
                </li>
              ))}
            </ul>
          ) : null}
          <p className="auto-muted small" data-auto-agent-memory>
            {agentMemoryLine(agent)}
          </p>
          {agentBlockedLine(agent) ? (
            <p className="auto-muted small" data-auto-agent-blocked>
              {agentBlockedLine(agent)}
            </p>
          ) : null}
          {agentClosestLine(agent) ? (
            <p className="auto-muted small" data-auto-agent-closest>
              {agentClosestLine(agent)}
            </p>
          ) : null}
          <p className="auto-muted small" data-auto-agent-schedule>
            {agentScheduleLine(agent)}
          </p>
          <p className="auto-muted small" data-auto-agent-version>
            {agentVersionLine(agent.active_version)}
          </p>
          <div className="auto-agent-actions">
            <button
              type="button"
              className="btn ghost"
              data-auto-agent-run
              disabled={agentBusy || Boolean(agent.running)}
              onClick={() => void runAgent()}
            >
              {agent.running ? "Round running…" : "Run a round now"}
            </button>
          </div>
          {agentRollbacks.length ? (
            <ul className="auto-agent-versions" data-auto-agent-versions>
              {agentRollbacks.map((version) => (
                <li key={version.id} className="auto-agent-version-row">
                  <span>
                    {version.version} · {version.status}
                  </span>
                  <button
                    type="button"
                    className="btn ghost"
                    data-auto-agent-rollback={version.version}
                    disabled={agentBusy}
                    onClick={() => void rollbackAgent(version.id, version.version)}
                  >
                    Roll back
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          <p className="auto-muted small" data-auto-agent-note>
            {agent.note}
          </p>
        </section>
      ) : null}

      {researchReady && research && researchRiskRows.length ? (
        <section
          className="card auto-risk-card auto-advanced"
          data-auto-risk-settings
          data-risk-slots={research.risk?.max_concurrent ?? 0}
          data-risk-pct={research.risk?.risk_pct ?? 0}
        >
          <header className="card-header">
            <h3>risk settings</h3>
            <span className="chip" data-auto-risk-chip>
              round {research.round}
            </span>
          </header>
          <dl className="auto-grid" data-auto-risk-numbers>
            {researchRiskRows.map((row) => (
              <div className="auto-cell" key={row.label} data-risk-cell={row.label}>
                <dt>{row.label}</dt>
                <dd>{row.value}</dd>
              </div>
            ))}
          </dl>
          <p className="auto-risk-line" data-auto-risk-line>
            {researchRiskText}
          </p>
        </section>
      ) : null}

      {spark && equity ? (
        <section
          className="card auto-equity-card auto-advanced"
          data-auto-equity
          data-equity-points={equity.points.length}
          data-equity-change={signedValue(equity.change)}
        >
          <header className="card-header">
            <h3>paper book equity</h3>
            <span className={`chip${equity.change > 0 ? " chip-on" : ""}`} data-auto-equity-chip>
              {equity.points.length} closed · {signedValue(equity.change)}
            </span>
          </header>
          <div className="auto-spark-wrap">
            <svg
              className="auto-spark"
              viewBox="0 0 600 120"
              preserveAspectRatio="none"
              role="img"
              aria-label={`Equity of the last ${equity.points.length} closed paper trades: ${signedValue(equity.change)}`}
            >
              <line className="auto-spark-zero" x1="0" x2="600" y1={spark.zeroY} y2={spark.zeroY} />
              <path className="auto-spark-area" d={spark.area} />
              <path className="auto-spark-line" d={spark.d} pathLength={1} vectorEffect="non-scaling-stroke" />
              <circle className="auto-spark-dot" cx={spark.lastX} cy={spark.lastY} r="3.5" />
            </svg>
          </div>
          <p className="auto-muted small" data-auto-equity-text>
            {equityText}
          </p>
        </section>
      ) : null}

      {recent.length ? (
        <section className="card auto-forward-trades-card auto-advanced" data-auto-forward-trades data-forward-count={recent.length}>
          <header className="card-header">
            <h3>last forward trades</h3>
            <span className="chip">{recent.length} closed</span>
          </header>
          <table className="auto-ftable">
            <thead>
              <tr>
                <th scope="col">closed</th>
                <th scope="col">side</th>
                <th scope="col">R</th>
                <th scope="col">pnl</th>
                <th scope="col">exit</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((trade, index) => (
                <tr key={`${trade.ts}-${index}`} data-forward-row={trade.outcome}>
                  <td>{when(trade.ts)}</td>
                  <td>{[trade.side, trade.symbol].filter(Boolean).join(" ") || "—"}</td>
                  <td className={trade.r > 0 ? "tone-good" : trade.r < 0 ? "tone-bad" : undefined}>{rText(trade.r)}</td>
                  <td className={trade.pnl > 0 ? "tone-good" : trade.pnl < 0 ? "tone-bad" : undefined}>
                    {trade.pnl > 0 ? "+" : ""}
                    {shortNumber(trade.pnl)}
                  </td>
                  <td className="auto-ftable-exit">{trade.exit_reason || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}

      <section className="card auto-changes-card auto-advanced" data-auto-trading-changes>
        <header className="card-header">
          <h3>what changed and why</h3>
          <span className="chip">{changes.length} recorded</span>
        </header>
        {changes.length === 0 ? (
          <p className="muted small" data-auto-changes-empty>
            {active === "auto"
              ? "No change yet: the bot stays at the base preset until the closed history moves it."
              : "Manual mode: Auto records nothing until you switch back."}
          </p>
        ) : (
          <ul className="auto-history" data-auto-history>
            {changes.slice(0, 12).map((change) => (
              <li key={change.ts} data-auto-change={change.ts}>
                <span className="auto-history-when">{when(change.ts)}</span>
                <span className="auto-history-what">{change.line}</span>
                <span className="auto-muted small">
                  {change.reasons?.[0] ?? ""}
                  {change.numbers
                    ? ` · ${change.numbers.trades} closed · win rate ${shortNumber(change.numbers.win_rate)}% · expectancy ${shortNumber(change.numbers.expectancy_r)}R · drawdown ${shortNumber(change.numbers.drawdown_pct)}%`
                    : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
