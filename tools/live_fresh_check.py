"""Manual check: start the app on a temp profile, fetch real public candles and read the API.

Run: python tools/live_fresh_check.py
Uses a temporary folder as EZUR_HOME / EZUR_MARKET_DIR; never touches the user profile.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORT = 8897


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ezur-live-check-"))
    try:
        profile = tmp / "profile"
        profile.mkdir()
        raw = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
        raw["auto_start"] = True
        (profile / "config.json").write_text(json.dumps(raw, indent=2), encoding="utf-8")
        env = dict(os.environ, EZUR_HOME=str(tmp / "home"), EZUR_MARKET_DIR=str(tmp / "market"), EZUR_OPEN="0", PYTHONUNBUFFERED="1")
        env.pop("EZUR_PROFILE_DIR", None)
        log = open(tmp / "server.log", "wb")
        proc = subprocess.Popen(
            [sys.executable, "run.py", "--profile", str(profile), "--port", str(PORT)],
            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            deadline = time.time() + 40
            brain = None
            while time.time() < deadline:
                try:
                    brain = get(f"http://127.0.0.1:{PORT}/api/brain")
                    if brain.get("feed", {}).get("state") in {"ok", "delayed", "stale"}:
                        break
                except Exception:
                    pass
                time.sleep(1)
            print("BRAIN_FEED", json.dumps(brain.get("feed") if brain else None))
            try:
                snapshot = get(f"http://127.0.0.1:{PORT}/api/snapshot")
            except Exception as error:
                snapshot = None
                print("SNAPSHOT_ERROR", error)
            if snapshot:
                data = snapshot.get("data") or snapshot.get("snapshot", {}).get("data")
                status = snapshot.get("status") or snapshot.get("snapshot", {}).get("status")
                print("SNAPSHOT_DATA", json.dumps(data)[:400])
                print("SNAPSHOT_STATUS", json.dumps(status)[:300])
            print("FILES", sorted(p.name for p in (tmp / "market").glob("*")))
            for meta in sorted((tmp / "market").glob("*.meta.json")):
                print("META", meta.name, meta.read_text(encoding="utf-8").replace("\n", " ")[:360])
            try:
                print("HEALTH", json.dumps(get(f"http://127.0.0.1:{PORT}/health"))[:300])
            except Exception as error:
                print("HEALTH_ERROR", error)
            return 0
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.close()
            text = (tmp / "server.log").read_text(encoding="utf-8", errors="replace")
            print("LOG_TAIL", text[-1200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
