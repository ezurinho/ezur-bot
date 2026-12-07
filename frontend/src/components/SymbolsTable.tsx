import type { Instrument, Quote } from "../types";
import { formatValue } from "../utils";

interface Props {
  instruments: Instrument[];
  quotes: Record<string, Quote>;
}

export function SymbolsTable({ instruments, quotes }: Props) {
  if (instruments.length === 0) {
    return <p className="empty">No instruments configured</p>;
  }
  return (
    <table className="symbols-table">
      <thead>
        <tr>
          <th>Instrument</th>
          <th>Role</th>
          <th>Last</th>
          <th>Chg.</th>
        </tr>
      </thead>
      <tbody>
        {instruments.map((instrument) => {
          const quote = quotes[instrument.symbol];
          const change = quote?.change_pct ?? null;
          // Without change there is no color: green at 0.00% is read as an increase.
          const tone =
            change === null || change === 0 ? "neutral" : change > 0 ? "good" : "bad";
          return (
            <tr key={instrument.symbol} data-symbol={instrument.symbol}>
              <td>{instrument.symbol}</td>
              <td>{instrument.role}</td>
              <td>
                {formatValue(quote?.last ?? null, "price", instrument.decimals)}{""}
                <small>{instrument.currency}</small>
              </td>
              <td className={`tone-${tone}`}>
                {/* The decimals of the price are not those of the percentage: with 0
                    decimals, 0.4% would be read as “0%”. */}
                {formatValue(change, "pct")}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}