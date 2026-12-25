import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { PaperEquityCurve, type EquitySeries } from "../components/PaperEquityCurve";
import { useClock } from "../components/Sparkline";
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
  paperHoldBtc,
  paperHoldLine,
  paperHoldNet,
  paperHoldPct,
  paperShadowAvgR,
  paperShadowNet,
  paperShadowPf,
  paperShadowSummary,
  paperShadowWinRate,
  paperShadowWindow,
  paperTestCounts,
  signedMoney,
  signedR,
} from "../paperTest";
import { useStore } from "../store";
import type { PaperBuyHoldInfo, PaperShadowInfo, PaperTestInfo, PaperTestTrade } from "../types";
import { formatDateTime, formatValue, sideLabel, toFinite } from "../utils";

const EMPTY_SHADOW: PaperShadowInfo = { available: false, computing: false };
const EMPTY_HOLD: PaperBuyHoldInfo = { available: false };

function TradeRows({ rows, empty }: { rows: PaperTestTrade[]; empty: string }) {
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
  const shadow = data.shadow ?? EMPTY_SHADOW;
  const shadowAvailable = Boolean(shadow.available);
  const shadowRows = shadow.rows ?? [];
  const hold = data.buy_hold ?? EMPTY_HOLD;
  const holdAvailable = Boolean(hold.available);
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
        <span
          className={`home-paper-goal-chip home-paper-goal-chip-${status.key}`}
          data-paper-test-status-word
        >
          {status.word}
        </span>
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
        <TradeRows
          rows={data.trades ?? []}
          empty="No paper trades since the test started yet. Opens and closes show here as they happen."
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
