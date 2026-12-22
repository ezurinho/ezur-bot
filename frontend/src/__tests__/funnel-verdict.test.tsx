import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { FunnelPanel, verdictWord, type FunnelPayload } from "../pages/Stats";

describe("verdictWord", () => {
  it("turns the server verdicts into English", () => {
    expect(verdictWord("APROBADA")).toBe("approved");
    expect(verdictWord("RECHAZADA")).toBe("rejected");
    expect(verdictWord("INCONCLUSO")).toBe("inconclusive");
    expect(verdictWord("")).toBe("no verdict");
  });
});

describe("FunnelPanel", () => {
  it("never prints the Spanish verdict key on screen", () => {
    const funnel: FunnelPayload = {
      stages: {
        experiments: 30,
        strategies: 2,
        datasets: 3,
        rejected: 30,
        inconclusive: 0,
        approved: 0,
      },
      verdicts: { RECHAZADA: 30 },
      survival_rate: 0,
      by_strategy: {
        donchian: { experiments: 30, verdicts: { RECHAZADA: 30 } },
      },
    };
    const { container } = render(<FunnelPanel funnel={funnel} />);
    expect(screen.getByText(/donchian/)).toBeInTheDocument();
    expect(container.textContent).toContain("rejected 30");
    expect(container.textContent).not.toContain("RECHAZADA");
    expect(container.textContent).not.toContain("RECHASADA");
  });
});
