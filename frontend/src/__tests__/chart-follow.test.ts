import { beforeEach, describe, expect, it } from "vitest";
import { createFollowController, resolveRange } from "../chart/follow";

describe("price chart follow policy", () => {
  let host: HTMLDivElement;
  let controller: ReturnType<typeof createFollowController>;
  let detach: () => void;

  beforeEach(() => {
    host = document.createElement("div");
    document.body.appendChild(host);
    controller = createFollowController();
    detach = controller.attach(host);
  });

  const pointer = (type: string, x: number, y = 100) => {
    const target = type === "pointerdown" ? host : window;
    target.dispatchEvent(new MouseEvent(type, { bubbles: true, clientX: x, clientY: y }));
  };

  it("keeps following after a plain click", () => {
    pointer("pointerdown", 100);
    pointer("pointerup", 100);
    expect(controller.follow).toBe(true);
    expect(resolveRange(controller.follow, { from: 5, to: 40 }, 20)).toBe("fit");
  });

  it("stops following after a real drag", () => {
    pointer("pointerdown", 100);
    pointer("pointermove", 120);
    pointer("pointerup", 120);
    expect(controller.follow).toBe(false);
    expect(resolveRange(controller.follow, { from: 5, to: 40 }, 20)).toBe("keep");
  });

  it("stops following after a wheel zoom", () => {
    host.dispatchEvent(new Event("wheel", { bubbles: true }));
    expect(controller.follow).toBe(false);
    expect(resolveRange(controller.follow, { from: 5, to: 40 }, 20)).toBe("keep");
  });

  it("returns to following when the operator asks to fit", () => {
    pointer("pointerdown", 100);
    pointer("pointermove", 120);
    controller.reset();
    expect(controller.follow).toBe(true);
  });

  afterEach(() => {
    detach();
    host.remove();
  });
});
