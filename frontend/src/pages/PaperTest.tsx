import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { PaperEquityCurve, type EquitySeries } from "../components/PaperEquityCurve";
import { useClock } from "../components/Sparkline";
import { milestoneLine, paperMilestones } from "../paperMilestones";
import {
  DEFAULT_PAPER_GOAL,
  paperGoalCloseExpectation,
  paperGoalCount,
  paperGoalHint,
  paperGoalPaceExpectation,
  paperGoalPfLabel,
  paperGoalProgress,
  paperGoalRule,
  paperGoalStatus,
  paperGoalSummaryLine,
} from "../paperGoal";
import {
  paperClosedExits,
  paperClosedStats,
  paperExitReasonLabel,
  paperExitReasonTone,
  paperHoldBtc,
  paperHoldLabel,
  paperHoldLine,
  paperHoldNet,
  paperHoldPct,
  paperLastClosed,
  paperNextCheck,
  paperOpenAge,
  paperOpenDistance,
  paperOpenLine,
  paperOpenProgress,
  paperOpenRisk,
  paperOpenRiskProgress,
  paperShadowAvgR,
  paperShadowNet,
  paperShadowPf,
  paperShadowSummary,
  paperShadowWinRate,
  paperShadowWindow,
  paperTestCounts,
  paperTestSummaryText,
  paperVsHold,
  paperVsShadow,
  signedMoney,
  signedR,
} from "../paperTest";
import { useStore } from "../store";
import type { PaperBuyHoldInfo, PaperShadowInfo, PaperTestInfo, PaperTestTrade } from "../types";
import { formatDateTime, formatValue, sideLabel, toFinite } from "../utils";

const EMPTY_SHADOW: PaperShadowInfo = { available: false, computing: false };
const EMPTY_HOLD: PaperBuyHoldInfo = { available: false };
const TRADE_FILTERS: { key: "all" | "open" | "closed"; label: string }[] = [
  { key: "all", label: "All" },
  { key: "open", label: "Open" },
  { key: "closed", label: "Closed" },
];

function TradeRows({ rows, empty, now }: { rows: PaperTestTrade[]; empty: string; now: number }) {
  if (!rows.length) {
    return (
      <p className="paper-test-empty" data-paper-test-empty>
        {empty}
      </p>
    );
  }
  return (
    <div className="paper-test-table-wrap">
      <table className="paper-test-table">
        <thead>
          <tr>
            <th>Trade</th>
            <th>Opened</th>
            <th>Closed</th>
            <th>Held</th>
            <th>Why</th>
            <th>Entry</th>
            <th>Exit</th>
            <th>Net</th>
            <th>R</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const pnl = toFinite(row.pnl_net) ?? 0;
            const r = toFinite(row.r_multiple);
            const open = row.status === "open";
            const tone = open ? "" : paperExitReasonTone(row.exit_reason);
            return (
              <tr
                key={`${row.status}:${row.symbol}:${row.opened_ts}:${index}`}
                className={open ? "paper-test-row paper-test-row-open" : "paper-test-row"}
                data-paper-test-row={row.status}
              >
                <td>
                  <span className={`paper-test-side paper-test-side-${row.side}`}>
                    {row.symbol} {sideLabel(row.side)}
                  </span>
                  <span className={`paper-test-state paper-test-state-${row.status}`}>
                    {open ? "Open" : "Closed"}
                  </span>
                </td>
                <td>{formatDateTime(row.opened_ts)}</td>
                <td>{open ? "—" : formatDateTime(row.closed_ts)}</td>
                <td className="paper-test-held" data-paper-trade-held>
                  {paperHoldLabel(row, now)}
                </td>
                <td
                  className={`paper-test-why${tone ? ` paper-test-why-${tone}` : ""}`}
                  data-paper-trade-why
                >
                  {open ? "—" : paperExitReasonLabel(row.exit_reason)}
                </td>
                <td>{formatValue(row.entry_price, "price", 2)}</td>
                <td>{open ? "open" : formatValue(row.exit_price, "price", 2)}</td>
                <td className={pnl > 0 ? "tone-good" : pnl < 0 ? "tone-bad" : ""}>
                  {signedMoney(pnl)}
                </td>
                <td className={r !== null && r > 0 ? "tone-good" : r !== null && r < 0 ? "tone-bad" : ""}>
                  {signedR(r)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * The paper test in one place: the 40-trade goal, every paper trade since the
 * start (open and closed), the equity curve of the test and the shadow that
 * shows how the same rules would have done on the same candles.
 */
export function PaperTestPage() {
  const { snapshot } = useStore();
  const [data, setData] = useState<PaperTestInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [shadowBusy, setShadowBusy] = useState(false);
  const [tradeFilter, setTradeFilter] = useState<"all" | "open" | "closed">("all");
  const [copyNote, setCopyNote] = useState("");
  const now = useClock(15_000);
  const goalTrades = snapshot?.paper_goal?.trades ?? 0;

  const load = useCallback(async (quiet = false) => {
    try {
      const result = await api.paperTest();
      if (result) setData(result);
      setError(null);
    } catch (cause) {
      if (!quiet) setError((cause as Error).message);
    }
  }, []);

  useEffect(() => {
    void load(true);
  }, [load, goalTrades]);

  const computing = Boolean(data?.shadow?.computing);
  useEffect(() => {
    const timer = window.setInterval(() => void load(true), computing ? 3000 : 15000);
    return () => window.clearInterval(timer);
  }, [load, computing]);

  const refreshShadow = useCallback(async () => {
    setShadowBusy(true);
    try {
      const shadow = await api.runPaperShadow(true);
      if (shadow) setData((prev) => (prev ? { ...prev, shadow } : prev));
    } catch (cause) {
      setError((cause as Error).message);
    } finally {
      setShadowBusy(false);
    }
  }, []);

  const copySummary = async () => {
    if (!data) return;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(
          paperTestSummaryText(
            data.goal ?? DEFAULT_PAPER_GOAL,
            data.trades ?? [],
            data.buy_hold ?? EMPTY_HOLD,
            data.shadow ?? EMPTY_SHADOW,
          ),
        );
        setCopyNote("copied");
      } else {
        setCopyNote("clipboard not available");
      }
    } catch {
      setCopyNote("could not copy");
    }
    window.setTimeout(() => setCopyNote(""), 2500);
  };

  if (!data) {
    return (
      <div className="page paper-test-page" data-paper-test>
        <h2 className="page-title">Paper test</h2>
        {error ? (
          <p className="paper-test-error" role="alert" data-paper-test-error>
            Could not load the paper test: {error}
          </p>
        ) : (
          <p className="paper-test-loading" data-paper-test-loading>
            Reading the paper test…
          </p>
        )}
      </div>
    );
  }

  const goal = data.goal ?? DEFAULT_PAPER_GOAL;
  const status = paperGoalStatus(goal);
  const bar = paperGoalProgress(goal);
  const summary = paperGoalSummaryLine(goal, now.getTime());
  const close = paperGoalCloseExpectation(goal, now.getTime());
  const pace = paperGoalPaceExpectation(goal);
  const counts = paperTestCounts(data.trades ?? []);
  const closedStats = paperClosedStats(data.trades ?? []);
  const closedExits = paperClosedExits(data.trades ?? []);
  const allTrades = data.trades ?? [];
  const filteredTrades =
    tradeFilter === "all"
      ? allTrades
      : allTrades.filter((row) => (tradeFilter === "open" ? row.status === "open" : row.status !== "open"));
  const tradeFilterEmpty =
    tradeFilter === "open"
      ? "No open paper trade right now. The bot opens one when a breakout fills."
      : tradeFilter === "closed"
        ? "No closed paper trade yet. Closed trades show here with why they closed."
        : "No paper trades since the test started yet. Opens and closes show here as they happen.";
  const shadow = data.shadow ?? EMPTY_SHADOW;
  const shadowAvailable = Boolean(shadow.available);
  const shadowRows = shadow.rows ?? [];
  const hold = data.buy_hold ?? EMPTY_HOLD;
  const holdAvailable = Boolean(hold.available);
  const openRows = (data.trades ?? []).filter((row) => row.status === "open");
  const nextCheck = paperNextCheck(data.next_check, now.getTime());
  const lastClosed = paperLastClosed(data.trades ?? []);
  const vsShadow = paperVsShadow(goal, shadow);
  const vsHold = holdAvailable ? paperVsHold(goal, hold) : null;
  const testPoints = data.equity?.length ? data.equity : [{ ts: data.start, net: 0 }];
  const series: EquitySeries[] = [
    { id: "test", label: "Paper test", points: testPoints, tone: "test" },
  ];
  if (shadowAvailable && (shadow.equity?.length ?? 0) > 0) {
    series.push({
      id: "shadow",
      label: "Shadow (not the test)",
      points: shadow.equity ?? [],
      tone: "shadow",
    });
  }
  if (holdAvailable && (hold.equity?.length ?? 0) > 0) {
    series.push({
      id: "hold",
      label: "Buy and hold (not the test)",
      points: hold.equity ?? [],
      tone: "hold",
    });
  }

  return (
    <div className="page paper-test-page" data-paper-test data-paper-test-status={status.key}>
      <header className="paper-test-head">
        <div className="paper-test-head-copy">
          <h2 className="page-title">Paper test</h2>
          <p className="paper-test-sub" data-paper-test-sub>
            {paperGoalHint(goal, now.getTime())}
          </p>
        </div>
        <div className="paper-test-head-actions">
          <button
            type="button"
            className="btn btn-ghost paper-test-copy"
            data-paper-copy
            onClick={() => void copySummary()}
          >
            Copy summary
          </button>
          {copyNote ? (
            <span className="paper-test-copy-note" data-paper-copy-note>
              {copyNote}
            </span>
          ) : null}
          <span
            className={`home-paper-goal-chip home-paper-goal-chip-${status.key}`}
            data-paper-test-status-word
          >
            {status.word}
          </span>
        </div>
      </header>

      <section className="card paper-test-goal" data-paper-test-goal>
        <div className="paper-test-goal-top">
          <div className="paper-test-goal-count">
            <strong data-paper-test-count>{paperGoalCount(goal)}</strong>
            <span data-paper-test-to-go>
              {bar.tradesToGo > 0
                ? `${bar.tradesToGo} ${bar.tradesToGo === 1 ? "trade" : "trades"} to go`
                : "All trades closed"}
            </span>
          </div>
          <span className="paper-test-rule" data-paper-test-rule>
            {paperGoalRule(goal)}
          </span>
        </div>
        <p className="paper-test-summary" data-paper-test-summary>
          {summary}
        </p>
        <p className="paper-test-milestone-line" data-paper-milestone-line>
          {milestoneLine(goal)}
        </p>
        <ol className="paper-milestones" data-paper-milestones>
          {paperMilestones(goal).map((item) => (
            <li
              key={item.key}
              className={item.reached ? "paper-milestone reached" : "paper-milestone"}
              data-paper-milestone={item.key}
              data-reached={item.reached ? "yes" : "no"}
            >
              <span className="paper-milestone-dot" aria-hidden="true" />
              <span className="paper-milestone-label">{item.label}</span>
              <span className="paper-milestone-detail">{item.detail}</span>
            </li>
          ))}
        </ol>
        {nextCheck ? (
          <p className="paper-test-next" data-paper-next-check>
            {nextCheck}
          </p>
        ) : null}
        {lastClosed ? (
          <p className="paper-test-last" data-paper-last-closed>
            {lastClosed}
          </p>
        ) : null}
        {goal.trades <= 0 ? (
          <p className="paper-test-wait" data-paper-test-wait>
            No trade has closed yet. The bot looks at the market every 4 hours and waits for a
            breakout; a slow week is normal.
          </p>
        ) : null}
        {pace ? (
          <p className="paper-test-wait" data-paper-test-pace>
            {pace}
          </p>
        ) : null}
        {close ? (
          <p className="paper-test-wait" data-paper-test-close>
            {close}
          </p>
        ) : null}
        <div
          className="home-paper-goal-bar"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(bar.pct)}
          aria-label="Progress of the paper test"
          data-paper-test-bar
          data-paper-test-pct={Math.round(bar.pct)}
        >
          <span className="home-paper-goal-fill" style={{ width: `${bar.pct}%` }} />
          {[25, 50, 75].map((mark) => (
            <span
              key={mark}
              className="paper-test-milestone"
              style={{ left: `${mark}%` }}
              data-paper-test-milestone={mark}
              aria-hidden="true"
            />
          ))}
        </div>
        <dl className="paper-test-stats">
          <div>
            <dt>Profit factor</dt>
            <dd data-paper-test-pf>{paperGoalPfLabel(goal)}</dd>
          </div>
          <div>
            <dt>Win rate</dt>
            <dd data-paper-test-winrate>
              {goal.trades > 0 ? `${Math.round(goal.win_rate * 100)}%` : "—"}
            </dd>
          </div>
          <div>
            <dt>Average R</dt>
            <dd data-paper-test-avgr>{goal.trades > 0 ? signedR(goal.avg_r) : "—"}</dd>
          </div>
          <div>
            <dt>Net</dt>
            <dd
              className={goal.net > 0 ? "tone-good" : goal.net < 0 ? "tone-bad" : ""}
              data-paper-test-net
            >
              {signedMoney(goal.net)}
            </dd>
          </div>
          <div>
            <dt>Max drawdown</dt>
            <dd data-paper-test-dd>
              {goal.trades > 0 ? `$${formatValue(goal.max_drawdown, "price", 2)}` : "—"}
            </dd>
          </div>
          <div>
            <dt>Closed trades</dt>
            <dd data-paper-test-closed>{counts.closed}</dd>
          </div>
        </dl>
      </section>

      {openRows.length > 0 ? (
        <section className="card paper-test-open" data-paper-open>
          <header className="card-header">
            <h3>Open trade</h3>
            <span className="paper-test-chip" data-paper-open-chip>
              {openRows.length === 1 ? "1 open" : `${openRows.length} open`}
            </span>
          </header>
          {openRows.map((row, index) => {
            const pct = paperOpenProgress(row);
            const riskPct = pct === null ? paperOpenRiskProgress(row) : null;
            const barPct = pct ?? riskPct;
            const barMode = pct !== null ? "target" : "risk";
            const age = paperOpenAge(row, now.getTime());
            const r = toFinite(row.r_open ?? row.r_multiple);
            const pnl = toFinite(row.unrealized ?? row.pnl_net) ?? 0;
            return (
              <div
                key={`${row.symbol}:${row.opened_ts}:${index}`}
                className="paper-open-row"
                data-paper-open-row={row.symbol}
              >
                <div className="paper-open-head">
                  <span className={`paper-test-side paper-test-side-${row.side}`}>
                    {row.symbol} {sideLabel(row.side)}
                  </span>
                  <span
                    className={pnl > 0 ? "tone-good" : pnl < 0 ? "tone-bad" : ""}
                    data-paper-open-pnl
                  >
                    {signedMoney(pnl)}
                  </span>
                  <span
                    className={r !== null && r > 0 ? "tone-good" : r !== null && r < 0 ? "tone-bad" : ""}
                    data-paper-open-r
                  >
                    {signedR(r)}
                  </span>
                </div>
                {barPct !== null ? (
                  <div
                    className={barMode === "risk" ? "paper-open-bar paper-open-bar-risk" : "paper-open-bar"}
                    role="img"
                    aria-label={
                      barMode === "target"
                        ? `Open trade progress: ${Math.round(barPct)}% from stop to target`
                        : `Open trade risk: ${Math.round(barPct)}% from stop to +1R`
                    }
                    data-paper-open-bar
                    data-paper-open-bar-mode={barMode}
                    data-paper-open-pct={Math.round(barPct)}
                  >
                    <span className="paper-open-fill" style={{ width: `${barPct}%` }} />
                    <span
                      className="paper-open-marker"
                      style={{ left: `${barPct}%` }}
                      data-paper-open-marker
                    />
                  </div>
                ) : null}
                <dl className="paper-open-levels">
                  <div>
                    <dt>Stop</dt>
                    <dd data-paper-open-stop>{formatValue(row.stop_price, "price", 2)}</dd>
                  </div>
                  <div>
                    <dt>Entry</dt>
                    <dd data-paper-open-entry>{formatValue(row.entry_price, "price", 2)}</dd>
                  </div>
                  <div>
                    <dt>Target</dt>
                    <dd data-paper-open-target>{formatValue(row.target_price, "price", 2)}</dd>
                  </div>
                </dl>
                <p className="paper-test-note" data-paper-open-line>
                  {paperOpenLine(row)}
                </p>
                {age ? (
                  <p className="paper-test-note" data-paper-open-age>
                    {age}
                  </p>
                ) : null}
                {paperOpenRisk(row, hold.initial) ? (
                  <p className="paper-test-note" data-paper-open-risk>
                    {paperOpenRisk(row, hold.initial)}
                  </p>
                ) : null}
                {paperOpenDistance(row) ? (
                  <p className="paper-test-note" data-paper-open-dist>
                    {paperOpenDistance(row)}
                  </p>
                ) : null}
              </div>
            );
          })}
        </section>
      ) : null}

      <section className="card paper-test-curve-card" data-paper-test-curve>
        <header className="card-header">
          <h3>Equity since the test started</h3>
        </header>
        <PaperEquityCurve series={series} />
        <p className="paper-test-note" data-paper-test-curve-note>
          {counts.closed > 0
            ? "Closed paper trades only, in dollars. The shadow line is the same rules on the same candles; it is not the test."
            : "No closed paper trades yet, so the test line is flat at zero. The shadow line shows how the rules would have done on the same candles; it is not the test."}
        </p>
        {holdAvailable ? (
          <p className="paper-test-hold-line" data-paper-hold-line>
            {paperHoldLine(hold)}
          </p>
        ) : null}
        {vsHold ? (
          <p className="paper-test-vs-hold" data-paper-vs-hold>
            {vsHold}
          </p>
        ) : null}
        {vsShadow ? (
          <p className="paper-test-vs-hold" data-paper-vs-shadow>
            {vsShadow}
          </p>
        ) : null}
      </section>

      {holdAvailable ? (
        <section className="card paper-test-hold" data-paper-hold>
          <header className="card-header">
            <h3>Buy and hold</h3>
            <span className="paper-test-chip" data-paper-hold-chip>
              Yardstick — not the test
            </span>
          </header>
          <p className="paper-test-shadow-note" data-paper-hold-note>
            {hold.note}
          </p>
          <dl className="paper-test-stats paper-test-stats-hold">
            <div>
              <dt>Equal weight</dt>
              <dd
                className={
                  (hold.equal_weight_pct ?? 0) > 0
                    ? "tone-good"
                    : (hold.equal_weight_pct ?? 0) < 0
                      ? "tone-bad"
                      : ""
                }
                data-paper-hold-pct
              >
                {paperHoldPct(hold)}
              </dd>
            </div>
            <div>
              <dt>Net</dt>
              <dd
                className={
                  (hold.equal_weight_net ?? 0) > 0
                    ? "tone-good"
                    : (hold.equal_weight_net ?? 0) < 0
                      ? "tone-bad"
                      : ""
                }
                data-paper-hold-net
              >
                {paperHoldNet(hold)}
              </dd>
            </div>
            <div>
              <dt>BTC</dt>
              <dd data-paper-hold-btc>{paperHoldBtc(hold)}</dd>
            </div>
            <div>
              <dt>Coins</dt>
              <dd data-paper-hold-coins>{hold.coins?.length ?? 0}</dd>
            </div>
          </dl>
          <div className="paper-test-table-wrap">
            <table className="paper-test-table">
              <thead>
                <tr>
                  <th>Coin</th>
                  <th>Start</th>
                  <th>End</th>
                  <th>Return</th>
                </tr>
              </thead>
              <tbody>
                {(hold.coins ?? []).map((coin) => {
                  const pct = toFinite(coin.return_pct) ?? 0;
                  return (
                    <tr
                      key={coin.symbol}
                      className="paper-test-row"
                      data-paper-hold-coin={coin.symbol}
                    >
                      <td>
                        <span className="paper-test-side">{coin.symbol}</span>
                      </td>
                      <td>{formatValue(coin.start_price, "price", 2)}</td>
                      <td>{formatValue(coin.end_price, "price", 2)}</td>
                      <td className={pct > 0 ? "tone-good" : pct < 0 ? "tone-bad" : ""}>
                        {pct > 0 ? "+" : ""}
                        {pct.toFixed(2)}%
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      <section className="card paper-test-trades" data-paper-test-trades>
        <header className="card-header">
          <h3>Paper trades since the test started</h3>
          <div className="paper-test-head-actions">
            <span className="paper-test-chip" data-paper-test-trades-count>
              {counts.closed} closed · {counts.open} open
            </span>
            <a
              className="btn btn-ghost paper-test-export"
              href="/api/paper-test/trades.csv"
              download="ezur-paper-test-trades.csv"
              data-paper-export
            >
              Export CSV
            </a>
          </div>
        </header>
        {closedStats ? (
          <p className="paper-test-closed-stats" data-paper-closed-stats>
            {closedStats}
          </p>
        ) : null}
        {closedExits ? (
          <p className="paper-test-closed-exits" data-paper-closed-exits>
            {closedExits}
          </p>
        ) : null}
        <div className="paper-test-trades-filter" role="group" aria-label="Filter paper trades">
          {TRADE_FILTERS.map((item) => (
            <button
              key={item.key}
              type="button"
              className={`paper-test-filter-chip${tradeFilter === item.key ? " paper-test-filter-chip-on" : ""}`}
              data-paper-trades-filter={item.key}
              aria-pressed={tradeFilter === item.key}
              onClick={() => setTradeFilter(item.key)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <TradeRows
          rows={filteredTrades}
          empty={tradeFilterEmpty}
          now={now.getTime()}
        />
      </section>

      <section
        className="card paper-test-shadow"
        data-paper-shadow
        data-paper-shadow-state={shadowAvailable ? "ready" : shadow.computing ? "computing" : "empty"}
      >
        <header className="card-header">
          <h3>Shadow of the paper test</h3>
          <span className="paper-test-shadow-chip" data-paper-shadow-chip>
            Shadow — not the test
          </span>
        </header>
        <p className="paper-test-shadow-note" data-paper-shadow-note>
          The same strategy on the same candles since the test started. It shows how the rules would
          have done while the real test waits. It never counts for the {goal.target_trades}-trade
          gate.
        </p>
        {shadowAvailable ? (
          <>
            {paperShadowWindow(shadow) ? (
              <p className="paper-test-shadow-window" data-paper-shadow-window>
                {paperShadowWindow(shadow)}
              </p>
            ) : null}
            <p className="paper-test-shadow-summary" data-paper-shadow-summary>
              {paperShadowSummary(shadow)}
            </p>
            <dl className="paper-test-stats paper-test-stats-shadow">
              <div>
                <dt>Trades</dt>
                <dd data-paper-shadow-trades>{shadow.trades ?? 0}</dd>
              </div>
              <div>
                <dt>Open</dt>
                <dd data-paper-shadow-open>{shadow.open ?? 0}</dd>
              </div>
              <div>
                <dt>Net</dt>
                <dd
                  className={
                    (shadow.net ?? 0) > 0 ? "tone-good" : (shadow.net ?? 0) < 0 ? "tone-bad" : ""
                  }
                  data-paper-shadow-net
                >
                  {paperShadowNet(shadow)}
                </dd>
              </div>
              <div>
                <dt>Profit factor</dt>
                <dd data-paper-shadow-pf>{paperShadowPf(shadow)}</dd>
              </div>
              <div>
                <dt>Win rate</dt>
                <dd data-paper-shadow-winrate>{paperShadowWinRate(shadow)}</dd>
              </div>
              <div>
                <dt>Average R</dt>
                <dd data-paper-shadow-avgr>{paperShadowAvgR(shadow)}</dd>
              </div>
            </dl>
            <TradeRows
              rows={shadowRows}
              empty="The shadow has no trades in this window yet. It fills in as new candles close."
              now={now.getTime()}
            />
            <div className="paper-test-shadow-foot">
              <span className="paper-test-shadow-stamp" data-paper-shadow-stamp>
                {shadow.computed_at ? `Computed ${formatDateTime(shadow.computed_at)}` : ""}
              </span>
              <div className="paper-test-head-actions">
                <a
                  className="btn btn-ghost paper-test-export"
                  href="/api/paper-shadow/trades.csv"
                  download="ezur-paper-shadow-trades.csv"
                  data-paper-shadow-export
                >
                  Export CSV
                </a>
                <button
                  type="button"
                  className="btn btn-ghost paper-test-shadow-refresh"
                  data-paper-shadow-refresh
                  onClick={() => void refreshShadow()}
                  disabled={shadowBusy || shadow.computing}
                >
                  {shadow.computing ? "Computing…" : shadowBusy ? "Starting…" : "Refresh shadow"}
                </button>
              </div>
            </div>
            {shadow.note ? (
              <p className="paper-test-note" data-paper-shadow-footnote>
                {shadow.note}
              </p>
            ) : null}
          </>
        ) : shadow.computing ? (
          <p className="paper-test-shadow-wait" data-paper-shadow-wait>
            Computing the shadow on the latest candles… This takes a few seconds.
          </p>
        ) : (
          <p className="paper-test-shadow-wait" data-paper-shadow-wait>
            {shadow.reason ?? "The shadow is not ready yet."}
          </p>
        )}
      </section>
    </div>
  );
}
