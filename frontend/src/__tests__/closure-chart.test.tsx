import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ClosureChart } from "../components/ClosureChart";

describe("result by closure", () => {
  it("keeps a missing result out of the line and names the deepest fall", () => {
    const trades = [
      { pnl_net: 10, closed_ts: "2026-12-12T09:00:00" },
      // Number(null) is 0: both of these used to count as a break-even close.
      { pnl_net: null, closed_ts: "2026-12-12T10:00:00" },
      { pnl_net: -15, closed_ts: "2026-12-12T11:00:00" },
      { pnl_net: "", closed_ts: "2026-12-12T12:00:00" },
      { pnl_net: 5, closed_ts: "2026-12-12T13:00:00" },
    ];
    const { container } = render(<ClosureChart trades={trades} />);
    expect(container.querySelector(".closure-sub")?.textContent).toBe(
      "Cumulative net result of the last 3 measured closes.",
    );
    // Peak 10 down to -5 is a fall of 15, not a straight line through zeros.
    expect(container.querySelector("[data-closure-dd]")?.textContent).toBe(
      "Deepest fall 15",
    );
  });

  it("omits the fall when the line never drops below its peak", () => {
    const trades = [
      { pnl_net: 2, closed_ts: "2026-12-12T09:00:00" },
      { pnl_net: 3, closed_ts: "2026-12-12T10:00:00" },
    ];
    const { container } = render(<ClosureChart trades={trades} />);
    expect(container.querySelector("[data-closure-dd]")).toBeNull();
  });
});
