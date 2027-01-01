import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { repoAgentLine, repoAgentTitle } from "../repoAgent";
import type { RepoAgentInfo } from "../types";

/**
 * One-line row for the repo agent: the last decision, the hit rate and the
 * blocked count. It reads the committed memory through the local API and can
 * run one cycle by hand. Nothing is shown when the server does not have it.
 */
export function RepoAgentRow() {
  const [info, setInfo] = useState<RepoAgentInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (typeof api.repoAgent !== "function") return;
    Promise.resolve(api.repoAgent())
      .then((res) => {
        if (res && typeof res === "object") setInfo(res);
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const run = async () => {
    if (busy || typeof api.runRepoAgent !== "function") return;
    setBusy(true);
    setError(null);
    try {
      const report = await api.runRepoAgent(false);
      if (report && typeof report === "object" && report.memory) {
        setInfo((previous) => ({
          ...(previous ?? {}),
          ...report.memory,
          report_line: report.report_line ?? previous?.report_line,
          last: report.memory?.last ?? previous?.last,
        }));
      } else {
        load();
      }
    } catch (cause) {
      setError(cause instanceof Error && cause.message ? cause.message : "could not run the repo agent");
    } finally {
      setBusy(false);
    }
  };

  if (!info) return null;
  const blocked = info.blocked?.length ?? 0;
  const bad = info.last?.ok === false;
  const canRun = info.available !== false && typeof api.runRepoAgent === "function";
  return (
    <section
      className="repo-agent-row"
      data-repo-agent
      data-agent-available={info.available ? "yes" : "no"}
      data-agent-blocked-count={blocked}
      data-agent-last-ok={info.last?.ok === false ? "no" : "yes"}
      data-agent-trend={info.trend?.direction || undefined}
    >
      <span className={`repo-agent-dot${bad ? " is-bad" : ""}`} aria-hidden="true" />
      <span className="repo-agent-tag">Repo agent</span>
      <p className="repo-agent-line" data-repo-agent-line title={repoAgentTitle(info) || undefined}>
        {repoAgentLine(info)}
      </p>
      {canRun ? (
        <button
          type="button"
          className="repo-agent-run"
          data-repo-agent-run
          disabled={busy}
          onClick={() => void run()}
        >
          {busy ? "Running…" : "Run now"}
        </button>
      ) : null}
      {error ? (
        <span className="repo-agent-error" role="alert" data-repo-agent-error>
          {error}
        </span>
      ) : null}
    </section>
  );
}
