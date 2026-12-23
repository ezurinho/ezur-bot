import { useEffect, useState } from "react";
import { api, type PortfolioResponse } from "../api";

function money(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return `${sign}$${Math.abs(value).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

function pct(value: number, digits = 1): string {
  if (!Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${value.toFixed(digits)}%`;
}

function tone(value: number): string {
  return value > 0 ? "tone-good" : value < 0 ? "tone-bad" : "";
}

/**
 * Equal-risk portfolio replay measured in round 0.2.76: the closed books of
 * the passing coins on one shared account. It is a stress map, not a live
 * portfolio engine, and the card says so.
 */
export function PortfolioCard() {
  const [data, setData] = useState<PortfolioResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .portfolio()
      .then((payload) => {
        if (alive && payload?.available) setData(payload);
      })
      .catch(() => {
        if (alive) setError("could not read the portfolio replay");
      });
    return () => {
      alive = false;
    };
  }, []);

  const variants = data?.variants ?? [];
  const coins = data?.coins ?? [];
  const walk = data?.walk_forward_coins;

  return (
    <section className="card portfolio-card" data-portfolio aria-label="portfolio replay">
      <header className="backtest-head">
        <h3>portfolio replay</h3>
        <span className="chip">{data?.passing?.length ?? 0} passing coins</span>
        <span className="backtest-range">OKX spot 4h · 1% risk · 25,000 USDT start</span>
      </header>
      <p className="muted small" data-portfolio-note>
        {data?.note ??
          "One shared account over the closed books of the passing coins. The engine still trades one symbol at a time."}
      </p>
      {error ? <p className="tone-bad small">{error}</p> : null}
      {variants.length === 0 ? (
        <p className="muted small">Reading the portfolio replay…</p>
      ) : (
        <>
          <div className="portfolio-scroll">
            <table className="symbols-table" data-portfolio-table>
              <thead>
                <tr>
                  <th>Variant</th>
                  <th>Trades</th>
                  <th>PF</th>
                  <th>Avg / year</th>
                  <th>CAGR</th>
                  <th>Max DD</th>
                  <th>Peak DD</th>
                  <th>Losing years</th>
                  <th>Capital for 24k/yr</th>
                </tr>
              </thead>
              <tbody>
                {variants.map((variant) => (
                  <tr key={variant.id} data-portfolio-variant={variant.id}>
                    <td>
                      <strong>{variant.name}</strong>
                      <div className="muted small">{variant.summary}</div>
                    </td>
                    <td>{variant.trades.toLocaleString("en-US")}</td>
                    <td>{variant.profit_factor.toFixed(2)}</td>
                    <td className={tone(variant.avg_year)}>{money(variant.avg_year)}</td>
                    <td className={tone(variant.cagr_pct)}>{pct(variant.cagr_pct)}</td>
                    <td>{variant.max_drawdown_pct.toFixed(1)}%</td>
                    <td>{variant.peak_drawdown_pct.toFixed(1)}%</td>
                    <td>
                      {variant.losing_years.length === 0
                        ? "none"
                        : variant.losing_years.join(", ")}
                    </td>
                    <td>
                      {variant.capital_for_24k
                        ? `$${variant.capital_for_24k.toLocaleString("en-US", {
                            maximumFractionDigits: 0,
                          })}`
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h4 className="portfolio-subtitle">passing coins (balanced rules, own account)</h4>
          <div className="portfolio-scroll">
            <table className="symbols-table" data-portfolio-coins>
              <thead>
                <tr>
                  <th>Coin</th>
                  <th>Trades</th>
                  <th>Win %</th>
                  <th>PF</th>
                  <th>Net</th>
                  <th>Max DD</th>
                  <th>Avg / year</th>
                  <th>CAGR</th>
                  <th>Losing years</th>
                </tr>
              </thead>
              <tbody>
                {coins.map((coin) => (
                  <tr key={coin.symbol} data-portfolio-coin={coin.symbol}>
                    <td>
                      <strong>{coin.symbol}</strong>
                    </td>
                    <td>{coin.trades}</td>
                    <td>{(coin.win_rate * 100).toFixed(1)}%</td>
                    <td>{coin.profit_factor.toFixed(2)}</td>
                    <td className={tone(coin.pnl_net)}>{money(coin.pnl_net)}</td>
                    <td>{coin.max_drawdown_pct.toFixed(1)}%</td>
                    <td className={tone(coin.avg_year)}>{money(coin.avg_year)}</td>
                    <td className={tone(coin.cagr_pct)}>{pct(coin.cagr_pct)}</td>
                    <td>
                      {coin.losing_years.length === 0 ? "none" : coin.losing_years.join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {walk ? (
            <>
              <h4 className="portfolio-subtitle">walk-forward coin list (prior years only)</h4>
              <p className="muted small" data-portfolio-walk-note>
                At each year the list uses only the trades closed before that year. Compounded
                on one account: {money(walk.total_pnl)} ({pct(walk.return_pct)} over{" "}
                {walk.years} years, {pct(walk.cagr_pct)} a year). The first years have no
                trades because the bar asks for 100 closed trades and no coin had them yet.
              </p>
              <div className="portfolio-scroll">
                <table className="symbols-table" data-portfolio-walk>
                  <thead>
                    <tr>
                      <th>Year</th>
                      <th>Passing coins</th>
                      <th>Trades</th>
                      <th>Net</th>
                      <th>PF</th>
                    </tr>
                  </thead>
                  <tbody>
                    {walk.rows.map((row) => (
                      <tr key={row.year} data-portfolio-walk-year={row.year}>
                        <td>{row.year}</td>
                        <td>{row.passing.length === 0 ? "none" : row.passing.join(", ")}</td>
                        <td>{row.trades}</td>
                        <td className={tone(row.pnl)}>{money(row.pnl)}</td>
                        <td>{row.profit_factor > 0 ? row.profit_factor.toFixed(2) : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </>
      )}
    </section>
  );
}
