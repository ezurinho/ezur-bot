import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PositionRiskLine } from "../components/PositionRiskLine";

describe("PositionRiskLine", () => {
  it("muestra el risk real, el configurado y la comparación", () => {
    render(
      <PositionRiskLine
        openRisk={2.4071}
        equity={24315.43}
        configuredPct={1.0625}
      />,
    );

    const line = screen.getByText(/Risk real/);
    expect(line).toHaveTextContent("Risk real");
    expect(line).toHaveTextContent("del equity");
    expect(line).toHaveTextContent("configurado");
    expect(line).toHaveTextContent("far below");
    expect(line).toHaveClass("tone-warn");
  });

  it("no pinta nada cuando no hay risk que mostrar", () => {
    const { container } = render(
      <PositionRiskLine openRisk={null} equity={24315.43} configuredPct={1} />,
    );

    expect(container).toBeEmptyDOMElement();
  });
});