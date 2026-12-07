import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { LinkBanner } from "../components/LinkBanner";
import { linkBanner } from "../utils";

const NOW = 1_800_000_000_000;

describe("dead link poster on screen", () => {
  it("advertised as status, not just color", () => {
    const info = linkBanner("closed", NOW - 10_000, NOW);
    if (!info) throw new Error("the poster should exist");
    render(<LinkBanner info={info} onRetry={() => undefined} />);
    const status = screen.getByRole("status");
    expect(status).toHaveTextContent("No connection to ezur");
    expect(status).toHaveTextContent(/10 s ago/);
    expect(status).toHaveAttribute("data-link-tone", "bad");
  });

  it("retry button calls without reloading the page", () => {
    const info = linkBanner("connecting", NOW - 5_000, NOW);
    if (!info) throw new Error("the poster should exist");
    const onRetry = vi.fn();
    render(<LinkBanner info={info} onRetry={onRetry} />);
    fireEvent.click(screen.getByRole("button", { name: "Reintentar ahora" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});