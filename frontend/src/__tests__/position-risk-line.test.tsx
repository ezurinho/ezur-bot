import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PositionRiskLine } from "../components/PositionRiskLine";

describe("PositionRiskLine", () => {
  it("shows the real risk, the configured risk and the comparison", () => {
    render(
      <PositionRiskLine
        openRisk={2.4071}
        equity={24315.43}
        configuredPct={1.0625}
      />,
    );

    const line = screen.getByText(/Actual risk/);
    expect(line).toHaveTextContent("Actual risk");
    expect(line).toHaveTextContent("of equity");
    expect(line).toHaveTextContent("configured");
    expect(line).toHaveTextContent("far below");
    expect(line).toHaveClass("tone-warn");
  });

  it("it doesn't matter when there is no risk to show", () => {
    const { container } = render(
      <PositionRiskLine openRisk={null} equity={24315.43} configuredPct={1} />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});