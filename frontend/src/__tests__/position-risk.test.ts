import { describe, expect, it } from "vitest";
import { positionRiskView } from "../position-risk";

describe("positionRiskView", () => {
  it("calcula el porcentaje real y lo compara con el configurado", () => {
    const view = positionRiskView(2.4071, 24315.43, 1.0625);

    expect(view.pct).toBeCloseTo(0.0099, 4);
    expect(view.configuredPct).toBe(1.0625);
    expect(view.comparison).toBe("below");
    expect(view.tone).toBe("warn");
  });

  it("marca en línea cuando el riesgo real coincide con el perfil", () => {
    const view = positionRiskView(258.35, 24315.43, 1.0625);

    expect(view.pct).toBeCloseTo(1.0625, 3);
    expect(view.comparison).toBe("aligned");
    expect(view.tone).toBe("good");
  });

  it("marca por encima cuando el stop arriesga más de lo configurado", () => {
    const view = positionRiskView(400, 24315.43, 1.0625);

    expect(view.comparison).toBe("above");
    expect(view.tone).toBe("bad");
  });

  it("no inventa un porcentaje sin posición o sin equity", () => {
    expect(positionRiskView(null, 24315.43, 1.0625).pct).toBeNull();
    expect(positionRiskView(undefined, 24315.43, 1.0625).pct).toBeNull();
    expect(positionRiskView(10, 0, 1.0625).pct).toBeNull();
  });

  it("muestra el porcentaje aunque el perfil no declare riesgo", () => {
    const view = positionRiskView(100, 10_000, null);

    expect(view.pct).toBeCloseTo(1);
    expect(view.configuredPct).toBeNull();
    expect(view.comparison).toBeNull();
  });
});
