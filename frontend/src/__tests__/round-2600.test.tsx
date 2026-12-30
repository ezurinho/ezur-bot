import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { RepoAgentInfo } from "../types";
import {
  repoAgentBlockedLines,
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
  report_line: "agent: Verify data manifests · hit rate 80% (4/5) · 1 blocked",
  hit_rate: 0.8,
  wins: 4,
  tries: 5,
  blocked: [
    {
      kind: "fix_docs_index",
      context: "docs/README.md",
      failures: 2,
      since: "2026-12-29T20:00:00Z",
      until: "2026-12-29T20:30:00Z",
      cooldown_minutes: 30,
      retry_in_s: 900,
      cooling: true,
    },
  ],
  per_kind: {
    fix_version_consistency: {
      wins: 4,
      losses: 1,
      tries: 5,
      rate: 5 / 7,
      recency_rate: 0.7,
      streak: 1,
      confidence: 5 / 7,
      last: "2026-12-29T20:10:00Z",
      contexts: {
        "version-files": {
          wins: 4,
          losses: 1,
          tries: 5,
          rate: 5 / 7,
          streak: 1,
          last: "2026-12-29T20:10:00Z",
        },
      },
    },
  },
  last: {
    ts: "2026-12-29T20:10:00Z",
    kind: "fix_version_consistency",
    context: "version-files",
    title: "Sync version spots",
    ok: true,
    probe: true,
    detail: "updated 4 version files to 0.26.0",
  },
  memory_path: ".agent/memory.json",
};

beforeEach(() => {
  vi.clearAllMocks();
  api.repoAgent.mockResolvedValue(INFO);
  api.runRepoAgent.mockResolvedValue({
    report_line: "agent: Verify data manifests · hit rate 83% (5/6) · 0 blocked",
    memory: {
      hit_rate: 5 / 6,
      wins: 5,
      tries: 6,
      blocked: [],
      per_kind: INFO.per_kind,
      last: { title: "Verify data manifests", ok: true },
    },
  });
});

describe("repo agent learning lines (0.26.0)", () => {
  it("shows confidence and failure streak in the kind tooltip", () => {
    expect(repoAgentKindLines(INFO)).toEqual([
      "fix_version_consistency: 4/5 wins, rate 71%, confidence 71%, streak 1",
    ]);
  });

  it("keeps the old format when the new fields are missing", () => {
    const plain: RepoAgentInfo = {
      ...INFO,
      per_kind: {
        refresh_manifests: { wins: 2, losses: 1, tries: 3, rate: 0.75 },
      },
    };
    expect(repoAgentKindLines(plain)).toEqual(["refresh_manifests: 2/3 wins, rate 75%"]);
  });

  it("shows the cooldown retry time for blocked actions", () => {
    expect(repoAgentBlockedLines(INFO)).toEqual([
      "fix_docs_index (docs/README.md) after 2 failures, retry in 15m",
    ]);
    const expired: RepoAgentInfo = {
      ...INFO,
      blocked: [
        {
          kind: "fix_docs_index",
          context: "docs/README.md",
          failures: 2,
          until: "2026-12-29T20:30:00Z",
          retry_in_s: 0,
          cooling: false,
        },
      ],
    };
    expect(repoAgentBlockedLines(expired)).toEqual([
      "fix_docs_index (docs/README.md) after 2 failures, retry now",
    ]);
    const legacy: RepoAgentInfo = {
      ...INFO,
      blocked: [{ kind: "fix_docs_index", context: "docs/README.md", failures: 2 }],
    };
    expect(repoAgentBlockedLines(legacy)).toEqual([
      "fix_docs_index (docs/README.md) after 2 failures",
    ]);
  });

  it("puts the memory path, kinds and cooldowns in the tooltip", () => {
    const title = repoAgentTitle(INFO);
    expect(title).toContain("Memory: .agent/memory.json");
    expect(title).toContain("confidence 71%");
    expect(title).toContain("retry in 15m");
  });
});

describe("the repo agent row with the 0.26.0 payload", () => {
  it("renders the one line, the tooltip and refreshes after Run now", async () => {
    const { container } = render(<RepoAgentRow />);
    await waitFor(() => expect(container.querySelector("[data-repo-agent]")).not.toBeNull());
    const row = container.querySelector("[data-repo-agent]") as HTMLElement;
    const line = row.querySelector("[data-repo-agent-line]") as HTMLElement;
    expect(repoAgentLine(INFO)).toBe("agent: Verify data manifests · hit rate 80% (4/5) · 1 blocked");
    expect(line.textContent).toBe(INFO.report_line);
    expect(line.getAttribute("title")).toContain("retry in 15m");
    expect(row.getAttribute("data-agent-blocked-count")).toBe("1");
    fireEvent.click(row.querySelector("[data-repo-agent-run]") as HTMLButtonElement);
    await waitFor(() => expect(api.runRepoAgent).toHaveBeenCalledWith(false));
    await waitFor(() =>
      expect(row.querySelector("[data-repo-agent-line]")?.textContent).toBe(
        "agent: Verify data manifests · hit rate 83% (5/6) · 0 blocked",
      ),
    );
    expect(row.getAttribute("data-agent-blocked-count")).toBe("0");
  });
});
