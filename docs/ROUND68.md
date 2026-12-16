# Round 68 — recovery, worst drawdown periods and threshold preview (0.1.85)

Date: 2026-12-16. Both additions are read-only views over saved paper data; no
route places or changes an order and nothing is saved by the preview.

## Sources

1. Performax dashboard docs — recovery tracker: percentage gain required to get
   capital back to its peak, and drawdown curves with 1D / 1M / 1Y / ALL ranges.
   https://docs.performax.ai/features/dashboard
2. Jesse backtest charts — worst drawdown periods ranked by severity, each
   spanning peak to trough and labelled with its decline.
   https://docs.jesse.trade/docs/backtest/charts
3. AlgoXP "A trading dashboard built around decisions" — risk layer shows
   current drawdown from peak against the review threshold and daily loss
   against the limit; layers ranked by urgency.
   https://algoxp.com/learn/trading-dashboard-built-around-decisions
4. MetaTrader 5 trading report — risk section charts drawdown and deposit load;
   summary keeps peak / trough behaviour over time.
   https://www.metatrader5.com/en/terminal/help/trading/report
5. PineHook dashboard analytics — drawdown defined as balance below its running
   peak, separate from trade explorer and daily performance.
   https://pinehook.io/docs/dashboard/analytics
6. TradeSgnl analytics docs — current drawdown, maximum drawdown and expectancy
   as the headline risk metrics next to win rate and profit factor.
   https://docs.tradesgnl.com/analytics

## What shipped

1. **Recovery requirement and worst periods** in `risk_drawdown`
   (`server/dashboard_panels.py`). The endpoint now returns `recovery_pct`
   (`(peak - latest) / latest * 100`, zero at the peak), `underwater` and
   `worst_periods`: up to three peak-to-trough episodes sorted by depth, with
   `depth_pct`, `peak_equity`, `trough_equity`, `peak_ts`, `trough_ts`,
   `recovered`, `duration_s` and `recovery_s`. Episodes are recomputed from the
   points left after the selected `24h / 7d / all` window filter, so they match
   the curve the operator sees. A rising curve returns an empty list and an
   unparsable timestamp leaves the time fields null instead of inventing dates.
   The risk & drawdown card renders the recovery line and a flat `worst periods`
   list with open/recovered badges; both enter with the 160 ms panel animation
   that `prefers-reduced-motion` removes.
2. **Threshold what-if preview** in the system alerts card
   (`frontend/src/components/SystemAlerts.tsx`, `thresholdPreview`). While the
   operator types alert and critical percentages, the form shows
   `at 6.20% drawdown: alert (not saved)` using `checks.drawdown_pct`, or a
   short validation message when the pair is impossible (`critical must be
   above alert`, `alert must be 0-50%`). It is display-only; `save thresholds`
   keeps using the validated POST route.

## Verification

- Backend: `tests/test_dashboard_panels.py` adds recovered episode, open
  episode, recovery percentage and rising-curve cases; the existing window,
  threshold and export tests still pass.
- Frontend: vitest adds `thresholdPreview` cases and checks the recovery line,
  worst periods row and open badge on the risk card.
- Browser: `tests/test_ui_browser.py` walks the preview while typing 6.2%
  against 5/10 and 7.5/14, and the recovery/worst-period rows on the risk card,
  with no horizontal overflow at 1440 and 360 px.
- Limits: the preview uses the closed-equity max drawdown, not the engine's
  own risk config; it does not save or change alerts. Episodes use the full
  saved curve, not the sampled curve points.
