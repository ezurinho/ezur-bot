import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { THEMES, ThemeProvider } from "../theme";
import { ThemePicker } from "../components/ThemePicker";

const css = readFileSync(resolve(__dirname, "../styles.css"), "utf8");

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

  it("animates a registered hue property and uses it for accent and title", () => {
    expect(css).toMatch(/@property\s+--ez-hue\s*\{[^}]*syntax:\s*"<number>"/);
    expect(css).toMatch(/@keyframes\s+ez-rgb-hue/);
    expect(css).toMatch(/:root\[data-theme="rgb"\][^}]*animation:\s*ez-rgb-hue/s);
    expect(css).toMatch(/:root\[data-theme="rgb"\][\s\S]*?--accent:\s*hsl\(var\(--ez-hue\)/);
    expect(css).toMatch(/:root\[data-theme="rgb"\]\s+\.brand-name\s*\{[^}]*hsl\(var\(--ez-hue\)/);
    // No gradients or glows in the RGB skin.
    const rgbBlock = css.slice(css.indexOf('@property --ez-hue'));
    expect(rgbBlock).not.toMatch(/linear-gradient|radial-gradient/);
    expect(rgbBlock).toMatch(/--glow-accent:\s*none/);
  });

  it("freezes the hue under reduce-motion", () => {
    expect(css).toMatch(
      /@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{\s*:root\[data-theme="rgb"\]\s*\{[^}]*animation:\s*none[^}]*--ez-hue:\s*190/s,
    );
  });
});
