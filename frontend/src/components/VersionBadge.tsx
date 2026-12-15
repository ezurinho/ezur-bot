import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { UpdateInfo } from "../api";

const CACHE_KEY = "ezur.update";
const TTL_MS = 10 * 60 * 1000;

function readCache(): UpdateInfo | null {
  try {
    const raw = window.sessionStorage.getItem(CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { at: number; info: UpdateInfo };
    if (!parsed?.info || Date.now() - parsed.at > TTL_MS) return null;
    return parsed.info;
  } catch {
    return null;
  }
}

function writeCache(info: UpdateInfo): void {
  try {
    window.sessionStorage.setItem(CACHE_KEY, JSON.stringify({ at: Date.now(), info }));
  } catch {
    /* without sessionStorage is checked once per load: not a bug */
  }
}

/** One short line from the release body, without markdown or empty bullets. */
export function shortNotes(notes: string | null | undefined, max = 150): string {
  const line = String(notes ?? "")
    .split(/\r?\n/)
    .map((part) => part.trim())
    // A version heading is not a note; the first bullet or sentence is.
    .filter((part) => part.length > 0 && !/^#+\s/.test(part))
    .map((part) =>
      part
        .replace(/^[-*]\s*/, "")
        .replace(/[*_`]/g, "")
        .trim(),
    )
    .find((part) => part.length > 0);
  if (!line) return "";
  return line.length > max ? `${line.slice(0, max - 1).trimEnd()}…` : line;
}

/**
 * The version that runs, and if there is another published one.
 *
 * The chip is visible in both UI modes: a release is not a detail of the
 * advanced view. When the release carries `ezur.exe` and a sha256 digest the
 * button installs from here; otherwise it links to the release. `what's new`
 * opens the first useful line of the release body and the release page. When
 * the body is empty or the check is offline it reads the shipped changelog
 * for the running version, so the chip always says what is new.
 */
export function VersionBadge() {
  const [info, setInfo] = useState<UpdateInfo | null>(readCache);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const chip = useRef<HTMLButtonElement | null>(null);

  // Escape closes the notes and puts the focus back on the chip; a click
  // outside closes it too. The dialog is small and sits over the header.
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      chip.current?.focus();
    };
    const onDown = (event: MouseEvent) => {
      const node = event.target as Node | null;
      if (node && chip.current?.closest(".update-chip")?.contains(node)) return;
      setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onDown);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onDown);
    };
  }, [open]);

  useEffect(() => {
    if (info) return;
    let alive = true;
    api
      .update()
      .then((payload) => {
        if (!alive || !payload?.current) return;
        setInfo(payload);
        writeCache(payload);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [info]);

  const install = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.installUpdate();
      // The server exits after the new process starts. This label stays on
      // screen only for the short gap before the window closes.
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "the update failed");
      setBusy(false);
    }
  };

  const current = info?.current ?? "";
  const latest = info?.latest ?? "";
  const available = Boolean(info?.available);
  const note = shortNotes(info?.notes) || shortNotes(info?.local_notes);
  const label = available ? `v${current} → v${latest}` : current ? `v${current}` : "v—";

  return (
    <div className="update-chip" data-update={available ? "available" : info ? "current" : "pending"}>
      <button
        ref={chip}
        type="button"
        className={`badge${available ? " badge-update" : ""}`}
        aria-expanded={open}
        aria-controls="update-notes"
        onClick={() => setOpen((value) => !value)}
        title={
          error ??
          (info?.error
            ? `could not check: ${info.error}`
            : latest
              ? `${latest} is published: open for the notes`
              : "installed version: open for the release notes")
        }
      >
        {label}
      </button>
      {open ? (
        <div className="update-pop" id="update-notes" role="dialog" aria-label="update notes">
          <p className="update-pop-line">{note || "the release has no short note."}</p>
          {info?.url ? (
            <a className="update-pop-link" href={info.url} target="_blank" rel="noreferrer">
              release page
            </a>
          ) : null}
          {available && info?.asset_url ? (
            <button type="button" className="update-pop-install" onClick={install} disabled={busy}>
              {busy ? "restarting…" : "install and restart"}
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
