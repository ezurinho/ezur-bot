#!/usr/bin/env python3
"""Hidden worker for round 0.15.0: runs the strict gate for one proposal."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import agent_gate as gate  # noqa: E402


def main() -> int:
    job_file = Path(sys.argv[1])
    out_file = Path(sys.argv[2])
    job = json.loads(job_file.read_text(encoding="utf-8"))
    proposal = job["proposal"]
    result = gate.run_gate(
        proposal,
        trial_sharpes=job.get("trial_sharpes") or [],
        prior_trials=int(job.get("prior_trials") or gate.PRIOR_TRIALS),
        cache_dir=ROOT / ".build" / "round1500" / "jobs",
        folder=ROOT / "data" / "okx",
        profile_path=ROOT / "profiles" / "okx" / "config.json",
    )
    out_file.write_bytes(json.dumps(result, default=str).encode("utf-8"))
    print(f"gate {proposal.get('id')}: passes {result['passes']} ({result['why']})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
