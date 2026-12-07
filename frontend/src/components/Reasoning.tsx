import { buildReasoning } from "../reasoning";
import type { Reasoning as ReasoningModel, StepStatus } from "../reasoning";
import type { SnapshotData } from "../types";

const ICON: Record<StepStatus, string> = {
  pass: "✓",
  fail: "✗",
  warn: "!",
  idle: "·",
};

const STATUS_WORD: Record<StepStatus, string> = {
  pass: "cumple",
  fail: "no cumple",
  warn: "a medias",
  idle: "no data",
};

/** The base badge already has a border, background and typography; It just sets the tone. */
const TONE_BADGE: Record<ReasoningModel["tone"], string> = {
  good: "badge tone-good",
  warn: "badge tone-warn",
  bad: "badge tone-bad",
  neutral: "badge",
};

/**
 * The reasoning card: the decision, why and what was not done.
 *
 * It is the pattern used by the agents who publish their trace - decision, gate
 * risk with PASS/FAIL, explicit veto—with a deliberate difference: not here
 * there are no phrases generated. Each line can be traced to a field in the
 * snapshot, and that is why the label says "deterministic" instead of pretending a model.
 *
 * The block text lives here and not in the notice above: two identical sentences
 * followed are read as a failure. The notice stays with what only he knows
 *—when was the last rejection and what does it unlock—and this card with the reason.
 */
export function Reasoning({ snapshot }: { snapshot: SnapshotData }) {
  const { tone, headline, verdict, conviction, steps, veto } = buildReasoning(snapshot);

  return (
    <section className={`card reasoning tone-border-${tone}`} data-reasoning data-tone={tone}>
      <header className="card-header">
        <h3>Razonamiento</h3>
        <span className="reasoning-tags">
          <span className={TONE_BADGE[tone]}>{headline}</span>
          <span
            className="badge"
            title="No language model: each sentence comes from a snapshot field"
          >
            determinista
          </span>
        </span>
      </header>

      <p className="reasoning-verdict" data-reasoning-verdict>
        {verdict}
      </p>

      {conviction ? (
        <div className="conviction" data-conviction={conviction.label}>
          <span className="hud-label">conviction of the cue</span>
          <span className="conviction-track" aria-hidden="true">
            <span
              className="conviction-fill"
              style={{ width: `${Math.max(4, Math.min(100, conviction.value * 100))}%` }}
            />
          </span>
          <span className="conviction-word">
            {conviction.label} · {(conviction.value * 100).toFixed(0)} %
          </span>
        </div>
      ) : null}

      <ol className="reasoning-steps" data-reasoning-steps>
        {steps.map((step) => (
          <li key={step.key} className={`reasoning-step step-${step.status}`} data-step={step.key}>
            <span className="reasoning-icon" aria-hidden="true">
              {ICON[step.status]}
            </span>
            <span className="reasoning-label">
              {step.label}
              <span className="sr-only">: {STATUS_WORD[step.status]}</span>
            </span>
            <span className="reasoning-detail">{step.detail}</span>
          </li>
        ))}
      </ol>

      {veto ? (
        <p className="reasoning-veto" data-reasoning-veto>
          {veto}
        </p>
      ) : null}
    </section>
  );
}