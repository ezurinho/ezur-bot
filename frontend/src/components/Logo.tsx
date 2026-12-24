interface Props {
  size?: number;
  title?: string;
}

/**
 * Ledger seal: a hand-pressed stamp, tilted a little, with a dashed inner ring
 * and the E drawn in three strokes. One accent, no gradient, no glow: it reads
 * at 16 px and at 48 px.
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
          rx="5"
          fill="var(--panel-2, #221d14)"
          stroke="var(--accent, #ec5f33)"
          strokeWidth="2.2"
        />
        <rect
          x="7.5"
          y="7.5"
          width="33"
          height="33"
          rx="2.5"
          fill="none"
          stroke="var(--accent, #ec5f33)"
          strokeWidth="1"
          strokeDasharray="2 2.6"
          opacity="0.72"
        />
        <path
          d="M16.5 15h15M16.5 15v18M16.5 24h11M16.5 33h15"
          fill="none"
          stroke="var(--accent, #ec5f33)"
          strokeWidth="3.2"
          strokeLinecap="square"
        />
      </g>
    </svg>
  );
}
