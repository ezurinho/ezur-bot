import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { RepoAgentInfo } from "../types";
import {
  repoAgentBlockedLines,
  repoAgentKindLines,
  repoAgentLine,
  repoAgentTitle,
  repoAgentTrendLine,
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
  report_line: "agent: Verify action pins · hit rate 100% (25/25) · 0 blocked",
  hit_rate: 1,
  wins: 25,
  tries: 25,
  recent: { window: 10, wins: 10, tries: 10, rate: 1 },
  trend: { direction: "cooling", recent_rate: 0.7, overall_rate: 10 / 13, delta: 0.7 - 10 / 13 },
  blocked: [],
  per_kind: {
    refresh_manifests: {
      wins: 5,
      losses: 0,
      tries: 5,
      rate: 6 / 7,
      win_streak: 4,
      recent: { window: 10, wins: 5, tries: 5, rate: 1 },
      contexts: {
        data: {
          wins: 5,
          losses: 0,
          tries: 5,
          rate: 6 / 7,
          win_streak: 4,
        },
      },
    },
  },
  last: {
    ts: "2026-12-31T23:14:48Z",
    kind: "verify_action_pins",
    context: ".github/workflows",
    title: "Verify action pins",
    ok: true,
    detail: "24 action pins pinned to a commit with a version label; 1 local action exists",
  },
  memory_path: ".agent/memory.json",
};

beforeEach(() => {
  vi.clearAllMocks();
  api.repoAgent.mockResolvedValue(INFO);
});

describe("repo agent trend and blocked detail lines (0.38.0)", () => {
  it("builds the trend line from the summary rates", () => {
    expect(repoAgentTrendLine(INFO)).toBe("Trend: cooling (recent 70% vs overall 77%)");
    expect(repoAgentTrendLine({})).toBe("");
    expect(repoAgentTrendLine({ trend: { direction: "" } })).toBe("");
  });

  it("adds the trend line to the tooltip title", () => {
    const title = repoAgentTitle(INFO);
    expect(title).toContain("Memory: .agent/memory.json");
    expect(title).toContain("Trend: cooling (recent 70% vs overall 77%)");
    expect(title).toContain("refresh_manifests: 5/5 wins, rate 86%, win streak 4, recent 5/5");
  });

  it("shows the newest failure detail on blocked lines", () => {
    const blocked: RepoAgentInfo = {
      ...INFO,
      blocked: [
        {
          kind: "fix_docs_index",
          context: "docs/README.md",
          failures: 2,
          since: "2026-12-31T20:00:00Z",
          until: "2026-12-31T20:30:00Z",
          retry_in_s: 600,
          cooling: true,
          last_detail: "docs/README.md\n misses a doc",
          last_ts: "2026-12-31T20:00:00Z",
        },
        {
          kind: "verify_ruff",
          context: "lint",
          failures: 3,
          until: "2026-12-31T20:00:00Z",
          last_detail: "x".repeat(150),
        },
      ],
    };
    const lines = repoAgentBlockedLines(blocked);
    expect(lines[0]).toBe("fix_docs_index (docs/README.md) after 2 failures, retry in 10m, last: docs/README.md misses a doc");
    expect(lines[1]).toMatch(/^verify_ruff \(lint\) after 3 failures, retry now, last: x{119}…$/);
    expect(repoAgentTitle(blocked)).toContain("last: docs/README.md misses a doc");
    expect(repoAgentBlockedLines({ ...INFO, blocked: [{ kind: "k", context: "c", failures: 2 }] })).toEqual([
      "k (c) after 2 failures",
    ]);
  });

  it("keeps the old tooltip when trend, recent and last detail are missing", () => {
    const plain: RepoAgentInfo = {
      ...INFO,
      trend: undefined,
      per_kind: {
        refresh_manifests: {
          wins: 2,
          losses: 1,
          tries: 3,
          rate: 0.75,
        },
      },
    };
    expect(repoAgentTrendLine(plain)).toBe("");
    expect(repoAgentTitle(plain)).not.toContain("Trend:");
    expect(repoAgentKindLines(plain)).toEqual(["refresh_manifests: 2/3 wins, rate 75%"]);
    expect(repoAgentLine(plain)).toBe(INFO.report_line);
  });
});

describe("the repo agent row with the 0.38.0 payload", () => {
  it("exposes the trend and shows it in the tooltip", async () => {
    const { container } = render(<RepoAgentRow />);
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    const row = container.querySelector("[data-repo-agent]") as HTMLElement;
    const line = row.querySelector("[data-repo-agent-line]") as HTMLElement;
    expect(line.textContent).toBe(INFO.report_line);
    expect(line.getAttribute("title")).toContain("Trend: cooling (recent 70% vs overall 77%)");
    expect(row.getAttribute("data-agent-trend")).toBe("cooling");
  });

  it("omits the trend attribute when the payload has no trend", async () => {
    api.repoAgent.mockResolvedValue({ ...INFO, trend: undefined });
    const { container } = render(<RepoAgentRow />);
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    const row = container.querySelector("[data-repo-agent]") as HTMLElement;
    expect(row.getAttribute("data-agent-trend")).toBeNull();
  });
});
