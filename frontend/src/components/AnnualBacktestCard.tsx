import { useEffect, useState } from "react";
import { api, type AnnualBacktestResponse, type AnnualYearRow } from "../api";

function money(value: number): string {
  if (!Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}$${Math.abs(value).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

function pct(value: number, digits = 2): string {
  if (!Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(digits)}%`;
}

function tone(value: number): string {
  return value > 0 ? "good" : value < 0 ? "bad" : "";
}

function day(iso: string | null | undefined): string {
  return iso ? iso.slice(0, 10) : "—";
}

/**
 * Annual backtest card: the default preset over the bundled swap 4h history,
 * one row per calendar year. Reads the saved report on mount; the button runs
 * the backtest again (about half a minute) and saves the new report.
 */
export function AnnualBacktestCard() {
  const [data, setData] = useState<AnnualBacktestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const next = await api.annualBacktest?.();
        if (alive && next?.available) setData(next);
      } catch {
        // A missing report is not an error: the card offers the run button.
      } finally {
        if (alive) setLoaded(true);
      }
    };
    void load();
    return () => {
      alive = false;
    };
  }, []);

  const run = async () => {
    if (busy || typeof api.runAnnualBacktest !== "function") return;
    setBusy(true);
    setError(null);
    try {
      const next = await api.runAnnualBacktest();
      if (next?.available) setData(next);
      else setError("the annual backtest returned no report");
    } catch (cause) {
      setError(
        cause instanceof Error && cause.message
          ? cause.message
          : "the annual backtest did not run",
      );
    } finally {
      setBusy(false);
    }
  };

  const years: AnnualYearRow[] = data?.years ?? [];
  const total = data?.total;
  const average = data?.average;
  const range =
    data?.window?.start && data?.window?.end
      ? `${day(data.window.start)} → ${day(data.window.end)}`
      : "swap 4h";

  return (
    <section
      className="card backtest-card annual-card"
      data-annual-backtest
      data-state={data ? "ready" : busy ? "running" : "empty"}
      aria-label="annual backtest"
    >
      <header className="backtest-head">
        <h3>annual backtest</h3>
        <span className="chip">{data?.primary ? `${data.primary} · saved profile` : "saved profile"}</span>
        <span className="backtest-range">{range}</span>
      </header>
      <p className="muted small" data-annual-dataset>
        Bundled swap file: {data?.dataset?.name ?? "BTC-USDT-SWAP_4h.csv"}. The presets and
        the research note use OKX spot 4h files, so their numbers differ a little.
      </p>

      {data && total && average ? (
        <>
          <div className="backtest-kpis" data-annual-kpis>
            <div className="backtest-kpi">
              <span className="muted small">Average per year</span>
              <strong className={tone(average.pnl_net)} data-annual-average>
                {money(average.pnl_net)} · {pct(average.return_pct)}
              </strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">CAGR</span>
              <strong className={tone(average.cagr_pct)}>{pct(average.cagr_pct)}</strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">Total</span>
              <strong className={tone(total.pnl_net)}>
                {money(total.pnl_net)} · {pct(total.return_pct)}
              </strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">Trades</span>
              <strong>{total.trades}</strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">Win rate</span>
              <strong>{(total.win_rate * 100).toFixed(1)}%</strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">Profit factor</span>
              <strong>{total.profit_factor.toFixed(2)}</strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">Max drawdown</span>
              <strong className="bad">
                {money(-total.max_drawdown)} · {total.max_drawdown_pct.toFixed(2)}%
              </strong>
            </div>
            <div className="backtest-kpi">
              <span className="muted small">Losing years</span>
              <strong>
                {data.losing_years && data.losing_years.length > 0
                  ? data.losing_years.join(", ")
                  : "none"}
              </strong>
            </div>
          </div>

          <div className="annual-table-wrap">
            <table className="backtest-years" data-annual-years>
              <thead>
                <tr>
                  <th>Year</th>
                  <th>Trades</th>
                  <th>Win %</th>
                  <th>PF</th>
                  <th>Net $</th>
                  <th>Return %</th>
                  <th>Max DD</th>
                </tr>
              </thead>
              <tbody>
                {years.map((row) => (
                  <tr key={row.year} data-annual-year={row.year}>
                    <td>{row.year}</td>
                    <td>{row.trades}</td>
                    <td>{(row.win_rate * 100).toFixed(1)}%</td>
                    <td>{row.profit_factor.toFixed(2)}</td>
                    <td className={tone(row.pnl_net)}>{money(row.pnl_net)}</td>
                    <td className={tone(row.return_pct)}>{pct(row.return_pct)}</td>
                    <td>
                      {money(-row.max_drawdown)} · {row.max_drawdown_pct.toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {data.monte_carlo?.return_pct ? (
            <div className="annual-monte-carlo" data-annual-monte-carlo>
              <span className="muted small">
                Monte Carlo, {data.monte_carlo.runs} runs of {data.monte_carlo.trades_per_year}{" "}
                trades at {data.monte_carlo.risk_pct}% risk:
              </span>{" "}
              <strong>
                one-year return {pct(data.monte_carlo.return_pct.p5)} to{" "}
                {pct(data.monte_carlo.return_pct.p95)}, median{" "}
                {pct(data.monte_carlo.return_pct.median)}
              </strong>
              {" · "}
              <span>
                losing year {((data.monte_carlo.chance_losing_year ?? 0) * 100).toFixed(0)}% ·
                drawdown over 20%{" "}
                {((data.monte_carlo.chance_drawdown_over_20 ?? 0) * 100).toFixed(0)}% · median
                drawdown {data.monte_carlo.max_drawdown_pct?.median.toFixed(1)}%
              </span>
            </div>
          ) : null}

          <div className="backtest-foot">
            <span>
              {data.strategy?.id} · {data.risk_per_trade_pct}% risk · break-even{" "}
              {data.breakeven_at_r}R · {data.fee_taker_bps} bps fee · {data.dataset?.name}
            </span>
            <button
              type="button"
              className="btn btn-ghost"
              data-annual-run
              disabled={busy}
              onClick={() => void run()}
            >
              {busy ? "Running…" : "Run again"}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="muted small" data-annual-empty>
            {loaded
              ? "No annual backtest yet. Run the default preset over the bundled swap 4h history (2020 → 2026)."
              : "Reading the annual backtest…"}
          </p>
          <div className="backtest-foot">
            <span>BTC 4h · break-even 1R · 0.5% risk · real fees</span>
            <button
              type="button"
              className="btn btn-start"
              data-annual-run
              disabled={busy}
              onClick={() => void run()}
            >
              {busy ? "Running the annual backtest…" : "Run annual backtest"}
            </button>
          </div>
        </>
      )}

      {error ? (
        <p className="tone-bad small" data-annual-error>
          {error}
        </p>
      ) : null}
    </section>
  );
}
