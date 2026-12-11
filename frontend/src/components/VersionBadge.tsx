import { useEffect, useState } from "react";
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

/**
 * The version that runs, and if there is another published one.
 *
 * A release with `ezur.exe` and a GitHub sha256 digest installs from here:
 * the server downloads beside the running exe, checks the digest and starts
 * the new process. A release without an asset keeps the link to the page.
 *
 * If the check fails, nothing unusual is displayed: the chip says the version
 * and the reason is in the `title`. A trading app should not shout for not
 * having a network.
 */
export function VersionBadge() {
  const [info, setInfo] = useState<UpdateInfo | null>(readCache);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
  if (info?.available && info.asset_url) {
    return (
      <button
        type="button"
        className="badge badge-update"
        onClick={install}
        disabled={busy}
        data-version={current}
        data-update="available"
        title={
          error ??
          (info.latest ? `Install ${info.latest} and restart` : "Install the new version")
        }
      >
        {busy ? "restarting…" : `v${current} ↑`}
      </button>
    );
  }

  if (info?.available && info.url) {
    return (
      <a
        className="badge badge-update"
        href={info.url}
        target="_blank"
        rel="noreferrer"
        data-version={current}
        data-update="available"
        title={info.latest ? `${info.latest} is published` : "There is a new version"}
      >
        v{current} ↑
      </a>
    );
  }

  return (
    <span
      className="badge"
      data-version={current}
      data-update={info ? "current" : "pending"}
      title={
        error ??
        (info?.error
          ? `Could not check for a new version: ${info.error}`
          : "Installed version")
      }
    >
      {current ? `v${current}` : "v—"}
    </span>
  );
}
