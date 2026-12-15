import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { THEMES, ThemeProvider } from "../theme";
import { ThemePicker } from "../components/ThemePicker";

describe("RGB theme", () => {
  beforeEach(() => {
    window.localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      configurable: true,
      value: (query: string) => ({
        matches: query.includes("dark"),
        media: query,
        onchange: null,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        addListener: vi.fn(),
        removeListener: vi.fn(),
        dispatchEvent: vi.fn(),
      }),
    });
  });

  it("is offered by the picker and saved like any other theme", () => {
    expect(THEMES.map((item) => item.id)).toContain("rgb");
    render(
      <ThemeProvider>
        <ThemePicker />
      </ThemeProvider>,
    );
    act(() => screen.getByLabelText(/Theme:/).click());
    act(() => screen.getByText("RGB").click());
    expect(document.documentElement.dataset.theme).toBe("rgb");
    expect(window.localStorage.getItem("ezur.theme")).toBe("rgb");
  });

  it("keeps wraith as the default when nothing is saved", () => {
    render(
      <ThemeProvider>
        <ThemePicker />
      </ThemeProvider>,
    );
    expect(document.documentElement.dataset.theme).toBe("wraith");
  });
});
