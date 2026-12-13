import { useEffect, useState } from "react";
import { api, type UpdateInfo } from "../api";
import { useStore } from "../store";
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
  if (!missing.length) missing.push("Nothing. The app has the state it needs.");
  if (input.updateError) missing.push(`Release check: ${input.updateError}`);

  const last = (input.error || input.updateError || "").trim();
  const seconds = input.lastUpdate === null
    ? null
    : Math.round(Math.max(0, input.now - input.lastUpdate) / 1000);
  const fresh = seconds === null
    ? "No state received."
    : `Last state ${seconds}s ago.`;

  return [
    { label: "Installed version", value: installed, ok: true },
    { label: "New release", value: release, ok: Boolean(latest && latest === installed) },
    { label: "Account and browser", value: `${connected ? "Browser connected." : "Browser not connected."} ${account}`, ok: connected && paper },
    { label: "Missing data", value: missing.join(" "), ok: Boolean(input.snapshot && connected && paper) },
    { label: "Last error", value: last || "None.", ok: !last },
    { label: "Last update", value: fresh, ok: input.lastUpdate !== null },
  ];
}

export function SetupCheckPage() {
  const { snapshot, connection, error, lastUpdate } = useStore();
  const [update, setUpdate] = useState<UpdateInfo | null>(null);
  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    let cancelled = false;
    api.update().then((info) => { if (!cancelled) setUpdate(info); }).catch(() => undefined);
    const timer = window.setInterval(() => setNow(Date.now()), 5000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, []);

  const lines = setupLines({
    installed: update?.current ?? "unknown",
    latest: update?.latest ?? null,
    updateError: update?.error ?? null,
    connection,
    snapshot,
    error,
    lastUpdate,
    now,
  });

  return (
    <div className="page">
      <h2 className="page-title">Check my setup</h2>
      <p className="muted small">Read-only. Nothing is changed. Works without a broker account.</p>
      <section className="card doctor-card" data-setup-check>
        <ul className="doctor-list">
          {lines.map((line) => (
            <li key={line.label} data-doctor-line={line.label}>
              <span>{line.label}</span>
              <b className={line.ok ? "tone-good" : "tone-warn"}>{line.value}</b>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
