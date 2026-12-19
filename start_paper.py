"""Start the paper bot with no window: double-click start_paper.vbs.

Real OKX candles, paper execution, one process per profile. The dashboard does
not open by itself; browse to http://127.0.0.1:8765 when you want it. The log
lives in data/run/engine.log and rotates at 5 MB so a long run does not fill
the disk.
"""

from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG_DIR = ROOT / "data" / "run"
LOG = LOG_DIR / "engine.log"
PORT = 8765
LOG_LIMIT = 5_000_000


def profile_dir() -> Path:
    """The one account folder shared with the packaged exe (ezur 0.2.02)."""
    from server.paths import adopt_shared_profile, user_data_dir

    return adopt_shared_profile([ROOT / "profiles" / "okx", user_data_dir() / "data"])


def rotate_log(path: Path = LOG, limit: int = LOG_LIMIT) -> bool:
    """Move the log to .log.1 once it passes the limit. True when it moved."""
    try:
        if path.stat().st_size <= limit:
            return False
        os.replace(path, path.with_name(path.name + ".1"))
        return True
    except OSError:
        return False


def already_running(port: int = PORT, timeout_s: float = 2.0) -> bool:
    """True when the dashboard answers: a second engine would fight for the book."""
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/health", timeout=timeout_s
        ) as response:
            return response.status == 200
    except OSError:
        return False


def start_server(run, running) -> int:
    """Run once; a second instance that lost the bind race exits clean.

    The pre-check and the bind are two steps, so another instance can win
    between them. When that happens the loser checks the liveness route and
    returns 0 without a traceback in the log.
    """
    try:
        run()
    except SystemExit:
        if running():
            stamp = time.strftime("%Y-%m-%d %H:%M:%S")
            print(f"{stamp} another instance answered; exiting")
            return 0
        raise
    return 0


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    rotate_log()
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    if already_running():
        with open(LOG, "a", encoding="utf-8") as log:
            log.write(f"{stamp} already running on port {PORT}\n")
        return 0
    log = open(LOG, "a", encoding="utf-8", buffering=1)
    sys.stdout = log
    sys.stderr = log
    os.chdir(ROOT)
    profile = profile_dir()
    os.environ["EZUR_PROFILE_DIR"] = str(profile)
    # The address file lets the exe hand over to this engine instead of
    # launching a second one on the same book.
    os.environ["EZUR_RUNTIME_PORT"] = str(PORT)
    os.environ.pop("EZUR_OPEN", None)
    print(f"{stamp} start paper bot on port {PORT} profile {profile}")
    import uvicorn

    return start_server(
        lambda: uvicorn.run(
            "server.main:app", host="127.0.0.1", port=PORT, log_level="info"
        ),
        already_running,
    )


if __name__ == "__main__":
    raise SystemExit(main())
