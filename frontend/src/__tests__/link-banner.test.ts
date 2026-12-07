import { describe, expect, it } from "vitest";

import { ageLabel, linkBanner } from "../utils";

describe("edad de los data", () => {
  it("no dice «hace 0 s»: un dato recién llegado es «just now»", () => {
    expect(ageLabel(0)).toBe("`just now`");
    expect(ageLabel(2_000)).toBe("`just now`");
  });

  it("cuenta segundos, minutos y horas con su unidad", () => {
    expect(ageLabel(42_000)).toBe("42 s ago");
    expect(ageLabel(5 * 60_000)).toBe("5 min ago");
    expect(ageLabel(3 * 3_600_000)).toBe("3 h ago");
  });

  it("un reloj que va hacia atrás no produce edades negativas", () => {
    expect(ageLabel(-30_000)).toBe("`just now`");
  });
});

describe("cartel de enlace caído", () => {
  const now = 1_800_000_000_000;

  it("con la conexión abierta no hay cartel", () => {
    expect(linkBanner("open", now - 1_000, now)).toBeNull();
  });

  it("en la primera carga no data no se anuncia una caída", () => {
    // Las páginas ya enseñan su esqueleto; un «sin conexión» aquí sería
    // prematuro y alarmaría antes de saber si hay enlace.
    expect(linkBanner("connecting", null, now)).toBeNull();
  });

  it("cerrado no data dice que no hay nada que enseñar", () => {
    const banner = linkBanner("closed", null, now);
    expect(banner?.tone).toBe("bad");
    expect(banner?.title).toBe("No connection to ezur");
    expect(banner?.detail).toContain("No data from the engine has arrived yet: there is nothing to show.");
  });

  it("cerrado con data fecha el último snapshot y avisa de que nada se actualiza", () => {
    const banner = linkBanner("closed", now - 95_000, now);
    expect(banner?.tone).toBe("bad");
    expect(banner?.detail).toContain("The data on the screen is from 2 min ago: Nothing is being updated.");
    expect(banner?.detail).not.toContain("hace 95");
    expect(banner?.detail).toContain("The data on the screen is from 2 min ago: Nothing is being updated.");
  });

  it("reconectando con data previos es amber, no rojo: se reintenta solo", () => {
    const banner = linkBanner("connecting", now - 20_000, now);
    expect(banner?.tone).toBe("warn");
    expect(banner?.title).toBe("Reconnecting with ezur");
    expect(banner?.detail).toContain("The data on the screen is from 20 s ago. It retries on its own; until it returns, nothing is updated.");
    expect(banner?.detail).toContain("The data on the screen is from 20 s ago. It retries on its own; until it returns, nothing is updated.");
  });
});
