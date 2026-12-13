# Research for round 52

Date: 2026-12-13. These three ideas were checked before the code changed. Round 51 sources are reused where they still apply.

## 1. Show the spread of monthly returns, not only the total

Source: <https://www.investopedia.com/terms/s/seasonality.asp>

The source explains seasonality as a pattern that repeats at a known time of year. A single total return hides months that carry the result and months that give it back.

Source: <https://plotly.com/blog/drawdown-chart-guide>

The Plotly guide puts a second view under the equity curve so the reader can see when the loss happened, not only how deep it was.

Decision: add a **Month spread** card. It reads the saved monthly equity points from every run, turns each point into a monthly return, and draws six bins with the median, the share of positive months, and the best and worst month. A text table names every month. Runs with fewer than two points are skipped.

## 2. Give every chart a text table and an accessible name

Source: <https://developer.mozilla.org/en-US/docs/Web/SVG/Element/title>

MDN states that `<title>` gives an SVG graphic its short accessible text and must be the first child of its parent.

Source: <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast>

WCAG 2.2 SC 1.4.11 asks for at least 3:1 contrast for graphical objects that carry meaning.

Decision: the new chart has `role="img"`, a `<title>`, a one-line summary and a `<details>` table with the same values. The bars use the dark ink colours and keep a visible focus ring.

## 3. Cut the executable with the supported optimizer

Source: <https://pyinstaller.org/en/stable/usage.html>

The PyInstaller usage page documents `--optimize` and the exclusion of unused modules. A lower bytecode level removes docstrings and asserts that the window never reads.

Decision: build with `--optimize 2` and exclude modules the app does not import. The published exe went from 10,011,602 to 9,705,697 bytes (-3.1%). The release keeps the same entry point and the same checks.
