import type { JSX } from "react";

export interface ViewDefinition {
  id: string;
  label: string;
  hint: string;
}

const ICONS: Record<string, JSX.Element> = {
  home: (
    <path d="M4 11.5 12 5l8 6.5V19a1 1 0 0 1-1 1h-4v-5H9v5H5a1 1 0 0 1-1-1z" />
  ),
  chart: (
    <>
      <path d="M4 4v16h16" />
      <path d="M8 15l3.5-4.5L15 13l4-6.5" />
    </>
  ),
  operations: (
    <>
      <path d="M5 7h14M5 12h9M5 17h5" />
      <circle cx="18" cy="16" r="2.5" />
    </>
  ),
  history: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5V12l3 2" />
    </>
  ),
  stats: (
    <>
      <path d="M4 20V9M10 20V4M16 20v-7M22 20H2" />
    </>
  ),
  lab: (
    <>
      <path d="M9 3h6M10 3v5.5L5.5 17a3 3 0 0 0 2.7 4h7.6a3 3 0 0 0 2.7-4L14 8.5V3" />
      <path d="M7.5 14h9" />
    </>
  ),
  config: (
    <>
      <circle cx="12" cy="12" r="3" />
      <path d="M12 3v2.5M12 18.5V21M4.2 7.5l2.2 1.3M17.6 15.2l2.2 1.3M19.8 7.5l-2.2 1.3M6.4 15.2l-2.2 1.3" />
    </>
  ),
  console: (
    <>
      <rect x="3" y="4.5" width="18" height="15" rx="2" />
      <path d="M7 10l2.5 2L7 14M12.5 14.5H17" />
    </>
  ),
  setup: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M8 12.5l2.6 2.5L16.5 9" />
    </>
  ),
  auto: (
    <>
      <path d="M4 12a8 8 0 0 1 13.7-5.6L20 8.5M20 4v4.5h-4.5" />
      <path d="M20 12a8 8 0 0 1-13.7 5.6L4 15.5M4 20v-4.5h4.5" />
      <circle cx="12" cy="12" r="2" />
    </>
  ),
  paper: (
    <>
      <rect x="4" y="3.5" width="16" height="17" rx="2" />
      <path d="M8 15l2.5-3 2 2L16 9.5" />
    </>
  ),
};

export const VIEWS: ViewDefinition[] = [
  { id: "home", label: "Start", hint: "status" },
  { id: "auto", label: "Auto Trading", hint: "self-tuning risk" },
  { id: "chart", label: "Chart", hint: "price" },
  { id: "operations", label: "Operations", hint: "orders" },
  { id: "history", label: "History", hint: "trades" },
  { id: "paper", label: "Paper test", hint: "test and shadow" },
  { id: "stats", label: "Statistics", hint: "metrics" },
  { id: "lab", label: "Laboratory", hint: "backtest" },
  { id: "config", label: "Configuration", hint: "settings" },
  { id: "console", label: "Console", hint: "events" },
  { id: "setup", label: "Setup Check", hint: "doctor" },
];

/**
 * Four views for a beginner: what is happening, the paper test, the record,
 * the three knobs. Auto Trading, the chart and the setup check stay one click
 * away in Advanced; the home already carries the Full auto switch, the curve
 * and the risk cards.
 */
export const SIMPLE_VIEWS: ViewDefinition[] = [
  { id: "home", label: "Start", hint: "summary" },
  { id: "paper", label: "Paper test", hint: "test and shadow" },
  { id: "history", label: "Record", hint: "results" },
  { id: "settings", label: "Settings", hint: "simple" },
];

const SIMPLE_ICONS: Record<string, JSX.Element> = {
  settings: (
    <>
      <path d="M4 7h10M18 7h2M4 17h4M12 17h8" />
      <circle cx="16" cy="7" r="2" />
      <circle cx="10" cy="17" r="2" />
    </>
  ),
};

interface Props {
  active: string;
  onSelect: (id: string) => void;
  simple?: boolean;
}

export function Sidebar({ active, onSelect, simple = false }: Props) {
  const views = simple ? SIMPLE_VIEWS : VIEWS;
  return (
    <nav className="sidebar" aria-label="Views" data-mode={simple ? "simple" : "advanced"}>
      <span className="sidebar-title">{simple ? "simple" : "console"}</span>
      <span
        className="nav-rail"
        aria-hidden="true"
        style={{ transform: `translateY(${views.findIndex((item) => item.id === active) * 39}px)` }}
      />
      {views.map((view, index) => (
        <button
          key={view.id}
          type="button"
          className={active === view.id ? "nav-item active" : "nav-item"}
          onClick={() => onSelect(view.id)}
          aria-current={active === view.id ? "page" : undefined}
          title={`${view.label} (${index + 1})`}
          data-shortcut={index + 1}
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            {ICONS[view.id] ?? SIMPLE_ICONS[view.id]}
          </svg>
          <span className="nav-label">{view.label}</span>
          <kbd className="nav-key">{index + 1}</kbd>
        </button>
      ))}
      <div className="sidebar-foot">
        {simple ? (
          <>
            <b>simple mode</b>
            <br />
            only what matters
            <br />
            switch to Advanced above
          </>
        ) : (
          <>
            <b>paper</b> · no broker
            <br />
            live adapter: pending
            <br />
            no live orders
          </>
        )}
        <span className="maker">made by ezur</span>
      </div>
    </nav>
  );
}