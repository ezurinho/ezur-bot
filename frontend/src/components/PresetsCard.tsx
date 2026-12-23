import { useEffect, useState } from "react";
import { api } from "../api";
import { useToast } from "../toast";

type Preset = Awaited<ReturnType<typeof api.presets>>["presets"][number];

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
 * Strategy presets measured on the bundled OKX 4h history. Applying one goes
 * through the same validated config path as the configuration form.
 */
export function PresetsCard() {
  const { push } = useToast();
  const [presets, setPresets] = useState<Preset[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .presets()
      .then((payload) => {
        if (alive) setPresets(payload.presets ?? []);
      })
      .catch(() => {
        if (alive) setError("could not read the presets");
      });
    return () => {
      alive = false;
    };
  }, []);

  const apply = async (preset: Preset) => {
    if (busy) return;
    setBusy(preset.id);
    setError(null);
    try {
      await api.applyPreset(preset.id);
      push({ title: `Preset applied: ${preset.name}`, tone: "good" });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "the preset did not apply");
    } finally {
      setBusy(null);
    }
  };

  return (
    <section className="card presets-card" data-presets aria-label="strategy presets">
      <header className="backtest-head">
        <h3>strategy presets</h3>
        <span className="chip">measured 2020 → 2026</span>
        <span className="backtest-range">OKX spot 4h · 5 bps · 1 tick · 25,000 USDT start</span>
      </header>
      <p className="muted small">
        Each preset is a full patch of strategy, risk and funding. The numbers are the
        measured backtest over 2020-01-01 → 2026-12-01 (the sealed holdout is not touched).
        Capital for 24k/year is the starting capital that would have averaged 24,000 USDT a
        year at the same percent risk.
      </p>
      {error ? <p className="tone-bad">{error}</p> : null}
      {presets.length === 0 ? (
        <p className="muted small">Reading the presets…</p>
      ) : (
        <div className="presets-scroll">
        <table className="symbols-table" data-presets-table>
          <thead>
            <tr>
              <th>Preset</th>
              <th>Risk</th>
              <th>Avg / year</th>
              <th>Total</th>
              <th>Max DD</th>
              <th>Losing years</th>
              <th>Capital for 24k/yr</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {presets.map((preset) => (
              <tr key={preset.id} data-preset={preset.id}>
                <td>
                  <strong>{preset.name}</strong>
                  <div className="muted small">{preset.summary}</div>
                </td>
                <td>{preset.risk_pct}%</td>
                <td className={tone(preset.measured.avg_year)}>
                  {money(preset.measured.avg_year)}
                  <div className="muted small">{pct(preset.measured.cagr_pct)} CAGR</div>
                </td>
                <td className={tone(preset.measured.pnl_net)}>
                  {money(preset.measured.pnl_net)}
                  <div className="muted small">{pct(preset.measured.return_pct)}</div>
                </td>
                <td>
                  {money(-preset.measured.max_drawdown)}
                  <div className="muted small">{preset.measured.max_drawdown_pct.toFixed(1)}%</div>
                </td>
                <td>
                  {preset.measured.losing_years.length === 0
                    ? "none"
                    : preset.measured.losing_years.join(", ")}
                </td>
                <td>
                  {preset.measured.capital_for_24k
                    ? `$${preset.measured.capital_for_24k.toLocaleString("en-US", {
                        maximumFractionDigits: 0,
                      })}`
                    : "—"}
                </td>
                <td>
                  <button
                    type="button"
                    className="btn"
                    disabled={busy !== null}
                    onClick={() => void apply(preset)}
                    data-apply-preset={preset.id}
                  >
                    {busy === preset.id ? "Applying…" : "Apply"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
    </section>
  );
}
