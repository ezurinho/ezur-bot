# Round 57 research: how many losses still fit

Date: 2026-12-14. Public sources only. The app stays paper only.

## Sources

- FX Monitor, "Prop Firm: Dashboard and Rule Monitoring".
  <https://fx-monitor.com/pages/prop-firm-dashboard>
  It shows a daily drawdown buffer in money and the share of the daily loss
  amount already used. The buffer is the number that changes the next action.
- TradeReview, "Prop mode: track a prop firm challenge".
  <https://docs.tradereview.app/prop/prop-mode>
  The "Room left today" headline carries a plain state: On track, Careful or
  Stop for today. The page shows the daily limit and when it resets.
- Limitless Workstation, "How to track a prop firm daily loss limit before
  every trade".
  <https://limitlessworkstation.com/blog/track-prop-firm-daily-loss-limit/>
  It asks for the room left and the risk of the next trade on the same card,
  before the trade, so the reader does not do the division by hand.

## Three ideas

1. **Loss runway (shipped in 0.1.72).** The risk budget card shows how many
   full-risk losses fit in the room left today. The number is
   `floor(room left / (equity * risk_per_trade_pct / 100))`. A second line
   names the money that one loss risks and its percent. A room under one risk
   unit says `Less than one full-risk loss fits today.` A blocked budget hides
   the line: zero from a closed gate is already said by `Blocked`.
2. **Budget burn by trade (not shipped).** A small step line could show the
   loss budget after each closed trade of the day. The saved trade rows do not
   carry the equity at close, so the line would need a new saved column. It is
   left for a later round with a data change.
3. **Stop price for the remaining budget (not shipped).** For the open paper
   position, the card could show the price where the stop equals the room
   left. The snapshot has an entry and a stop, but not the position size in
   the same payload on every path. A made-up price would be worse than none,
   so it is not built.

## What shipped

- `lossRunway` values inside `frontend/src/riskBudget.ts`, from the same
  snapshot. No new request, no write, no order path.
- A flat strip in `frontend/src/components/RiskBudget.tsx`: one large tabular
  number, the words `full-risk loss fits today` and the money at risk.
- The **Check my setup** risk line now ends with the same runway sentence. The
  line count stays at 13.
- Tests for one loss, zero losses, a missing percent and the doctor text.
- The 360 px walk still checks the Start grid; the strip wraps under 460 px and
  adds no horizontal scroll.

## What this round did not change

The engine, the risk rules, the order path and the cost model are untouched.
The runway reads the snapshot. Trading stays paper only.
