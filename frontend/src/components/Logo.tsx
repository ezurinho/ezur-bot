interface Props {
  size?: number;
  title?: string;
}

/**
 * Ledger seal: a brass plate pressed by hand, tilted a little, with a dashed
 * inner ring, four corner studs and the E drawn in three strokes. One accent,
 * no gradient, no glow: it reads at 16 px and at 48 px.
 */
export function Logo({ size = 30, title }: Props) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      role={title ? "img" : "presentation"}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      data-logo="ezur"
    >
      <g transform="rotate(-3 24 24)">
        <rect
          x="3.5"
          y="3.5"
          width="41"
          height="41"
          rx="9"
          fill="var(--panel-2, #161c2e)"
          stroke="var(--accent, #e8b45a)"
          strokeWidth="2"
        />
        <rect
          x="7"
          y="7"
          width="34"
          height="34"
          rx="6"
          fill="none"
          stroke="var(--accent, #e8b45a)"
          strokeWidth="0.8"
          opacity="0.5"
        />
        <rect
          x="10"
          y="10"
          width="28"
          height="28"
          rx="4"
          fill="none"
          stroke="var(--accent, #e8b45a)"
          strokeWidth="0.9"
          strokeDasharray="2 2.6"
          opacity="0.72"
        />
        <circle cx="11.5" cy="11.5" r="0.9" fill="var(--accent, #e8b45a)" opacity="0.85" />
        <circle cx="36.5" cy="11.5" r="0.9" fill="var(--accent, #e8b45a)" opacity="0.85" />
        <circle cx="11.5" cy="36.5" r="0.9" fill="var(--accent, #e8b45a)" opacity="0.85" />
        <circle cx="36.5" cy="36.5" r="0.9" fill="var(--accent, #e8b45a)" opacity="0.85" />
        <path
          d="M17 15.5h14M17 15.5v17M17 24h10M17 32.5h14"
          fill="none"
          stroke="var(--accent, #e8b45a)"
          strokeWidth="3"
          strokeLinecap="square"
        />
      </g>
    </svg>
  );
}
