# Round 56 research: the risk in the open position

Date: 2026-12-14. Public sources only. The app stays paper only.

## Sources

- AlgoXP, "A Trading Dashboard Built Around Decisions".
  <https://algoxp.com/learn/trading-dashboard-built-around-decisions/>
  It puts open risk, in percent of equity, at the top of the screen, and the
  day loss against its limit as a progress bar. Colour marks only the state
  that needs an action.
- Performax, "Dashboard".
  <https://docs.performax.ai/features/dashboard>
  It shows open risk as an amount and as a share of the balance. The daily loss
  is a share of the daily limit. A limit can go above 100% when it is exceeded.
- Wandr Studio, "Fintech Trading Dashboard Design Guide".
  <https://www.wandr.studio/blog/fintech-trading-dashboard-design>
  The most important number gets size and weight; the labels recede. A reader
  must see the answer before the decoration.
- W3C WAI, "Communicating Value and Limits for Range Widgets".
  <https://www.w3.org/WAI/ARIA/apg/practices/range-related-properties>
  A meter needs `aria-valuemin`, `aria-valuemax` and `aria-valuenow`. Use
  `aria-valuetext` when the number alone does not say enough.

## Three ideas

1. **Open risk guard (shipped in 0.1.71).** The Start page shows the money at
   risk in the open paper position, its share of equity, its share of today's
   loss budget and a flat meter. It compares the risk with
   `risk_per_trade_pct` and says `Below`, `Aligned` or `Above the profile risk`.
   A flat account says what the next trade can risk. **Shipped.**
2. **Risk by hour of the day.** A small heat strip of realized risk per hour
   would show when the engine takes the largest positions. It needs a saved
   risk column for each close; the current trade rows do not carry it. Not
   shipped.
3. **A session risk plan.** Before Start, the page could split the daily loss
   budget into the planned number of trades. It repeats the risk budget card
   and adds a policy the engine does not enforce. Not shipped.

## What shipped

- `frontend/src/riskGuard.ts` and `frontend/src/components/RiskGuard.tsx`.
- The guard inside the **Open position** card on Start, with a flat 4 px meter
  and a text state.
- The thirteenth **Check my setup** line, `Open risk`, from the same function.
- Flat card rules: no card lift, no sweep overlay, no gradient, no shadow.
- A larger `Today` number and a quieter index, so the first number leads.
- Tests for the view, the component and the doctor line. The 360 px browser
  walk checks the guard and saves the new capture.

## What this round did not change

The engine, the risk rules, the order path and the cost model are untouched.
The guard reads the snapshot. It does not place an order and it does not change
a position. Trading stays paper only.
