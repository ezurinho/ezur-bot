import { describe, expect, it } from "vitest";

import { rejectionAge } from "../rejectionAge";

const NOW = Date.parse("2026-12-04T12:00:00Z");

function ago(ms: number): string {
  return new Date(NOW - ms).toISOString();
}

describe("edad del ultimo rechazo", () => {
  it("bajo un minuto se lee como <1m", () => {
    expect(rejectionAge(ago(30_000), NOW)).toBe("<1m");
  });

  it("los minutos se leen en minutos", () => {
    expect(rejectionAge(ago(3 * 60_000), NOW)).toBe("3m");
  });

  it("las horas se leen en horas", () => {
    expect(rejectionAge(ago(2 * 3_600_000), NOW)).toBe("2h");
  });

  it("los dias se leen en dias", () => {
    expect(rejectionAge(ago(3 * 86_400_000), NOW)).toBe("3d");
  });

  it("una marca rota no tiene edad", () => {
    expect(rejectionAge("no es una fecha", NOW)).toBeNull();
  });

  it("sin marca tampoco hay edad", () => {
    expect(rejectionAge(null, NOW)).toBeNull();
    expect(rejectionAge(undefined, NOW)).toBeNull();
  });

  it("una marca muy en el futuro no se inventa", () => {
    expect(rejectionAge(ago(-2 * 3_600_000), NOW)).toBeNull();
  });

  it("un desfase pequeno se cuenta como reciente", () => {
    expect(rejectionAge(ago(-30_000), NOW)).toBe("<1m");
  });
});
