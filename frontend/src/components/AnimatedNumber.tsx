import { useCountUp } from "../motion";

interface Props {
  value: number;
  format?: (value: number) => string;
  /** Exact text for the tooltip when the display rounds the number. */
  title?: string;
  className?: string;
}

const plain = (value: number) =>
  value.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 });

/** A number that moves toward its value instead of teleporting. */
export function AnimatedNumber({ value, format = plain, title, className }: Props) {
  const display = useCountUp(value);
  if (!Number.isFinite(display)) return <span className={className}>—</span>;
  return (
    <span className={className} title={title}>
      {format(display)}
    </span>
  );
}
