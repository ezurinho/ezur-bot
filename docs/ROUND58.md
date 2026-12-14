# Round 58 research: the next loss, not only the count

Date: 2026-12-14

## Sources

1. CME Group, **The 2% Rule**. It sets the money at risk on one trade from
   equity and a fixed percent. <https://www.cmegroup.com/education/courses/trade-and-risk-management/the-2-percent-rule>
2. CME Group, **Risk Management and Your Trade Plan**. It asks for a maximum
   trade loss and a maximum day loss before the session.
   <https://www.cmegroup.com/education/courses/building-a-trade-plan/risk-management-and-your-trade-plan.html>
3. U.S. Web Design System, **Data visualizations**. A chart needs a title, a
   plain message and a text equivalent.
   <https://designsystem.digital.gov/components/data-visualizations>
4. W3C WAI, **Meter Pattern**. A meter shows a value inside a range and carries
   a text value. <https://www.w3.org/WAI/ARIA/apg/patterns/meter>

## Three ideas

1. **Loss ladder.** The budget card already counts how many full-risk losses
   fit. A three-step strip shows the room after one, two and three losses, so
   the reader sees when the day stops. It reads the same numbers and adds no
   request. **Shipped in 0.1.73.**
2. **Risk per trade planner.** Give the largest risk per trade that still fits
   three losses in the room left. It is useful, but it changes a setting and
   needs its own guard. **Not built.**
3. **Loss pace.** Compare today's loss with the same clock time on past days.
   The saved history can answer it, but the card already has four figures and
   a second model would crowd it. **Not built.**

## What shipped

- `riskBudget` returns `ladder`, `ladderLabel` and `nextLossLabel`. The ladder
  has three steps; a step at or below zero is `blocked`.
- The Start card draws a flat three-column strip under the loss runway. The
  words carry the state; the blocked step is red text, not only colour.
- The **Risk budget** line in **Check my setup** ends with the room after one
  full-risk loss. It never prints a zero when the data is missing.
- The runway number is larger and the ladder stays inside 360 px.
- Tests cover the steps, the blocked step, a missing percent and the doctor
  text. The 360 px walk is unchanged.
