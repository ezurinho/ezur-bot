import { useStore } from "../store";
import { DispatchButton } from "../components/Controls";
import { DynamicTable, type Column } from "../components/DynamicTable";
import { PositionRiskLine } from "../components/PositionRiskLine";
import { useClock } from "../components/Sparkline";
import { ageLabel, countCap, formatDateTime, formatValue, sideLabel, toFinite } from "../utils";

type Row = Record<string, unknown>;

export function OperationsPage() {
  const { snapshot } = useStore();
  // The order age has to move while the page stays open, not only when a
  // snapshot happens to arrive.
  const tick = useClock(5_000);
  if (!snapshot) return <p className="empty">Connecting…</p>;

  const lossLimit = snapshot.risk.limits.daily_loss_limit;
  const softBrakeAt = snapshot.risk.limits.soft_brake_at;
  const openRisk = snapshot.risk.open_risk;
  const marginLeft =
    typeof lossLimit === "number" ? Math.max(0, snapshot.risk.daily_pnl + lossLimit) : null;
  // The margin above tells what has already been closed. If the open one jumps the stop, the
  // engine adds that loss today: keeping it quiet would announce a cushion that the
  // next closure is eaten at once.
  const marginAfterStop =
    marginLeft !== null && typeof openRisk === "number" ? marginLeft - openRisk : null;

  // A stop at 0 is off: saying "0" reads it as a real maximum.
  const maxTrades = countCap(snapshot.risk.limits.max_trades_per_day);

  const orderColumns: Column<Row>[] = [
    { key: "id", header: "ID" },
    { key: "symbol", header: "Instrument" },
    {
      key: "side",
      header: "Side",
      render: (row) =>
        row.side === null || row.side === undefined ? "—" : sideLabel(String(row.side)),
    },
    { key: "units", header: "Units" },
    { key: "kind", header: "Type" },
    {
      key: "price",
      header: "Price",
      // An order to market may not bring price: `Number(null)` would give 0.00.
      render: (row) => formatValue(toFinite(row.price), "price"),
    },
    {
      key: "created_ts",
      header: "Age",
      render: (row) => {
        const stamp = typeof row.created_ts === "string" ? Date.parse(row.created_ts) : NaN;
        return Number.isFinite(stamp) ? ageLabel(tick.getTime() - stamp) : "—";
      },
    },
    { key: "status", header: "State" },
    {
      key: "stop_price",
      header: "Stop",
      // Number("") and Number(" ") are 0: a blank stop is not a stop at zero.
      render: (row) => formatValue(toFinite(row.stop_price), "price"),
    },
    {
      key: "target_price",
      header: "Target",
      render: (row) => formatValue(toFinite(row.target_price), "price"),
    },
  ];

  return (
    <div className="page">
      <h2 className="page-title">Operations</h2>
      <div className="button-row">
        <DispatchButton action="close" label="Close position" />
        <DispatchButton action="cancel" label="Cancel orders" />
        <DispatchButton action="emergency" label="Emergency" />
      </div>

      <section className="card">
        <header className="card-header">
          <h3>Open position</h3>
        </header>
        {snapshot.position ? (
          <dl className="kv-panel">
            <div className="kv-row">
              <dt>Instrument</dt>
              <dd>{snapshot.position.symbol}</dd>
            </div>
            <div className="kv-row">
              <dt>Side</dt>
              <dd>{sideLabel(snapshot.position.side)}</dd>
            </div>
            <div className="kv-row">
              <dt>Units</dt>
              <dd>{snapshot.position.units}</dd>
            </div>
            <div className="kv-row">
              <dt>Entry</dt>
              <dd>{formatValue(snapshot.position.entry_price, "price")}</dd>
            </div>
            <div className="kv-row">
              <dt>Stop</dt>
              <dd>{formatValue(snapshot.position.stop_price, "price")}</dd>
            </div>
            <div className="kv-row">
              <dt>Target</dt>
              <dd>{formatValue(snapshot.position.target_price, "price")}</dd>
            </div>
            <div className="kv-row">
              <dt>Opened</dt>
              <dd>{formatDateTime(snapshot.position.opened_ts)}</dd>
            </div>
          </dl>
        ) : (
          <p className="empty">No position</p>
        )}
      </section>

      <section className="card">
        <header className="card-header">
          <h3>Orders</h3>
        </header>
        <DynamicTable
          rows={snapshot.orders as unknown as Row[]}
          columns={orderColumns}
          emptyLabel="No orders"
          rowKey={(row) => String(row.id)}
        />
      </section>

      <section className="card">
        <header className="card-header">
          <h3>Session limits</h3>
        </header>
        <dl className="kv-panel">
          <div className="kv-row">
            <dt>Trades today</dt>
            <dd>
              {typeof snapshot.day_stats.trades === "number" ? snapshot.day_stats.trades : "—"}
              {maxTrades !== null ? ` / ${maxTrades}` : "· Uncapped"}
            </dd>
          </div>
          <div className="kv-row">
            <dt>P&L of the day</dt>
            <dd
              className={
                snapshot.risk.daily_pnl > 0
                  ? "tone-good"
                  : snapshot.risk.daily_pnl < 0
                    ? "tone-bad"
                    : ""
              }
            >
              {formatValue(snapshot.risk.daily_pnl, "price")}
            </dd>
          </div>
          <div className="kv-row">
            <dt>Open risk</dt>
            <dd>
              <div>{formatValue(snapshot.risk.open_risk, "price")}</div>
              <PositionRiskLine
                openRisk={snapshot.risk.open_risk}
                equity={snapshot.risk.equity}
                configuredPct={snapshot.risk.limits.risk_per_trade_pct}
                className="muted small"
              />
            </dd>
          </div>
          {typeof lossLimit === "number" && marginLeft !== null ? (
            <>
              <div className="kv-row">
                <dt>Maximum loss of the day</dt>
                {/* The snapshot sends the magnitude (750, not −750): the sign here
                    It would be another convention and the same figure would be denied. */}
                <dd>{formatValue(lossLimit, "price")}</dd>
              </div>
              <div className="kv-row">
                <dt>Margin before stopping opening</dt>
                <dd className={marginLeft <= 0 ? "tone-bad" : ""}>
                  {formatValue(marginLeft, "price")}
                </dd>
              </div>
              {snapshot.position && marginAfterStop !== null && openRisk > 0 ? (
                <div className="kv-row">
                  <dt>Margin if open stop is triggered</dt>
                  <dd className={marginAfterStop <= 0 ? "tone-bad" : ""}>
                    {formatValue(marginAfterStop, "price")}
                  </dd>
                </div>
              ) : null}
              {typeof softBrakeAt === "number" ? (
                <div className="kv-row">
                  <dt>Soft brake (half size)</dt>
                  <dd>{formatValue(softBrakeAt, "price")}</dd>
                </div>
              ) : null}
            </>
          ) : null}
        </dl>
        {snapshot.position && marginAfterStop !== null && openRisk > 0 ? (
          <p className="muted small">
            Open risk measures the loss if the stop is executed; does not include commissions
            nor slippage, alas, the real margin may be somewhat below.
          </p>
        ) : null}
      </section>
    </div>
  );
}