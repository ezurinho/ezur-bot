import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { UpdateInfo } from "../api";
import {
  isInstallingState,
  shouldCheckUpdate,
  shouldReloadForVersion,
  UPDATE_INSTALL_POLL_MS,
  UPDATE_INTERVAL_MS,
} from "../updateSchedule";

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

/**
 * Up to `limit` short lines from the release body: markdown, headings and
 * repeated bullets are stripped so the popover stays a short changelog.
 */
export function shortNotesList(notes: string | null | undefined, limit = 3, max = 140): string[] {
  const clean = (part: string) =>
    part
      .replace(/^[-*+]\s*/, "")
      .replace(/[*_`]/g, "")
      .trim();
  const raw = String(notes ?? "")
    .split(/\r?\n/)
    .map((part) => part.trim())
    // A markdown heading is not a note.
    .filter((part) => part.length > 0 && !/^#+\s/.test(part));
  // When the body has bullets, those are the changelog; plain paragraphs of
  // install steps do not push the bullets out of the popover.
  const bullets = raw.filter((part) => /^[-*+]\s+/.test(part));
  const lines = (bullets.length ? bullets : raw)
    .map(clean)
    .filter((part) => part.length > 0 && !/^(?:ezur bot\s+)?v?\d+\.\d+\.\d+$/i.test(part));
  const unique = lines.filter((line, index) => lines.indexOf(line) === index);
  return unique
    .slice(0, Math.max(0, limit))
    .map((line) => (line.length > max ? `${line.slice(0, max - 1).trimEnd()}…` : line));
}

/** One short line from the release body, without markdown or empty bullets. */
export function shortNotes(notes: string | null | undefined, max = 150): string {
  return shortNotesList(notes, 1, max)[0] ?? "";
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
  const currentRef = useRef<string | null>(info?.current ?? null);

  useEffect(() => {
    currentRef.current = info?.current ?? null;
  }, [info?.current]);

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

  // Automatic check: when the app opens, every ten minutes, and when the window
  // regains focus or the tab becomes visible again. Focus bursts are throttled
  // to one check per minute so the GitHub API is not hammered.
  const lastCheck = useRef<number | null>(null);
  useEffect(() => {
    let alive = true;
    const check = (force: boolean) => {
      const now = Date.now();
      if (!force && !shouldCheckUpdate(lastCheck.current, now)) return;
      lastCheck.current = now;
      api
        .update?.()
        .then((payload) => {
          if (!alive || !payload?.current) return;
          if (shouldReloadForVersion(currentRef.current, payload.current)) {
            window.location.reload();
            return;
          }
          setInfo(payload);
          writeCache(payload);
        })
        .catch(() => undefined);
    };
    check(true);
    const timer = window.setInterval(() => check(false), UPDATE_INTERVAL_MS);
    const onFocus = () => check(false);
    const onVisible = () => {
      if (document.visibilityState === "visible") check(false);
    };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      alive = false;
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  // While the automatic updater downloads or installs, ask often. When the
  // server answers with the new version, reload so the page lands on it.
  useEffect(() => {
    if (!isInstallingState(info?.auto_state)) return undefined;
    const timer = window.setInterval(() => {
      api
        .update?.()
        .then((payload) => {
          if (!payload?.current) return;
          if (shouldReloadForVersion(currentRef.current, payload.current)) {
            window.location.reload();
            return;
          }
          setInfo(payload);
          writeCache(payload);
        })
        .catch(() => undefined);
    }, UPDATE_INSTALL_POLL_MS);
    return () => window.clearInterval(timer);
  }, [info?.auto_state]);

  const install = async () => {
    setBusy(true);
    setError(null);
    try {
      const result = await api.installUpdate();
      // The server restarts in place on the same port (supervisor) or the new
      // exe starts and the old process leaves. Wait until /api/update answers
      // with the new version, then reload: the page lands on the new build.
      const expected = result.version || latest;
      const deadline = Date.now() + 45000;
      let landed = false;
      while (Date.now() < deadline) {
        await new Promise((resolve) => window.setTimeout(resolve, 700));
        try {
          const fresh = await api.update();
          if (!expected || fresh.current === expected || fresh.available === false) {
            landed = true;
            break;
          }
        } catch {
          /* the server is down for a moment while it restarts */
        }
      }
      try {
        window.sessionStorage.removeItem(CACHE_KEY);
      } catch {
        /* storage is optional */
      }
      if (landed) {
        window.location.reload();
        return;
      }
      setError("the server did not come back with the new version; reload the page");
      setBusy(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "the update failed");
      setBusy(false);
    }
  };

  const current = info?.current ?? "";
  const latest = info?.latest ?? "";
  const available = Boolean(info?.available);
  const releaseNotes = shortNotesList(info?.notes);
  const localNotes = shortNotesList(info?.local_notes);
  // A newer release speaks for itself; on the running version the shipped
  // changelog is the changelog, not the release page's install paragraph.
  const notes = available
    ? releaseNotes.length
      ? releaseNotes
      : localNotes
    : localNotes.length
      ? localNotes
      : releaseNotes;
  const label = available ? `v${current} → v${latest}` : current ? `v${current}` : "v—";
  const digest = typeof info?.digest === "string" ? info.digest.replace(/^sha256:/i, "").toLowerCase() : "";
  const shortDigest = /^[0-9a-f]{64}$/.test(digest) ? `${digest.slice(0, 16)}…${digest.slice(-8)}` : "";
  const installing = isInstallingState(info?.auto_state);
  const autoOff = info?.auto_update === false;
  const blockedReason = info?.blocked_reason || info?.signature_error || "";
  const autoText = autoOff
    ? "auto-update is off."
    : installing
      ? "installing the new version…"
      : info?.auto_state === "blocked" && info?.auto_error
        ? `auto-update is waiting: ${info.auto_error}`
        : "auto-update is on: new versions install by themselves.";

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
          {notes.length ? (
            <ul className="update-pop-list" data-update-notes>
              {notes.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          ) : (
            <p className="update-pop-line">the release has no short note.</p>
          )}
          {shortDigest ? (
            <p className="update-pop-line update-pop-sha" data-update-sha title={digest}>
              SHA-256 <code>{shortDigest}</code>
            </p>
          ) : null}
          <p className="update-pop-line" data-update-auto>
            {autoText}
          </p>
          {available && !info?.asset_url ? (
            <p className="update-pop-line" data-update-noasset>
              {info?.error ?? "the release has no ezur.exe with a checksum yet"}
            </p>
          ) : null}
          {available && info?.asset_url && info?.installable === false ? (
            <p className="update-pop-line tone-bad" data-update-blocked>
              {blockedReason || "this release is not signed yet"}
            </p>
          ) : null}
          {info?.url ? (
            <a className="update-pop-link" href={info.url} target="_blank" rel="noreferrer">
              release page
            </a>
          ) : null}
          {available && info?.asset_url && info?.installable !== false ? (
            <button type="button" className="update-pop-install" onClick={install} disabled={busy || installing}>
              {busy || installing ? "installing…" : "install and restart"}
            </button>
          ) : null}
          {error ? (
            <p className="update-pop-line tone-bad" role="alert" data-update-error>
              {error}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
