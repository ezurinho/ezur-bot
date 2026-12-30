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
  report_line: "agent: Verify docs index · hit rate 83% (5/6) · 0 blocked",
  hit_rate: 5 / 6,
  wins: 5,
  tries: 6,
  blocked: [],
  per_kind: {
    fix_docs_index: {
      wins: 3,
      losses: 0,
      tries: 3,
      rate: 4 / 5,
      recency_rate: 0.78,
      streak: 0,
      confidence: 3 / 5,
      last: "2026-12-30T01:20:00Z",
      contexts: {
        "docs/README.md": {
          wins: 3,
          losses: 0,
          tries: 3,
          rate: 4 / 5,
          recency_rate: 0.78,
          confidence: 3 / 5,
          streak: 0,
          last: "2026-12-30T01:20:00Z",
        },
      },
    },
    refresh_manifests: {
      wins: 2,
      losses: 1,
      tries: 3,
      rate: 3 / 5,
      recency_rate: 0.6,
      streak: 1,
      confidence: 3 / 5,
      last: "2026-12-30T01:10:00Z",
      contexts: {
        data: {
          wins: 2,
          losses: 1,
          tries: 3,
          rate: 3 / 5,
          recency_rate: 0.6,
          confidence: 3 / 5,
          streak: 1,
          last: "2026-12-30T01:10:00Z",
        },
      },
    },
  },
  last: {
    ts: "2026-12-30T01:20:00Z",
    kind: "fix_docs_index",
    context: "docs/README.md",
    title: "Verify docs index",
    ok: true,
    explore: true,
    detail: "docs index already current",
  },
  memory_path: ".agent/memory.json",
};

beforeEach(() => {
  vi.clearAllMocks();
  api.repoAgent.mockResolvedValue(INFO);
});

describe("repo agent scope lines (0.27.0)", () => {
  it("shows per-scope confidence and rate in the tooltip", () => {
    expect(repoAgentContextLines(INFO)).toEqual([
      "  fix_docs_index · docs/README.md: 3/3 wins, rate 80%, confidence 60%",
      "  refresh_manifests · data: 2/3 wins, rate 60%, confidence 60%, streak 1",
    ]);
    expect(repoAgentTitle(INFO)).toContain("docs/README.md: 3/3 wins, rate 80%, confidence 60%");
    expect(repoAgentTitle(INFO)).toContain("Last action: exploration pick");
  });

  it("keeps the old format when contexts or confidence are missing", () => {
    const plain: RepoAgentInfo = {
      ...INFO,
      last: { title: "Verify data manifests", ok: true },
      per_kind: {
        refresh_manifests: {
          wins: 2,
          losses: 1,
          tries: 3,
          rate: 0.75,
          contexts: { data: { wins: 2, losses: 1, tries: 3, rate: 0.75 } },
        },
      },
    };
    expect(repoAgentContextLines(plain)).toEqual(["  refresh_manifests · data: 2/3 wins, rate 75%"]);
    expect(repoAgentTitle(plain)).not.toContain("exploration pick");
    expect(repoAgentKindLines(plain)).toEqual(["refresh_manifests: 2/3 wins, rate 75%"]);
  });

  it("keeps the one-line report format", () => {
    expect(repoAgentLine(INFO)).toBe("agent: Verify docs index · hit rate 83% (5/6) · 0 blocked");
  });
});

describe("the repo agent row with the 0.27.0 payload", () => {
  it("renders the line and the scope tooltip", async () => {
    const { container } = render(<RepoAgentRow />);
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    const row = container.querySelector("[data-repo-agent]") as HTMLElement;
    const line = row.querySelector("[data-repo-agent-line]") as HTMLElement;
    expect(line.textContent).toBe(INFO.report_line);
    const title = line.getAttribute("title") ?? "";
    expect(title).toContain("docs/README.md: 3/3 wins, rate 80%, confidence 60%");
    expect(title).toContain("Last action: exploration pick");
    expect(row.getAttribute("data-agent-blocked-count")).toBe("0");
    expect(row.getAttribute("data-agent-last-ok")).toBe("yes");
  });
});
