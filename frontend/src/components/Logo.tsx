interface Props {
  size?: number;
  title?: string;
}

/**
 * Flat mark: one plate, one accent, three bars for the E.
 * No gradient, no glow and no shadow: the same mark reads at 16 px and at 48 px.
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
      <rect
        x="2.5"
        y="2.5"
        width="43"
        height="43"
        rx="8"
        fill="var(--panel-2, #161a1f)"
        stroke="var(--accent, #5eead4)"
        strokeWidth="2"
      />
      <path
        d="M15 14h19M15 14v20M15 24h15M15 34h19"
        fill="none"
        stroke="var(--accent, #5eead4)"
        strokeWidth="4"
        strokeLinecap="square"
      />
    </svg>
  );
}
