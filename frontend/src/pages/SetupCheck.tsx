import { useCallback, useEffect, useState } from "react";
import { api, type UpdateInfo } from "../api";
import { useStore } from "../store";
import { riskBudget } from "../riskBudget";
import { sessionClockView } from "../sessionClock";
import { dailyLossLimitOf, riskGuardView } from "../riskGuard";
import type { SnapshotData } from "../types";

export interface DoctorLine {
  label: string;
  value: string;
  ok: boolean;
}

export interface DoctorInput {
  installed: string;
  latest: string | null;
  updateError?: string | null;
  connection: string;
  snapshot: SnapshotData | null;
  error?: string | null;
  lastUpdate: number | null;
  now: number;
  /** Read-only file checks from the local server. */
  server?: DoctorLine[];
}

/** A state older than this no longer proves that the engine is alive. */
export const STALE_AFTER_SECONDS = 15;

export function agePhrase(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  if (minutes < 60) return rest ? `${minutes}m ${rest}s` : `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  const minuteRest = minutes % 60;
  return minuteRest ? `${hours}h ${minuteRest}m` : `${hours}h`;
}

/** Build the setup lines from saved state. No request and no write. */
export function setupLines(input: DoctorInput): DoctorLine[] {
  const installed = input.installed || "unknown";
  const latest = input.latest;
  let release = "No release check yet.";
  if (latest && latest !== installed) release = `New release ${latest} is ready.`;
  else if (latest) release = `${installed} is the newest release.`;
  else if (input.updateError) release = "Could not check for a release.";

  const connected = input.connection === "open";
  const paper = input.snapshot?.mode === "paper";
  const account = paper
    ? "Paper engine. No broker account is used."
    : input.snapshot
      ? `Engine mode: ${input.snapshot.mode}.`
      : "No engine state yet.";

  const missing: string[] = [];
  if (!input.snapshot) missing.push("Start ezur.exe and wait for the first state.");
  if (input.connection !== "open") {
    missing.push("Check the local server and the browser link.");
  }
  if (!paper) missing.push("This build is paper only. Do not use a live account.");
  if (input.snapshot && !input.snapshot.instruments?.length) {
    missing.push("Load the market instruments in Settings.");
  }
  const complete = missing.length === 0;
  if (complete) missing.push("Nothing. The app has the state it needs.");

  const appError = (input.error || "").trim();
  const updateError = (input.updateError || "").trim();
  const last = appError || (updateError ? `Release check: ${updateError}` : "");
  const seconds = input.lastUpdate === null
    ? null
    : Math.round(Math.max(0, input.now - input.lastUpdate) / 1000);
  const stale = seconds !== null && seconds > STALE_AFTER_SECONDS;
  const fresh = seconds === null
    ? "No state received."
    : `Last state ${agePhrase(seconds)} ago.${stale ? ` Not updated for more than ${STALE_AFTER_SECONDS}s.` : ""}`;

  const risk = input.snapshot?.risk;
  const budget = riskBudget({
    dailyPnl: risk?.daily_pnl ?? 0,
    dailyTrades: risk?.daily_trades ?? 0,
    equity: risk?.equity ?? 0,
    limits: risk?.limits,
  });
  const guard = riskGuardView({
    openRisk: risk?.open_risk,
    equity: risk?.equity,
    configuredPct: risk?.limits?.risk_per_trade_pct,
    dailyLossLimit: dailyLossLimitOf(
      risk?.limits,
      risk?.equity,
      risk?.daily_pnl,
      risk?.limits?.initial_capital,
    ),
  });
  const clock = sessionClockView({
    now: input.now,
    position: input.snapshot?.position ?? null,
    lastUpdate: input.lastUpdate,
  });

  return [
    { label: "Installed version", value: installed, ok: installed !== "unknown" },
    { label: "New release", value: release, ok: Boolean(latest && latest === installed) },
    { label: "Account and browser", value: `${connected ? "Browser connected." : "Browser not connected."} ${account}`, ok: connected && paper },
    { label: "Missing data", value: missing.join(" "), ok: complete },
    { label: "Last error", value: last || "None.", ok: !last },
    { label: "Last update", value: fresh, ok: input.lastUpdate !== null && !stale },
    ...(input.server ?? []),
    {
      label: "Risk budget",
      value: input.snapshot ? budget.doctor : "No engine state yet.",
      ok: input.snapshot ? budget.state !== "blocked" : false,
    },
    {
      label: "Open risk",
      value: input.snapshot ? guard.doctor : "No engine state yet.",
      ok: input.snapshot ? guard.ok : false,
    },
    {
      label: "Session clock",
      value: input.snapshot ? clock.doctor : "No engine state yet.",
      ok: Boolean(input.snapshot),
    },
  ];
}

export interface DoctorSummary {
  passed: number;
  total: number;
  ready: boolean;
  headline: string;
  detail: string;
}

/** Count the exact rows, so the page cannot say "all good" with a failed line. */
export function doctorSummary(lines: DoctorLine[]): DoctorSummary {
  const passed = lines.filter((line) => line.ok).length;
  const total = lines.length;
  const failed = total - passed;
  return {
    passed,
    total,
    ready: failed === 0,
    headline: failed === 0 ? "Ready for paper." : `${failed} ${failed === 1 ? "check needs" : "checks need"} attention.`,
    detail:
      failed === 0
        ? "Every saved check passed. The app still uses paper data only."
        : "Read the amber lines. Each line states what is missing or stale.",
  };
}

/** The copied report is plain text and contains only the visible saved state. */
export function setupReportText(lines: DoctorLine[]): string {
  return [
    "ezur bot · Check my setup",
    ...lines.map((line) => `${line.ok ? "PASS" : "CHECK"} ${line.label}: ${line.value}`),
  ].join("\n");
}

export function SetupCheckPage() {
  const { snapshot, connection, error, lastUpdate } = useStore();
  const [update, setUpdate] = useState<UpdateInfo | null>(null);
  const [doctor, setDoctor] = useState<DoctorLine[] | null>(null);
  const [doctorError, setDoctorError] = useState<string | null>(null);
  const [now, setNow] = useState(Date.now());
  const [copyState, setCopyState] = useState("");
  const [checking, setChecking] = useState(false);

  const loadChecks = useCallback(async () => {
    setChecking(true);
    const [nextUpdate, nextDoctor] = await Promise.allSettled([api.update(), api.doctor()]);
    if (nextUpdate.status === "fulfilled") {
      setUpdate(nextUpdate.value);
    } else {
      setUpdate(
        (current) =>
          current ??
          ({
            current: "unknown",
            latest: null,
            error: nextUpdate.reason instanceof Error ? nextUpdate.reason.message : "the release check failed",
          } as UpdateInfo),
      );
    }
    if (nextDoctor.status === "fulfilled") {
      setDoctor(nextDoctor.value.checks);
      setDoctorError(null);
    } else {
      setDoctorError("The local file check did not answer.");
    }
    setCopyState(
      nextUpdate.status === "fulfilled" && nextDoctor.status === "fulfilled"
        ? "Release and file checks are current."
        : "A check did not answer. Read the amber lines.",
    );
    setChecking(false);
  }, []);

  useEffect(() => {
    let cancelled = false;
    api.update().then((info) => { if (!cancelled) setUpdate(info); }).catch(() => undefined);
    api
      .doctor()
      .then((result) => {
        if (cancelled) return;
        setDoctor(result.checks);
        setDoctorError(null);
      })
      .catch(() => {
        if (!cancelled) setDoctorError("The local file check did not answer.");
      });
    const timer = window.setInterval(() => setNow(Date.now()), 5000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, []);

  const serverLines: DoctorLine[] = doctor ?? [
    {
      label: "App files",
      value: doctorError ?? "Reading the local files…",
      ok: false,
    },
  ];
  const lines = setupLines({
    installed: update?.current ?? "unknown",
    latest: update?.latest ?? null,
    updateError: update?.error ?? null,
    connection,
    snapshot,
    error,
    lastUpdate,
    now,
    server: serverLines,
  });
  const summary = doctorSummary(lines);

  const copy = async () => {
    const report = setupReportText(lines);
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(report);
      } else {
        const area = document.createElement("textarea");
        area.value = report;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.left = "-9999px";
        document.body.appendChild(area);
        area.select();
        const copied = document.execCommand("copy");
        area.remove();
        if (!copied) throw new Error("copy was refused");
      }
      setCopyState("Report copied. It contains saved state only.");
    } catch {
      setCopyState("The browser did not copy the report. Select the lines and copy them.");
    }
  };

  return (
    <div className="page">
      <h2 className="page-title">Check my setup</h2>
      <p className="muted small">Read-only. Nothing is changed. Works without a broker account.</p>
      <section className={`card doctor-card ${summary.ready ? "doctor-ready" : "doctor-attention"}`} data-setup-check data-ready={summary.ready ? "true" : "false"}>
        <header className="card-header">
          <h3>{summary.headline}</h3>
          <span
            className={`badge ${summary.ready ? "tone-good" : "tone-warn"}`}
            data-doctor-count
            role="status"
            aria-live="polite"
          >
            {summary.passed}/{summary.total} checks pass
          </span>
        </header>
        <p className={summary.ready ? "tone-good small" : "tone-warn small"} data-doctor-summary>
          {summary.detail}
        </p>
        <ul className="doctor-list">
          {lines.map((line) => (
            <li key={line.label} data-doctor-line={line.label}>
              <span>{line.label}</span>
              <b className={line.ok ? "tone-good" : "tone-warn"}>{line.value}</b>
            </li>
          ))}
        </ul>
        <div className="doctor-actions">
          <button type="button" className="btn btn-ghost" onClick={copy} data-doctor-copy>
            Copy report
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => void loadChecks()}
            disabled={checking}
            data-doctor-recheck
          >
            {checking ? "Checking…" : "Check again"}
          </button>
          <span className="doctor-status" role="status" aria-live="polite" data-doctor-status>
            {copyState}
          </span>
        </div>
      </section>
    </div>
  );
}
