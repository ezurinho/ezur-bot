import { useId, useMemo } from "react";

interface Props {
  /** Equity points in order; the drawdown is computed against the running peak. */
  points: { equity: number }[];
  /**
   * Capital with which the account started. Without it, the first closure loaded does
   * peak and the fall of the first operation disappears from the curve.
   */
  baseline?: number | null;
  height?: number;
}

/** Equity drawdown in percent, worst first memory. Exported for tests. */
export function drawdownCurve(
  points: { equity: number }[],
  baseline?: number | null,
): number[] {
  // The account starts at the initial capital, not at the first closing: if the
  // first operation loses, that fall is also drawdown. No capital is used
  // the first point, and the view says it.
  let peak =
    typeof baseline === "number" && Number.isFinite(baseline) && baseline > 0
      ? baseline
      : -Infinity;
  return points.map((point) => {
    peak = Math.max(peak, point.equity);
    const value = peak > 0 ? ((point.equity - peak) / peak) * 100 : 0;
    // Adding 0 turns -0 into 0: a “-0.00%” on the screen looks like an error.
    return value + 0;
  });
}

/**
 * Underwater curve: the distance below the account's high-water mark.
 *
 * The mark starts at the capital the account began with, not at the first
 * loaded close: a losing first trade is a drawdown too. Without that capital
 * the first close is used, and the view says which reference it used.
 *
 * A rising equity line hides how deep the worst dip was. This chart only shows
 * the dip — always at or below zero — so “how bad it got” has an answer
 * that does not require squinting at the equity chart.
 */
export function Underwater({ points, baseline, height = 120 }: Props) {
  const gradient = useId().replace(/:/g, "");

  const geometry = useMemo(() => {
    if (points.length < 2) return null;
    const values = drawdownCurve(points, baseline);
    const worst = Math.min(...values);
    const span = Math.abs(worst) || 1;
    const width = 320;
    const step = width / (values.length - 1);
    const scaled = values.map((value, index) => ({
      x: index * step,
      y: 4 + (Math.abs(value) / span) * (height - 10),
    }));
    const polyline = scaled.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join("L");
    return {
      width,
      worst,
      path: `M0,0 L${polyline} L${width},0 Z`,
      line: `M${polyline}`,
      now: values[values.length - 1],
    };
  }, [points, baseline, height]);

  if (!geometry) return <p className="empty">No equity curve yet</p>;

  return (
    <div className="underwater">
      <svg
        viewBox={`0 0 ${geometry.width} ${height}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={`drawdown curve: worst ${Math.round(geometry.worst)} %, now ${Math.round(geometry.now)} %`}
      >
        <defs>
          <linearGradient id={`under-${gradient}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--bad)" stopOpacity="0.42" />
            <stop offset="100%" stopColor="var(--bad)" stopOpacity="0.04" />
          </linearGradient>
        </defs>
        <path d={geometry.path} fill={`url(#under-${gradient})`} className="under-area" />
        <path
          d={geometry.line}
          fill="none"
          stroke="var(--bad)"
          strokeWidth="1.4"
          pathLength={1}
          className="under-line"
        />
      </svg>
      <div className="underwater-foot">
        <span>
          worst drawdown{" "}
          <b className={`mono ${geometry.worst < 0 ? "tone-bad" : ""}`}>
            {Math.round(geometry.worst)} %
          </b>
        </span>
        <span>
          now <b className="mono">{Math.round(geometry.now)} %</b>
        </span>
      </div>
    </div>
  );
}