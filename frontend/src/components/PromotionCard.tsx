import type { Promotion, PromotionCheck } from "../types";
import { formatDateTime } from "../utils";

const GATE_LABELS: Record<string, string> = {
  evidencia_de_la_strategy: "Evidence of the strategy",
  evidencia_de_la_configuracion: "Configuration evidence",
  corrida_completa_hasta_el_corte: "Full run until the cut",
  pf_fuera_de_muestra: "FP out of sample",
  operaciones_fuera_de_muestra: "Out-of-sample operations",
  coste_por_operacion: "Cost per operation",
  pf_con_coste_duplicado: "PF with doubled cost",
  pbo_del_ciclo: "Cycle PBO",
  dsr_del_ciclo: "Cycle DSR",
};

export function gateLabel(name: string): string {
  // The table covers the gates this build knows. A gate added by the cycle must
  // still read as words: removing the underscores glued it into one token.
  return GATE_LABELS[name] ?? name.replace(/_/g, " ");
}

/** How many published gates are red, for the card header. */
export function gateSummary(failed: number, total: number): string | null {
  if (total <= 0 || failed <= 0) return null;
  return `${failed} of ${total} gates in red`;
}

function decimal(value: number | null | undefined, digits = 3): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function percent(value: number | null | undefined): string {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${value.toLocaleString(undefined, { maximumFractionDigits: 4 })} %`;
}

function checkValue(value: PromotionCheck["value"]): string {
  if (typeof value === "number") {
    return value.toLocaleString(undefined, { maximumFractionDigits: 4 });
  }
  return value ?? "—";
}

export function PromotionCard({
  promotion,
  compact = false,
}: {
  promotion: Promotion | null;
  compact?: boolean;
}) {
  if (!promotion) {
    return (
      <section className="card promotion-card" data-promotion="none">
        <header className="card-header">
          <h3>Promotion</h3>
          <span className="badge">without demanding</span>
        </header>
        <p className="empty">
          This profile does not declare a promotion gate: there is no PBO, DSR or WFA that
          teach.
        </p>
      </section>
    );
  }

  const checks = promotion.checks ?? [];
  const failed = checks.filter((check) => !check.passed);
  const blockingName = promotion.blocking_gate ?? failed[0]?.name ?? null;
  const blocking = failed.find((check) => check.name === blockingName) ?? failed[0] ?? null;
  const blockingDetail = promotion.blocking_detail ?? blocking?.reason ?? null;
  const reduced = !promotion.passed && promotion.mode === "reduce";
  const pboCheck = checks.find((check) => check.name === "pbo_del_ciclo");
  const dsrCheck = checks.find((check) => check.name === "dsr_del_ciclo");
  const status = promotion.passed ? "promoted" : reduced ? "reduced" : "blocked";
  const badgeClass = promotion.passed
    ? "badge badge-running"
    : reduced
      ? "badge badge-paused"
      : "badge badge-error";
  const factor =
    typeof promotion.size_factor === "number" ? percent(promotion.size_factor * 100) : null;
  const summary = gateSummary(failed.length, checks.length);

  const statusText = promotion.passed
    ? "The door is approved: the bot can use the full risk."
    : reduced
      ? `The gate is not approved: size is reduced to ${factor ?? "—"} of the configured risk.`
      : "The door is not approved: the bot does not start with this cycle.";

  // The basic view preserves the door and the motif, not the technical breakdown:
  // PBO, DSR, WFA and the full cycle live in the advanced view.
  if (compact) {
    return (
      <section
        id="promotion"
        className="card promotion-card compact"
        data-promotion={promotion.passed ? "passed" : "blocked"}
        data-promotion-compact="true"
      >
        <header className="card-header">
          <div>
            <h3>Promotion</h3>
            <span className="muted small">
              {promotion.candidate ? `Candidate ${promotion.candidate} · ` : ""}
              Cycle risk gate
            </span>
          </div>
          <span className={badgeClass}>{status}</span>
        </header>

        <p className={promotion.passed ? "tone-good small" : "tone-warn small"}>
          {statusText}
        </p>

        {summary ? (
          <span className="muted small" data-promotion-summary>
            {summary}
          </span>
        ) : null}

        {failed.length > 0 && blocking ? (
          <p className="promotion-gate-detail" data-promotion-blocking>
            <span className="muted small">Blocking:</span>{""}
            <b>{gateLabel(blocking.name)}</b>{""}
            <span className="mono">{checkValue(blocking.value)}</span>
            {blocking.threshold ? (
              <span className="muted small"> {blocking.threshold}</span>
            ) : null}
          </p>
        ) : null}

        {failed.length > 1 ? (
          <span className="muted small" data-promotion-more>
            {failed.length - 1} more in red
          </span>
        ) : null}

        <div className="promotion-size">
          <span className="muted small">Configured risk</span>
          <strong className="mono">{percent(promotion.configured_risk_pct)}</strong>
          <span className="muted small">→ effective</span>
          <strong className={`mono ${reduced ? "tone-bad" : "tone-good"}`}>
            {percent(promotion.effective_risk_pct)}
          </strong>
          {factor ? <span className="muted small">· factor {factor}</span> : null}
        </div>

        <span className="muted small">The full breakdown is in the advanced view.</span>
      </section>
    );
  }

  return (
    <section
      id="promotion"
      className={`card promotion-card${compact ? "compact" : ""}`}
      data-promotion={promotion.passed ? "passed" : "blocked"}
    >
      <header className="card-header">
        <div>
          <h3>Promotion</h3>
          <span className="muted small">
            {promotion.candidate ? `Candidate ${promotion.candidate} · ` : ""}
            PBO · DSR · WFA of the cycle used by the profile
            {summary ? ` · ${summary}` : ""}
          </span>
        </div>
        <span className={badgeClass}>{status}</span>
      </header>

      <p className={promotion.passed ? "tone-good small" : "tone-warn small"}>
        {statusText}
      </p>

      <div className="promotion-metrics">
        <div className="promotion-metric">
          <span className="promotion-metric-label">PBO</span>
          <strong
            className={`promotion-metric-value ${
              pboCheck ? (pboCheck.passed ? "tone-good" : "tone-bad") : ""
            }`}
          >
            {decimal(promotion.pbo, 3)}
          </strong>
          <span className="promotion-metric-foot">
            {promotion.pbo_threshold ?? "no threshold"}
          </span>
        </div>
        <div className="promotion-metric">
          <span className="promotion-metric-label">DSR</span>
          <strong
            className={`promotion-metric-value ${
              dsrCheck ? (dsrCheck.passed ? "tone-good" : "tone-bad") : ""
            }`}
          >
            {decimal(promotion.dsr, 3)}
          </strong>
          <span className="promotion-metric-foot">
            {promotion.dsr_threshold ?? "no threshold"}
          </span>
        </div>
        <div className="promotion-metric">
          <span className="promotion-metric-label">WFA · OOS</span>
          <strong className="promotion-metric-value">
            {typeof promotion.wfa_oos_trades === "number"
              ? promotion.wfa_oos_trades.toLocaleString()
              : "—"}
          </strong>
          <span className="promotion-metric-foot">
            {typeof promotion.wfa_folds === "number"
              ? `${promotion.wfa_folds} folds`
              : "no folds"}
            {typeof promotion.wfa_pf === "number"
              ? ` · PF ${decimal(promotion.wfa_pf, 3)}`
              : ""}
          </span>
        </div>
      </div>

      {failed.length > 0 ? (
        <div className="promotion-gates">
          <span className="promotion-gates-title">Doors in red</span>
          <ul className="promotion-gate-list">
            {failed.map((check) => (
              <li key={check.name} className={check.name === blockingName ? "is-blocking" : ""}>
                <span className="promotion-gate-name">{gateLabel(check.name)}</span>
                <span className="mono">{checkValue(check.value)}</span>
                <span className="muted small">{check.threshold ?? ""}</span>
                {check.name === blockingName ? (
                  <span className="badge badge-error">blocked</span>
                ) : null}
              </li>
            ))}
          </ul>
          {blockingDetail ? <p className="promotion-gate-detail">{blockingDetail}</p> : null}
        </div>
      ) : null}

      <div className="promotion-size">
        <span className="muted small">Configured risk</span>
        <strong className="mono">{percent(promotion.configured_risk_pct)}</strong>
        <span className="muted small">→ effective</span>
        <strong className={`mono ${reduced ? "tone-bad" : "tone-good"}`}>
          {percent(promotion.effective_risk_pct)}
        </strong>
        {factor ? <span className="muted small">· factor {factor}</span> : null}
      </div>

      <span className="promotion-cycle" title={promotion.cycle_path ?? undefined}>
        Ciclo {promotion.cycle_id ?? "no id"} ·{""}
        {promotion.cycle_generated_at
          ? formatDateTime(promotion.cycle_generated_at)
          : "undated"}
      </span>
    </section>
  );
}