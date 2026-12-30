import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { RepoAgentInfo } from "../types";
import {
  repoAgentContextLines,
  repoAgentKindLines,
  repoAgentLine,
  repoAgentTitle,
} from "../repoAgent";

const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    repoAgent: vi.fn(),
    runRepoAgent: vi.fn(),
  };
  return new Proxy(known, {
    get(target, key) {
      if (typeof key === "string" && !(key in target)) {
        target[key] = vi.fn().mockResolvedValue(undefined);
      }
      return target[key as string];
    },
  });
});

vi.mock("../api", () => ({ api }));

import { RepoAgentRow } from "../components/RepoAgentRow";

const INFO: RepoAgentInfo = {
  available: true,
  report_line: "agent: Verify agent memory · hit rate 100% (7/7) · 0 blocked",
  hit_rate: 1,
  wins: 7,
  tries: 7,
  blocked: [],
  per_kind: {
    refresh_manifests: {
      wins: 5,
      losses: 0,
      tries: 5,
      rate: 6 / 7,
      recency_rate: 0.85,
      streak: 0,
      win_streak: 4,
      confidence: 5 / 7,
      last: "2026-12-30T07:40:00Z",
      contexts: {
        data: {
          wins: 5,
          losses: 0,
          tries: 5,
          rate: 6 / 7,
          recency_rate: 0.85,
          confidence: 5 / 7,
          streak: 0,
          win_streak: 4,
          last: "2026-12-30T07:40:00Z",
        },
      },
    },
  },
  last: {
    ts: "2026-12-30T07:41:00Z",
    kind: "repair_memory",
    context: ".agent/memory.json",
    title: "Verify agent memory",
    ok: true,
    detail: "agent memory already valid",
  },
  memory_path: ".agent/memory.json",
};

beforeEach(() => {
  vi.clearAllMocks();
  api.repoAgent.mockResolvedValue(INFO);
});

describe("repo agent win streak lines (0.28.0)", () => {
  it("shows the win streak in the kind and scope tooltip lines", () => {
    expect(repoAgentKindLines(INFO)).toEqual([
      "refresh_manifests: 5/5 wins, rate 86%, confidence 71%, win streak 4",
    ]);
    expect(repoAgentContextLines(INFO)).toEqual([
      "  refresh_manifests · data: 5/5 wins, rate 86%, confidence 71%, win streak 4",
    ]);
    expect(repoAgentTitle(INFO)).toContain("win streak 4");
  });

  it("keeps the old format when win_streak is missing or zero", () => {
    const plain: RepoAgentInfo = {
      ...INFO,
      per_kind: {
        refresh_manifests: {
          wins: 2,
          losses: 1,
          tries: 3,
          rate: 0.75,
          win_streak: 0,
          contexts: { data: { wins: 2, losses: 1, tries: 3, rate: 0.75 } },
        },
      },
    };
    expect(repoAgentKindLines(plain)).toEqual(["refresh_manifests: 2/3 wins, rate 75%"]);
    expect(repoAgentContextLines(plain)).toEqual(["  refresh_manifests · data: 2/3 wins, rate 75%"]);
    expect(repoAgentLine(plain)).toBe("agent: Verify agent memory · hit rate 100% (7/7) · 0 blocked");
  });
});

describe("the repo agent row with the 0.28.0 payload", () => {
  it("renders the line and the win streak tooltip", async () => {
    const { container } = render(<RepoAgentRow />);
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    const row = container.querySelector("[data-repo-agent]") as HTMLElement;
    const line = row.querySelector("[data-repo-agent-line]") as HTMLElement;
    expect(line.textContent).toBe(INFO.report_line);
    expect(line.getAttribute("title")).toContain("win streak 4");
    expect(row.getAttribute("data-agent-blocked-count")).toBe("0");
    expect(row.getAttribute("data-agent-last-ok")).toBe("yes");
  });
});
