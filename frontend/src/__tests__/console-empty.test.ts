import { describe, expect, it } from "vitest";

import { consoleEmptyText } from "../pages/Console";

describe("texto vacío de la consola", () => {
  it("no afirma que no hay eventos antes de haberlos pedido", () => {
    expect(
      consoleEmptyText({ events: 0, loaded: false, paused: false, hidden: false }),
    ).toContain("Reading the latest events\u2026");
  });

  it("con eventos cargados el vacío es del filtro, no de la lista", () => {
    expect(
      consoleEmptyText({ events: 12, loaded: true, paused: false, hidden: false }),
    ).toContain("No events with that filter");
  });

  it("con pausa o pestaña oculta explica por qué la lista no se llena", () => {
    expect(
      consoleEmptyText({ events: 0, loaded: true, paused: true, hidden: false }),
    ).toContain("Paused list: Events are loaded when resumed.");
    expect(
      consoleEmptyText({ events: 0, loaded: true, paused: false, hidden: true }),
    ).toContain("Background Tab: Console does not refresh while hidden.");
  });

  it("solo dice que el servidor no tiene eventos tras comprobarlo", () => {
    expect(
      consoleEmptyText({ events: 0, loaded: true, paused: false, hidden: false }),
    ).toContain("The server has no events logged yet.");
  });
});
