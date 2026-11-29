import { useEffect, useId, useRef, useState } from "react";
import "../neural-graph.css";
import type { Reasoning, StepStatus } from "../reasoning";

const MARK: Record<StepStatus, string> = {
  pass: "✓",
  ready: "✓",
  fail: "✗",
  warn: "!",
  idle: "·",
};

const STATUS_LABEL: Record<StepStatus, string> = {
  pass: "cumple",
  ready: "listo",
  fail: "no cumple",
  warn: "a medias",
  idle: "en espera",
};

const STATUS_ORDER: StepStatus[] = ["pass", "ready", "warn", "fail", "idle"];
const BRAIN_ART = "/brain-lateral.svg";

type Region = {
  key: string;
  label: string;
  role: string;
  x: number;
  y: number;
  halo: number;
  labelPosition?: "above";
};

/**
 * Coordenadas sobre la lámina lateral (viewBox 50 130 1100 950).
 * La lámina es `public/brain-lateral.svg`: dibujo anatómico de dominio público
 * (Wikimedia Commons, CC0), recortado al encuadre del cerebro.
 */
const REGIONS: Region[] = [
  { key: "data", label: "datos", role: "entrada", x: 380, y: 560, halo: 32 },
  { key: "session", label: "sesión", role: "estado", x: 455, y: 775, halo: 30 },
  { key: "strategy", label: "estrategia", role: "decisión", x: 505, y: 365, halo: 36, labelPosition: "above" },
  { key: "signal", label: "señal", role: "núcleo", x: 650, y: 555, halo: 33 },
  { key: "risk", label: "riesgo", role: "control", x: 805, y: 655, halo: 32 },
  { key: "execution", label: "ejecución", role: "salida", x: 880, y: 430, halo: 34 },
];

const EDGES = [
  { from: "data", to: "strategy", d: "M 394 542 C 430 500 458 432 485 392" },
  { from: "session", to: "strategy", d: "M 470 758 C 498 648 505 490 505 402" },
  { from: "strategy", to: "signal", d: "M 530 392 C 572 438 615 505 638 536" },
  { from: "strategy", to: "risk", d: "M 532 388 C 625 442 743 570 790 632" },
  { from: "signal", to: "execution", d: "M 676 542 C 742 508 815 470 854 452" },
  { from: "risk", to: "execution", d: "M 827 640 C 854 586 866 505 872 462" },
] as const;

/**
 * Dendritas locales: no son pasos nuevos ni conexiones que el motor no haga.
 * Son textura de la región y llevan su mismo estado.
 */
const SATELLITES = REGIONS.flatMap((region, regionIndex) =>
  Array.from({ length: 5 }, (_, index) => {
    const angle = (index / 5) * Math.PI * 2 + regionIndex * 0.62;
    const radius = 32 + (index % 3) * 10;
    const x = region.x + Math.cos(angle) * radius * 1.15;
    const y = region.y + Math.sin(angle) * radius * 0.9;
    const midX = (region.x + x) / 2 + Math.cos(angle + Math.PI / 2) * 10;
    const midY = (region.y + y) / 2 + Math.sin(angle + Math.PI / 2) * 10;
    return {
      key: `${region.key}-satellite-${index}`,
      region: region.key,
      x,
      y,
      r: 1.15 + (index % 3) * 0.5,
      delay: -(regionIndex * 0.7 + index * 0.4),
      dendrite: `M ${region.x} ${region.y} Q ${midX} ${midY} ${x} ${y}`,
    };
  }),
);

/**
 * La red de decisión no es un modelo: es la traza determinista del motor,
 * dibujada sobre una lámina anatómica. Cada región sale de `buildReasoning` y
 * cada vía conecta pasos que realmente se evalúan en ese orden. El estado
 * también va escrito (✓/✗/!/·), no solo en color.
 *
 * El movimiento es una lectura del feed: las sinapsis solo existen con
 * `live=true`; con el mercado parado, el cerebro se queda quieto.
 */
export function DecisionNetwork({ reasoning, live = false }: { reasoning: Reasoning; live?: boolean }) {
  const uid = useId().replace(/:/g, "");
  const titleId = `brain-title-${uid}`;
  const summaryId = `brain-summary-${uid}`;
  const maskId = `brain-mask-${uid}`;
  const tintId = `brain-tint-${uid}`;
  const rootRef = useRef<HTMLElement>(null);
  const [active, setActive] = useState<string | null>(null);

  // React no siempre emite focus/focusin sobre <g> SVG de forma sintética.
  // Escuchamos el foco nativo en captura para que Tab y los lectores de
  // pantalla actualicen la lectura y el anillo igual que el puntero.
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const nodeOf = (event: Event): string | null => {
      const target = event.target as Element | null;
      return target?.closest?.("[data-node]")?.getAttribute("data-node") ?? null;
    };
    const onFocus = (event: Event) => {
      const key = nodeOf(event);
      if (key) setActive(key);
    };
    const onBlur = (event: FocusEvent) => {
      const next = event.relatedTarget as Element | null;
      if (!next?.closest?.("[data-node]")) setActive(null);
    };
    root.addEventListener("focus", onFocus, true);
    root.addEventListener("blur", onBlur, true);
    return () => {
      root.removeEventListener("focus", onFocus, true);
      root.removeEventListener("blur", onBlur, true);
    };
  }, []);

  const byKey = new Map(reasoning.steps.map((step) => [step.key, step]));
  const statusOf = (key: string): StepStatus => byKey.get(key)?.status ?? "idle";
  const activeStep = active ? byKey.get(active) : null;
  const activeStatus = activeStep?.status ?? "idle";
  const readyCount = reasoning.steps.filter(
    (step) => step.status === "pass" || step.status === "ready",
  ).length;
  const counts = STATUS_ORDER.reduce<Record<StepStatus, number>>(
    (acc, status) => {
      acc[status] = reasoning.steps.filter((step) => step.status === status).length;
      return acc;
    },
    { pass: 0, ready: 0, warn: 0, fail: 0, idle: 0 },
  );
  const summary = reasoning.steps
    .map((step) => `${step.label}: ${STATUS_LABEL[step.status]}`)
    .join(". ");

  return (
    <figure
      ref={rootRef}
      className="trading-brain"
      data-decision-network
      data-tone={reasoning.tone}
      data-live={live ? "true" : "false"}
    >
      <figcaption className="brain-head">
        <div className="brain-heading">
          <span className="brain-kicker" id={titleId}>
            <svg className="brain-icon" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 3.7c-1.9-1.8-5.1-1.2-6.3 1.2-.8 1.6-.4 3.4.7 4.6-1.6 1-2 3.2-.8 4.8.8 1 2.1 1.5 3.4 1.3v2.3c0 .8.7 1.5 1.5 1.5h4.1c.8 0 1.5-.7 1.5-1.5v-2.3c1.3.2 2.6-.3 3.4-1.3 1.2-1.6.8-3.8-.8-4.8 1.1-1.2 1.5-3 .7-4.6C17.1 2.5 13.9 1.9 12 3.7Z" />
              <path d="M12 4.1v12.7M8.3 8.5c1.1.2 2.1 1 2.6 2M15.7 8.5c-1.1.2-2.1 1-2.6 2M7.5 14.4c1.4-.2 2.7.4 3.5 1.5M16.5 14.4c-1.4-.2-2.7.4-3.5 1.5" />
            </svg>
            córtex de decisión
          </span>
          <span className="brain-subtitle">seis regiones · traza determinista del motor</span>
        </div>
        <div className="brain-meta">
          <span className="brain-count">
            {String(REGIONS.length).padStart(2, "0")} regiones · {String(EDGES.length).padStart(2, "0")} vías
          </span>
          <span className={`brain-live${live ? " is-live" : ""}`}>
            <span className="brain-live-dot" aria-hidden="true" />
            {live ? "feed vivo" : "feed quieto"}
          </span>
        </div>
      </figcaption>

      <div className="brain-stage">
        <svg
          className="brain-map"
          viewBox="50 130 1100 950"
          role="group"
          aria-labelledby={titleId}
          aria-describedby={summaryId}
          focusable="false"
        >
          <defs>
            <mask
              id={maskId}
              maskUnits="userSpaceOnUse"
              x="50"
              y="130"
              width="1100"
              height="950"
              style={{ maskType: "alpha" }}
            >
              <image
                href={BRAIN_ART}
                x="50"
                y="130"
                width="1100"
                height="950"
                preserveAspectRatio="xMidYMid meet"
              />
            </mask>
            <linearGradient
              id={tintId}
              x1="170"
              y1="210"
              x2="1050"
              y2="930"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="var(--region-data)" />
              <stop offset="22%" stopColor="var(--region-session)" />
              <stop offset="42%" stopColor="var(--accent)" />
              <stop offset="58%" stopColor="var(--region-signal)" />
              <stop offset="72%" stopColor="var(--region-strategy)" />
              <stop offset="86%" stopColor="var(--region-risk)" />
              <stop offset="100%" stopColor="var(--region-execution)" />
            </linearGradient>
          </defs>

          <g aria-hidden="true">
            <rect
              className="brain-linework"
              x="50"
              y="130"
              width="1100"
              height="950"
              fill={`url(#${tintId})`}
              mask={`url(#${maskId})`}
            />

            {REGIONS.map((region) => {
              const status = statusOf(region.key);
              const isActive = active === region.key;
              return (
                <g
                  key={`satellites-${region.key}`}
                  className={`brain-satellites step-${status}${active ? (isActive ? " is-lit" : " is-dim") : ""}`}
                  data-region={region.key}
                >
                  {SATELLITES.filter((satellite) => satellite.region === region.key).map((satellite) => (
                    <g key={satellite.key}>
                      <path className="brain-dendrite" d={satellite.dendrite} />
                      <circle
                        className={`brain-satellite${live ? " has-pulse" : ""}`}
                        cx={satellite.x}
                        cy={satellite.y}
                        r={satellite.r}
                        style={{ animationDelay: `${satellite.delay}s` }}
                      />
                    </g>
                  ))}
                </g>
              );
            })}

            {EDGES.map((edge, index) => {
              const status = statusOf(edge.to);
              const isActive = active === edge.from || active === edge.to;
              return (
                <g
                  key={`${edge.from}-${edge.to}`}
                  className={`brain-edge edge-${status}${active ? (isActive ? " is-lit" : " is-dim") : ""}`}
                >
                  <path className="brain-edge-line" d={edge.d} />
                  {live
                    ? [0, 1].map((pulse) => (
                        <circle
                          key={`flow-${pulse}`}
                          className={`brain-flow flow-${status}${pulse ? " is-trail" : ""}`}
                          r={pulse ? 1.3 : 2.6}
                        >
                          <animateMotion
                            dur={`${4.6 + index * 0.25}s`}
                            begin={`${index * 0.42 + pulse * 2.3}s`}
                            repeatCount="indefinite"
                            path={edge.d}
                          />
                        </circle>
                      ))
                    : null}
                </g>
              );
            })}
          </g>

          {REGIONS.map((region) => {
            const status = statusOf(region.key);
            const step = byKey.get(region.key);
            const isActive = active === region.key;
            const labelY = region.labelPosition === "above" ? -(region.halo + 34) : region.halo + 22;
            const roleY = region.labelPosition === "above" ? -(region.halo + 20) : region.halo + 37;
            return (
              <g
                key={`region-${region.key}`}
                className={`brain-node step-${status}${isActive ? " is-active" : ""}${active && !isActive ? " is-dim" : ""}`}
                transform={`translate(${region.x} ${region.y})`}
                data-node={region.key}
                data-region={region.key}
                role="img"
                tabIndex={0}
                aria-label={`${step?.label ?? region.label}: ${STATUS_LABEL[status]}. ${step?.detail ?? "sin dato"}`}
                onPointerEnter={() => setActive(region.key)}
                onPointerLeave={() => {
                  // Si el nodo conserva el foco, el puntero no debe borrar la lectura.
                  if (document.activeElement?.closest?.("[data-node]")?.getAttribute("data-node") === region.key) {
                    return;
                  }
                  setActive((current) => (current === region.key ? null : current));
                }}
              >
                <title>{`${step?.label ?? region.label}: ${step?.detail ?? "sin dato"}`}</title>
                <circle className="brain-node-bloom" r={region.halo + 18} />
                <circle className="brain-node-ring" r={region.halo + 8} />
                <circle className="brain-node-halo" r={region.halo} />
                <text className="brain-mark" textAnchor="middle" dominantBaseline="central">
                  {MARK[status]}
                </text>
                <text className="brain-label" y={labelY} textAnchor="middle">
                  {region.label}
                </text>
                <text className="brain-role" y={roleY} textAnchor="middle">
                  {region.role}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="brain-readout" data-status={activeStatus}>
        <span className="brain-readout-label">
          <i aria-hidden="true">{MARK[activeStatus]}</i>
          {activeStep?.label ?? reasoning.headline}
        </span>
        <p>{activeStep?.detail ?? reasoning.verdict}</p>
      </div>

      <div className="brain-foot">
        <div className="brain-legend" aria-label="Resumen de la traza">
          {STATUS_ORDER.map((status) => (
            <span key={status} className={`brain-legend-item legend-${status}`}>
              <i aria-hidden="true">{MARK[status]}</i>
              {STATUS_LABEL[status]}
              <b>{counts[status]}</b>
            </span>
          ))}
        </div>
        <span className="brain-pass">
          {readyCount}/{reasoning.steps.length} pasos listos
        </span>
      </div>

      <p className="sr-only" id={summaryId}>
        {summary}. El dibujo es una traza determinista del motor, no un modelo de IA.
      </p>
    </figure>
  );
}
