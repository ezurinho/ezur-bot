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
 * Check yes, install no: the chip links to the release and user page
 * decides. Download and replace a hot executable from the app itself
 * is just what an antivirus is right to mark.
 *
 * If the check fails, nothing unusual is displayed: the chip says the version and the
 * reason is in the `title`. A trading app should not shout for not having a network.
 */
export function VersionBadge() {
  const [info, setInfo] = useState<UpdateInfo | null>(readCache);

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

  const current = info?.current ?? "";
  if (info?.available && info.url) {
    return (
      <a
        className="badge badge-update"
        href={info.url}
        target="_blank"
        rel="noreferrer"
        data-version={current}
        data-update="available"
        title={info.latest ? `Hay ${info.latest} publicada` : "There is a new version"}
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
        info?.error
          ? `Could not check for a new version: ${info.error}`
          : "Installed version"
      }
    >
      {current ? `v${current}` : "v—"}
    </span>
  );
}