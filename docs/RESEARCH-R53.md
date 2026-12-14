# Research for round 53

Date: 2026-12-13. These sources were read before the code changed.

## 1. Put the equity shape next to the run, on one shared scale

Source: <https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte>

Tufte defines a sparkline as a small graphic with the resolution of type. It can sit in a table cell and show the shape of a series where the number is read.

Source: <https://www.cdc.gov/cove/data-visualization-types/sparkline.html>

The CDC guide says grouped sparklines invite comparison. The groups must use comparable start points, the same number of points and the same scale. A per-row auto scale would make two different losses look equal.

Decision: add a **Shape** column to the Runs table and to the strategy run table. Each line is the change from that run's first saved equity point, in percent. Every line in one table shares the same y domain, which includes zero. A run with fewer than two finite points shows a dash, not a fake line.

## 2. Keep the native table and make the row reachable by keyboard

Source: <https://www.w3.org/WAI/tutorials/tables>

The WAI tables tutorial keeps the native table structure: `th` for headers and `td` for data cells, so a screen reader can name each cell.

Source: <https://www.w3.org/WAI/ARIA/apg/patterns/table>

The ARIA table pattern is static and its cells are not focusable. A clickable row therefore needs its own focus stop, not a grid rewrite.

Decision: give each clickable row `role="link"`, `tabindex="0"` and an `aria-label`. Enter and Space already open the row. Add a visible focus ring on the row. This keeps the table semantics and removes the mouse-only path.

## 3. Group the runs once and test the database folder with a real write

Source: <https://developer.mozilla.org/en-US/docs/Web/SVG/Element/title>

MDN says the SVG `<title>` gives the graphic its short accessible text and must be the first child of its parent.

Source: <https://docs.python.org/3/library/tempfile.html#tempfile.NamedTemporaryFile>

The Python docs describe `NamedTemporaryFile` with a `dir` argument. A write attempt is stronger evidence than a permission flag, which is unreliable on Windows.

Decision: each sparkline carries `role="img"`, an `aria-label` and `<title>` as the first child. The dashboard groups runs by strategy once per load instead of filtering the full list for every strategy. The setup check asks the server to write a temporary file in the database folder, so the **Storage** row reports `writable` or `read-only` from a real test.
