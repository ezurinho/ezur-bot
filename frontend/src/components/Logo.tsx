interface Props {
  size?: number;
  title?: string;
}

/**
 * Night Tape mark: a signal-orange tile with the E cut in ink. One shape,
 * no tilt, no ring: it reads at 16 px and at 48 px.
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
      <rect x="2" y="2" width="44" height="44" rx="11" fill="var(--accent, #ff6b2c)" />
      <path
        d="M17 14.5h15M17 14.5v19M17 24h11M17 33.5h15"
        fill="none"
        stroke="var(--ink-on-accent, #14100d)"
        strokeWidth="3.4"
        strokeLinecap="square"
      />
    </svg>
  );
}
