# Research for round 57

Date: 2026-12-14. These sources were read before the code changed.

## 1. Name the distance to the goal, not only the goal

Source: <https://patterns.konigi.com/dashboards/target-and-progress>

A current value does not show the distance to a target. The pattern asks for
the measured value, the target and the remaining gap. It also asks who set the
target and whether the gap can still be closed.

Source: <https://envydesign.jp/patterns/en/dashboard-goal>

The goal card shows the status in words, the amount reached and the amount
left. The words carry the reading; the bar is support only.

Decision: add a flat **One gate away** card to Overview. The large number is
the count of saved runs that block on exactly one gate. The card names the
closest run, the gates that block it, and the size of the gap in words. It
reads saved runs only and adds no order path.

## 2. A missing value is not a pass

Source: <https://www.w3.org/WAI/tutorials/tables>

A data table needs real header cells and a caption, and the cell values must
keep their relationship to the header. A table is not a picture.

Decision: every card keeps a text table. The closest runs table has a caption,
header cells and one row per run. A gate with no result says `no data`; it does
not count as a pass or as a failure.

## 3. Report the result count without moving focus

Source: <https://www.w3.org/WAI/WCAG22/Understanding/status-messages>

A status message tells the user about a result and does not take focus. The
result count belongs in that message, not only in the colour of a bar.

Decision: the card states the count and the blockers in words. The state is a
text pill, not a colour alone. The card has no gradient and no shadow.

## Ideas not used

- A per-gate owner field. It needs an input path that the registry does not
  have, and this round changes no data.
- A weekly blocker trend. The registry has no saved weekly gate history, so the
  line would be invented.
- A second sticky paper bar. The page already has one sticky context bar; a
  second one would cover focused rows.
