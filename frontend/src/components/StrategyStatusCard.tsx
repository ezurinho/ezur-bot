import { buildStrategyStatus } from "../strategyStatus";
import type {
  StrategyStatusStep,
  StrategyStepTone,
  StrategyValidation,
} from "../strategyStatus";
import type { SnapshotData } from "../types";
import { formatValue } from "../utils";

const STATUS_WORD: Record<StrategyStepTone, string> = {
  done: "cumplido",
  failed: "no cumplido",
  active: "en curso",
  waiting: "en espera",
};

function ageLabel(step: StrategyStatusStep): string | null {
  if (step.ageBars === null) return null;
  const bars = Math.max(0, step.ageBars);
  if (bars === 0) {
    if (step.tone === "done") return "cumplido esta vela";
    if (step.tone === "failed") return "sin cumplir esta vela";
    return `${STATUS_WORD[step.tone]} desde esta vela`;
  }
  const count = bars === 1 ? "1 vela" : `${bars} velas`;
  if (step.tone === "done") return `cumplido hace ${count}`;
  if (step.tone === "failed") return `sin cumplir hace ${count}`;
  return `${count} ${STATUS_WORD[step.tone]}`;
}

function changesLabel(changes: number): string {
  if (changes <= 0) return "sin cambios";
  return changes === 1 ? "1 cambio" : `${changes} cambios`;
}

interface Props {
  snapshot: SnapshotData;
  /** La vista avanzada conserva las métricas de la estrategia. */
  showMetrics?: boolean;
}

/**
 * Una fila por fase publicada por la estrategia, con sus métricas al lado en
 * la vista avanzada. La tarjeta no repite los pasos de sesión, datos, riesgo
 * ni ejecución: eso ya lo cuenta la traza de decisión. El chip de validación
 * solo resume la puerta de evidencia y enlaza al desglose de promoción.
 */
export function StrategyStatusCard({ snapshot, showMetrics = false }: Props) {
  const model = buildStrategyStatus(snapshot);
  const metrics = Object.entries(snapshot.strategy.metrics);

  return (
    <section
      className={`card strategy-status-card is-${model.badgeTone}`}
      data-strategy-status
    >
      <span className="strategy-status-glow" aria-hidden="true" />

      <header className="strategy-status-head">
        <div className="strategy-status-heading">
          <span className="strategy-status-shield" aria-hidden="true">
            <ShieldIcon />
          </span>
          <div className="strategy-status-titleblock">
            <span className="strategy-status-kicker">motor de decisión</span>
            <h3>Estado de la estrategia</h3>
            <p className="strategy-status-sub">
              {model.meta}
              {model.evaluated ? (
                <>
                  {" · evaluado "}
                  <time dateTime={model.evaluatedIso ?? undefined}>{model.evaluated}</time>
                </>
              ) : null}
            </p>
          </div>
        </div>

        <span className={`badge strategy-status-badge is-${model.badgeTone}`}>
          <i className="strategy-status-led" aria-hidden="true" />
          {model.badge}
        </span>
      </header>

      {model.validation ? <ValidationChip validation={model.validation} /> : null}

      {showMetrics && metrics.length > 0 ? (
        <div className="strategy-status-metrics" aria-label="Métricas de la estrategia">
          {metrics.map(([key, entry]) => {
            const toneClass =
              entry.tone === "good" || entry.tone === "bad" || entry.tone === "warn"
                ? `tone-${entry.tone}`
                : undefined;

            return (
              <span className="strategy-status-metric" key={key} data-metric={key}>
                <em>{entry.label}</em>
                <b className={toneClass}>
                  {formatValue(entry.value, entry.format)}
                  {entry.unit ? ` ${entry.unit}` : ""}
                </b>
              </span>
            );
          })}
        </div>
      ) : null}

      {model.steps.length > 0 ? (
        <ol className="strategy-status-rail" aria-label="Fases de la estrategia">
          {model.steps.map((step) => {
            const age = ageLabel(step);
            const changes = changesLabel(step.changes);
            const recent = step.history.slice(-3);
            const hasTracking =
              age !== null || step.changes > 0 || step.history.length > 0;

            return (
              <li
                key={step.key}
                className={`strategy-status-step is-${step.tone}`}
                data-step={step.key}
                data-tone={step.tone}
              >
                <span className="strategy-status-marker" aria-hidden="true">
                  <StatusIcon tone={step.tone} />
                  <span className="sr-only">{STATUS_WORD[step.tone]}</span>
                </span>

                <div className="strategy-status-copy">
                  <strong className="strategy-status-step-title">{step.title}</strong>
                  {step.detail ? <p className="strategy-status-detail">{step.detail}</p> : null}
                  {step.missing ? (
                    <p className="strategy-status-missing" data-strategy-missing>
                      <b>Falta:</b> {step.missing}
                    </p>
                  ) : null}
                  {hasTracking ? (
                    <p className="strategy-status-age" data-strategy-age>
                      {age ? `${age} · ` : ""}
                      {changes}
                    </p>
                  ) : null}
                  {recent.length > 1 ? (
                    <p className="strategy-status-history" data-strategy-history>
                      historial:{" "}
                      {recent.map((event, index) => (
                        <span key={`${event.status}-${event.ts ?? index}`}>
                          {index > 0 ? " → " : ""}
                          {STATUS_WORD[event.tone]}
                        </span>
                      ))}
                    </p>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      ) : (
        <p className="empty strategy-status-empty">La estrategia no publicó fases.</p>
      )}

      {model.notice ? (
        <div className="strategy-status-notice" data-strategy-notice>
          <span className="strategy-status-notice-icon" aria-hidden="true">
            <NoticeIcon />
          </span>
          <p>{model.notice}</p>
        </div>
      ) : null}
    </section>
  );
}

function ValidationChip({ validation }: { validation: StrategyValidation }) {
  const className = `badge strategy-status-badge strategy-status-validation is-${validation.tone}`;
  const content = (
    <>
      <i className="strategy-status-led" aria-hidden="true" />
      {validation.text}
    </>
  );

  return validation.href ? (
    <a className={className} href={validation.href} data-strategy-validation>
      {content}
    </a>
  ) : (
    <span className={className} data-strategy-validation>
      {content}
    </span>
  );
}

function ShieldIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
      <path d="M12 3.2l7 2.7v5.2c0 4.2-2.8 7.2-7 8.7-4.2-1.5-7-4.5-7-8.7V5.9z" />
      <path d="M8.7 12.1l2.2 2.2 4.4-4.5" />
    </svg>
  );
}

function StatusIcon({ tone }: { tone: StrategyStepTone }) {
  if (tone === "done") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M5 12.5l4.2 4.2L19 7" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  }
  if (tone === "failed") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M6.5 6.5l11 11M17.5 6.5l-11 11" strokeLinecap="round" />
      </svg>
    );
  }
  if (tone === "active") {
    return (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <circle cx="12" cy="12" r="3.4" fill="currentColor" stroke="none" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <circle cx="12" cy="12" r="7" />
    </svg>
  );
}

function NoticeIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M12 3.9l8.2 15.2H3.8z" strokeLinejoin="round" />
      <path d="M12 9v4.2" strokeLinecap="round" />
      <circle cx="12" cy="16.2" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}
