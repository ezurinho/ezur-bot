"""The repo agent: observe the repo, decide with rules, act and learn.

Deterministic and local. No LLM, not a chatbot.

- OBSERVE: version consistency (including the Repo agent heading in
  docs/API.md), docs index, docs placeholders, docs links (README.md,
  CHANGELOG.md and docs), README truth, English copy, frontend English copy,
  workflow hygiene, action pins (every workflow ``uses:`` line is pinned to
  a commit with a release label or points to a local action that exists),
  gitignore hygiene, data manifests, agent memory health, requirements sync,
  installer bundle files, the API reference (every route method and path
  registered in server/api.py and server/main.py is on one line of
  docs/API.md), the frontend lock (package.json dependencies match
  package-lock.json), the ruff lint check (the CI lint targets server,
  tests, research_engine, installer, run.py and scripts pass ``ruff check``)
  and the workflow references check (every repo file and module a workflow
  calls exists in the checkout), plus the last saved test result, CI, deps
  and a git branch signal (branch, short HEAD, ahead/behind counts and dirty
  files). The checks, CI, deps and git probe run together in a small thread
  pool, each check is timed, each data file is hashed once and the
  observation carries a check summary with the slowest check.
- DECIDE: every failing check becomes a ranked candidate. The score is the
  rule weight times the learned success rate: a context-aware rate (the kind
  recency rate is the prior for each scope) blended with a kind recency rate
  and a scope recency rate that react faster to the newest outcomes, plus a
  small win-streak momentum bonus. The recency rates and the momentum bonus
  decay with time: an outcome loses half its weight per 24 hours of age next
  to the newest one, so stale evidence and stale streaks fade. When nothing
  fails, the agent still has nine low-rank verify actions so it never sits
  idle. Selection adds a UCB exploration bonus to each available arm
  (kind+scope), so a kind or scope that was tried less gets a small boost;
  when that rank puts another arm on top than the plain score, the pick is
  marked ``explore``. When the top action is blocked in its cooldown, the
  next best pick is marked ``explore`` too. After a successful verify it
  rotates to the action that has waited longest instead of repeating the
  same one, and after two wins in a row of the same verify action the
  rotation ignores the score floor so low-rank verify actions still get a
  turn.
- ACT: safe and idempotent fixes only. It rewrites a moved bundle path in
  the installer spec when one file with that name exists, rewrites a moved
  workflow script or module when one file has that name, applies the safe
  ``ruff check --fix`` fixes on the CI lint targets and keeps the docs/API.md
  heading in step with the version. It never deletes user data, never pushes,
  never tags and never publishes a release.
- LEARN: every action and its outcome is saved in ``.agent/memory.json``.
  Each kind and scope keeps a failure streak that resets on success and a
  win streak that resets on failure. Two failures block the action for a
  cooldown; after the cooldown the agent may probe it again with a lower
  score, and the probe factor drops with each extra failure. A probe that
  succeeds is saved with ``recovered`` and clears the block. Every outcome
  records whether it came from a verify action, so the summary reports the
  fix and verify rates apart, next to the explore and probe picks and the
  recent window.

CLI:
    python -m server.repo_agent run [--dry-run] [--json]
    python -m server.repo_agent status [--json]
    python -m server.repo_agent reset-memory
    python -m server.repo_agent record-tests --total N --passed N --failed N --skipped N --command CMD
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = ".agent"
MEMORY_NAME = "memory.json"
LAST_TESTS_NAME = "last-tests.json"
HISTORY_CAP = 200
BLOCK_AFTER = 2
MEMORY_VERSION = 1
COOLDOWN_MINUTES = 30
COOLDOWN_MAX_MINUTES = 24 * 60
PROBE_FACTOR = 0.6
PROBE_DECAY = 0.7
PROBE_FLOOR = 0.2
RECENCY_WINDOW = 12
RECENCY_DECAY = 0.75
RECENCY_HALF_LIFE_HOURS = 24.0
RECENT_WINDOW = 10
TREND_STEP = 0.05
CONTEXT_PRIOR_WEIGHT = 2.0
CONFIDENCE_PRIOR = 2.0
CONTEXT_RATE_WEIGHT = 0.4
KIND_RECENCY_WEIGHT = 0.3
SCOPE_RECENCY_WEIGHT = 0.3
MOMENTUM_STEP = 0.02
MOMENTUM_CAP = 4
EXPLORE_FLOOR = 0.25
ROTATE_STREAK = 2
EXPLORE_BONUS_WEIGHT = 0.15
FRONTEND_ENGLISH_TEST = "tests/test_frontend_english.py"
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
INSTALLER_SPEC = "installer/ezur.spec"
INSTALLER_SCRIPT = "installer/ezur.iss"
ISS_KEY_PATH = re.compile(r"^\s*(?P<key>SetupIconFile|LicenseFile|InfoBeforeFile|InfoAfterFile)\s*=\s*(?P<path>.+?)\s*$")
ISS_SOURCE = re.compile(r'Source:\s*"(?P<path>[^"]+)"')
SPEC_PATH = re.compile(r'ROOT((?: / "[^"]+")+)')
API_ROUTE = re.compile(r'@(?:app|router)\.(get|post|put|delete|patch)\(\s*"([^"]+)"')
API_SOURCES = ("api.py", "main.py")
API_REFERENCE = "docs/API.md"
API_VERSION_HEADING = re.compile(r"^## Repo agent \((\d+\.\d+\.\d+)\)", re.MULTILINE)
FRONTEND_PACKAGE = "frontend/package.json"
FRONTEND_LOCK = "frontend/package-lock.json"
LOCK_SECTIONS = ("dependencies", "devDependencies")
DEP_SPEC = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?\s*(?:>=\s*([0-9][0-9A-Za-z._-]*))?"
)
WORKFLOW_JOB = re.compile(r"^  (?P<name>[^\s:#][^:#]*?):\s*$")
WORKFLOW_TIMEOUT = re.compile(r"^    timeout-minutes:\s*[1-9]\d*\s*$")
WORKFLOW_PUSH = re.compile(r"git push|gh release create|gh release upload|npm publish|git tag ", re.I)
WORKFLOW_CHECKOUT = re.compile(r"^(\s*)(?:- )?uses: actions/checkout@")
WORKFLOW_REUSABLE = re.compile(r"^    uses:\s*\./\.github/workflows/")
WORKFLOW_ACTIONLINT = re.compile(r"raven-actions/actionlint@[0-9a-f]{40}")
WORKFLOW_PIN_GATE = "check_action_pins.py"
WORKFLOW_DIR = ".github"
ACTION_USE = re.compile(
    r"^(?P<indent>\s*)(?:-\s+)?uses:\s*(?P<ref>[^\s#]+)\s*(?:#\s*(?P<label>\S+))?\s*$"
)
ACTION_BLOCK = re.compile(r":\s*[|>][+-]?\s*$")
ACTION_PIN = re.compile(r"^(?P<repo>[\w.-]+/[\w.-]+)(?P<sub>/[^@\s]*)?@(?P<sha>[0-9a-fA-F]{40})$")
ACTION_LABEL = re.compile(r"^v\d+(?:\.\d+)*$")
ACTION_PLACEHOLDER = "0" * 40
ATTRIBUTION_SCRIPT = "scripts/check_attribution.py"
ATTRIBUTION_TIMEOUT = 30
OOS_RESULT = "config/walk-forward.json"
NESTED_RESULT = "config/walk-forward-nested.json"
RUFF_TARGETS = ("server", "tests", "research_engine", "installer", "run.py", "scripts")
RUFF_TIMEOUT = 90
RUFF_ERROR = re.compile(r"^(?P<path>.+?):\d+:\d+: ")
WORKFLOW_REF_FILE = re.compile(
    r"(?<![\w/.-])(?:\./)?(?P<path>(?:scripts|tools|server|research_engine|installer)/[A-Za-z0-9_./-]+\.(?:py|ps1|spec|iss))"
)
WORKFLOW_REF_MODULE = re.compile(
    r"\bpython3?\s+-m\s+(?P<module>(?:scripts|tools|server|research_engine)(?:\.[A-Za-z_][A-Za-z0-9_]*)+)"
)
REQUIRED_IGNORE_PATTERNS = (
    ".agent/*.tmp",
    ".agent/memory.archive-*.json",
    "downloaded_files/",
)
GENERATED_PATH_PARTS = (
    "__pycache__/",
    ".pytest_cache/",
    "node_modules/",
    "frontend/dist/",
    ".build/",
    "downloaded_files/",
)
GENERATED_SUFFIXES = (".pyc", ".pyo", ".tmp", ".log")
GENERATED_NAMES = (".coverage", "LIVE_KILL")

# Built from parts so this file itself never trips the placeholder gate.
PLACEHOLDER_TOKENS = ("ZPH" + "0Z", "ZPH" + "5Z", "mi-" + "servidor", "<" + "per" + "fil>")
PLACEHOLDER_SAFE = {
    "mi-" + "servidor": "updates.example.com",
    "<" + "per" + "fil>": "<profile>",
}
PLACEHOLDER_SUFFIXES = {
    ".md", ".py", ".ps1", ".iss", ".json", ".ts", ".tsx", ".js", ".jsx",
    ".mjs", ".html", ".css", ".yml", ".yaml", ".txt",
}
PLACEHOLDER_SKIP_PREFIXES = (
    "data/",
    "research_engine/runner/out/",
    "research_engine/research/cache/",
)
PLACEHOLDER_SELF = "scripts/check_docs_placeholders.py"

CHECK_RULES: dict[str, dict[str, Any]] = {
    "nested_walk_forward": {
        "kind": "flag_nested_walk_forward",
        "context": "config/walk-forward-nested.json",
        "title": "Flag nested walk-forward",
        "base": 0.88,
        "reason": "The saved nested walk-forward result is missing, unreadable or breaks its own rule: a base param was not chosen on train only, the train window leaks into the test window or a verdict does not follow the rule.",
    },
    "strategy_audit": {
        "kind": "flag_strategy_audit",
        "context": "server/strategy",
        "title": "Flag strategy audit failure",
        "base": 0.86,
        "reason": "The look-ahead, state or recursive audit failed on the shipped strategy: an output changes with future bars or with the history start.",
    },
    "oos_validation": {
        "kind": "flag_oos_validation",
        "context": "config/walk-forward.json",
        "title": "Flag out-of-sample validation",
        "base": 0.9,
        "reason": "The saved walk-forward result is missing, unreadable or breaks its own rule (look-ahead or an inconsistent verdict).",
    },
    "attribution": {
        "kind": "flag_attribution",
        "context": "HEAD",
        "title": "Flag commit attribution",
        "base": 0.98,
        "reason": "The newest commit fails the attribution check: a foreign author, a foreign committer or an AI attribution line.",
    },
    "version_consistency": {
        "kind": "fix_version_consistency",
        "context": "version-files",
        "title": "Sync version spots",
        "base": 0.95,
        "reason": "The version files, README asset names or CHANGELOG disagree with server/__init__.py.",
    },
    "readme_truth": {
        "kind": "fix_readme_truth",
        "context": "README.md",
        "title": "Fix README truth",
        "base": 0.9,
        "reason": "tools/check_readme_truth.py failed: README flags, commands or version differ from the CLI.",
    },
    "docs_index": {
        "kind": "fix_docs_index",
        "context": "docs/README.md",
        "title": "Fix docs index",
        "base": 0.85,
        "reason": "scripts/check_docs_index.py failed: docs/README.md misses a doc, links a deleted one or lists it twice.",
    },
    "ruff": {
        "kind": "fix_ruff",
        "context": "lint",
        "title": "Fix ruff lint",
        "base": 0.82,
        "reason": "ruff check failed: a CI lint target has an error that breaks the lint gate.",
    },
    "manifests": {
        "kind": "refresh_manifests",
        "context": "data",
        "title": "Refresh data manifests",
        "base": 0.8,
        "reason": "A committed data manifest no longer matches its CSV or the OKX dataset manifest is stale.",
    },
    "docs_placeholders": {
        "kind": "fix_docs_placeholders",
        "context": "tracked-files",
        "title": "Fix docs placeholders",
        "base": 0.75,
        "reason": "scripts/check_docs_placeholders.py failed: a placeholder token survived in a tracked text file.",
    },
    "docs_links": {
        "kind": "fix_docs_links",
        "context": "markdown-links",
        "title": "Fix docs links",
        "base": 0.72,
        "reason": "A relative Markdown link in README.md or docs points to a file that is missing or moved.",
    },
    "gitignore_hygiene": {
        "kind": "fix_gitignore",
        "context": ".gitignore",
        "title": "Fix gitignore rules",
        "base": 0.7,
        "reason": ".gitignore misses a rule for temp files, memory archives or local downloads, or a generated file is tracked.",
    },
    "memory_health": {
        "kind": "repair_memory",
        "context": ".agent/memory.json",
        "title": "Repair agent memory",
        "base": 0.65,
        "reason": "The agent memory file has a broken or inconsistent field that the agent can normalize safely.",
    },
    "workflow_refs": {
        "kind": "fix_workflow_refs",
        "context": ".github/workflows",
        "title": "Fix workflow references",
        "base": 0.62,
        "reason": "A workflow calls a repo script or module that does not exist in the checkout.",
    },
    "workflow_hygiene": {
        "kind": "fix_workflow_hygiene",
        "context": ".github/workflows",
        "title": "Fix workflow hygiene",
        "base": 0.6,
        "reason": "tools/check_workflow_hygiene.py failed: a workflow job misses timeout-minutes or a checkout keeps the token.",
    },
    "installer_script": {
        "kind": "fix_installer_script",
        "context": "installer/ezur.iss",
        "title": "Fix installer script paths",
        "base": 0.58,
        "reason": "installer/ezur.iss names a file (the setup icon or a source file) that is missing from the checkout.",
    },
    "installer_files": {
        "kind": "fix_installer_files",
        "context": "installer/ezur.spec",
        "title": "Fix installer bundle files",
        "base": 0.55,
        "reason": "installer/ezur.spec bundles a file that is missing from the checkout (moved or renamed).",
    },
}
FALLBACK_CANDIDATES: list[dict[str, Any]] = [
    {
        "kind": "refresh_manifests",
        "context": "data",
        "check": "manifests",
        "title": "Verify data manifests",
        "base": 0.35,
        "reason": "No failing check left: verify the committed data manifests and refresh any stale hash.",
        "expected": "Every data manifest matches its CSV and the OKX dataset manifest is fresh.",
    },
    {
        "kind": "fix_docs_index",
        "context": "docs/README.md",
        "check": "docs_index",
        "title": "Verify docs index",
        "base": 0.25,
        "reason": "No failing check left: verify that docs/README.md still lists every doc exactly once.",
        "expected": "scripts/check_docs_index.py passes.",
    },
    {
        "kind": "repair_memory",
        "context": ".agent/memory.json",
        "check": "memory_health",
        "title": "Verify agent memory",
        "base": 0.2,
        "reason": "No failing check left: verify that .agent/memory.json is valid, capped and consistent.",
        "expected": "The agent memory file is valid, capped and consistent.",
    },
    {
        "kind": "fix_gitignore",
        "context": ".gitignore",
        "check": "gitignore_hygiene",
        "title": "Verify gitignore rules",
        "base": 0.15,
        "reason": "No failing check left: verify that .gitignore covers temp files, memory archives and local downloads.",
        "expected": "The .gitignore rules pass.",
    },
    {
        "kind": "verify_installer_files",
        "context": "installer/ezur.spec",
        "check": "installer_files",
        "title": "Verify installer bundle files",
        "base": 0.12,
        "reason": "No failing check left: verify that every file the installer spec bundles exists in the checkout.",
        "expected": "Every literal file the installer spec bundles exists in the checkout.",
    },
    {
        "kind": "verify_frontend_lock",
        "context": "frontend/package-lock.json",
        "check": "frontend_lock",
        "title": "Verify frontend lock",
        "base": 0.10,
        "reason": "No failing check left: verify that frontend/package.json dependencies match package-lock.json.",
        "expected": "package.json and package-lock.json list the same dependencies with the same specs.",
    },
    {
        "kind": "verify_action_pins",
        "context": ".github/workflows",
        "check": "action_pins",
        "title": "Verify action pins",
        "base": 0.08,
        "reason": "No failing check left: verify that every workflow action is pinned to a commit with a version label.",
        "expected": "Every workflow uses: line is pinned to a commit with a release label or points to a local action that exists.",
    },
    {
        "kind": "verify_ruff",
        "context": "lint",
        "check": "ruff",
        "title": "Verify ruff lint",
        "base": 0.06,
        "reason": "No failing check left: verify that ruff reports no lint errors on the CI targets.",
        "expected": "ruff check passes on server, tests, research_engine, installer, run.py and scripts.",
    },
    {
        "kind": "verify_workflow_refs",
        "context": ".github/workflows",
        "check": "workflow_refs",
        "title": "Verify workflow references",
        "base": 0.04,
        "reason": "No failing check left: verify that every repo script and module a workflow calls exists.",
        "expected": "Every repo file and module a workflow calls exists in the checkout.",
    },
    {
        "kind": "verify_installer_script",
        "context": "installer/ezur.iss",
        "check": "installer_script",
        "title": "Verify installer script paths",
        "base": 0.03,
        "reason": "No failing check left: verify that every file installer/ezur.iss names exists in the checkout.",
        "expected": "Every literal file path installer/ezur.iss names exists in the checkout.",
    },
    {
        "kind": "verify_attribution",
        "context": "HEAD",
        "check": "attribution",
        "title": "Verify commit attribution",
        "base": 0.02,
        "reason": "No failing check left: verify that the newest commit passes the attribution check.",
        "expected": "The newest commit author and committer are ezurinho with no AI attribution line.",
    },
    {
        "kind": "verify_oos_validation",
        "context": "config/walk-forward.json",
        "check": "oos_validation",
        "title": "Verify out-of-sample validation",
        "base": 0.01,
        "reason": "No failing check left: verify that the saved walk-forward result is complete, has no look-ahead and its verdicts follow the rule.",
        "expected": "The saved walk-forward result is complete, has no look-ahead and its verdicts follow the rule.",
    },
    {
        "kind": "verify_strategy_audit",
        "context": "server/strategy",
        "check": "strategy_audit",
        "title": "Verify strategy audit",
        "base": 0.005,
        "reason": "No failing check left: verify that the shipped strategy passes the look-ahead, state and recursive audit.",
        "expected": "The shipped strategy passes the look-ahead, state and recursive audit and the canaries are caught.",
    },
    {
        "kind": "verify_nested_walk_forward",
        "context": "config/walk-forward-nested.json",
        "check": "nested_walk_forward",
        "title": "Verify nested walk-forward",
        "base": 0.004,
        "reason": "No failing check left: verify that the saved nested walk-forward chose its base params on train only and judged them on the next unseen period.",
        "expected": "The saved nested walk-forward chose its base params on train only, has no look-ahead and its verdicts follow the rule.",
    },
]

_CYCLE_LOCK = threading.Lock()


class RepoAgentBusy(RuntimeError):
    """A cycle is already running in this process."""


class RepoAgentUnavailable(RuntimeError):
    """The repo agent needs a source checkout."""


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #


def _root(root: str | Path | None = None) -> Path:
    if root:
        return Path(root).resolve()
    env_root = os.getenv("EZUR_REPO_ROOT", "").strip()
    if env_root:
        return Path(env_root).resolve()
    return ROOT


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(command: list[str], root: Path, timeout: int = 30) -> tuple[int, str, str]:
    try:
        done = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as error:
        return 127, "", str(error)
    return done.returncode, done.stdout or "", done.stderr or ""


def _output_line(rc: int, out: str, err: str) -> str:
    text = "\n".join(part for part in (out, err) if part)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return f"exit {rc}"
    if rc == 0:
        return lines[-1][:400]
    return " | ".join(lines[:3])[:400]


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def _file_fingerprint(
    path: Path, cache: dict[str, tuple[str, int, int]] | None = None
) -> tuple[str, int, int]:
    """Hash and count rows in one read pass; reuse the result inside one scan."""
    key = str(path)
    if cache is not None and key in cache:
        return cache[key]
    digest = hashlib.sha256()
    size = 0
    non_empty = 0
    carry = b""
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
            parts = (carry + chunk).split(b"\n")
            carry = parts.pop()
            for part in parts:
                if part.strip():
                    non_empty += 1
    if carry.strip():
        non_empty += 1
    result = (digest.hexdigest(), size, max(0, non_empty - 1))
    if cache is not None:
        cache[key] = result
    return result


def _version_tuple(value: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", value)
    return tuple(int(part) for part in parts[:4]) or (0,)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- #
# memory
# --------------------------------------------------------------------------- #


def _memory_path(root: Path | None = None) -> Path:
    return _root(root) / AGENT_DIR / MEMORY_NAME


def _fresh_memory() -> dict[str, Any]:
    return {"version": MEMORY_VERSION, "stats": {}, "blocked": [], "history": []}


def load_memory(root: str | Path | None = None) -> dict[str, Any]:
    """Read the memory file, or a fresh memory when it is missing or broken."""
    path = _memory_path(_root(root))
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _fresh_memory()
    if not isinstance(data, dict):
        return _fresh_memory()
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    blocked = data.get("blocked") if isinstance(data.get("blocked"), list) else []
    history = data.get("history") if isinstance(data.get("history"), list) else []
    memory: dict[str, Any] = {
        "version": MEMORY_VERSION,
        "stats": stats,
        "blocked": [item for item in blocked if isinstance(item, dict)],
        "history": [item for item in history if isinstance(item, dict)][-HISTORY_CAP:],
    }
    for key in ("last_observation", "idle_cycles"):
        if key in data:
            memory[key] = data[key]
    return memory


def save_memory(memory: dict[str, Any], root: str | Path | None = None) -> Path:
    """Write the memory file atomically: temp file in the same folder, then replace."""
    path = _memory_path(_root(root))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(memory, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)
    return path


def kind_rate(kind: str, memory: dict[str, Any] | None = None) -> float:
    """Learned success rate of an action kind with a Laplace prior (starts at 0.5)."""
    if memory is None:
        memory = load_memory()
    row = (memory.get("stats") or {}).get(kind) or {}
    wins = int(row.get("wins", 0) or 0)
    losses = int(row.get("losses", 0) or 0)
    return (wins + 1) / (wins + losses + 2)


def context_rate(
    kind: str, context: str, memory: dict[str, Any] | None = None
) -> float:
    """Success rate for one kind in one scope, with the kind recency rate as its prior.

    The prior is ``recency_rate(kind)`` (which falls back to ``kind_rate``
    with no history), so fresh wins of the kind lift a new scope faster and
    fresh losses pull it down. With no outcomes for this scope yet it equals
    the prior. Once the same action works in one scope and fails in another,
    the scope with wins moves up and the scope with losses moves down.
    """
    if memory is None:
        memory = load_memory()
    prior = recency_rate(kind, memory)
    row = (memory.get("stats") or {}).get(kind) or {}
    contexts = row.get("contexts") if isinstance(row, dict) else None
    entry = contexts.get(context) if isinstance(contexts, dict) else None
    if not isinstance(entry, dict):
        return prior
    wins = int(entry.get("wins", 0) or 0)
    losses = int(entry.get("losses", 0) or 0)
    tries = wins + losses
    if tries <= 0:
        return prior
    return (wins + CONTEXT_PRIOR_WEIGHT * prior) / (tries + CONTEXT_PRIOR_WEIGHT)


def _newest_history_time(memory: dict[str, Any]) -> datetime | None:
    newest: datetime | None = None
    for item in memory.get("history") or []:
        if not isinstance(item, dict):
            continue
        moment = _parse_iso(item.get("ts"))
        if moment is not None and (newest is None or moment > newest):
            newest = moment
    return newest


def recency_rate(
    kind: str,
    memory: dict[str, Any] | None = None,
    window: int = RECENCY_WINDOW,
    decay: float = RECENCY_DECAY,
    context: str | None = None,
) -> float:
    """Recency-weighted success rate over the newest outcomes of one kind.

    The newest outcome has weight 1 and each older one is multiplied by
    ``decay``. The weight also loses half its value per
    ``RECENCY_HALF_LIFE_HOURS`` of age next to the newest history entry, so a
    kind that has not run in a while fades back toward the prior. With
    ``context`` it only reads the outcomes of that scope and falls back to the
    scope rate when the scope has no history yet. Without history it falls
    back to ``kind_rate``. This makes the agent react faster: a few new wins
    outweigh old losses.
    """
    if memory is None:
        memory = load_memory()
    rows = [
        item
        for item in (memory.get("history") or [])
        if isinstance(item, dict)
        and item.get("kind") == kind
        and (context is None or item.get("context") == context)
    ]
    if not rows:
        if context is not None:
            return context_rate(kind, context, memory)
        return kind_rate(kind, memory)
    recent = rows[-max(1, int(window)):]
    newest = _newest_history_time(memory)
    weight = 1.0
    weight_sum = 0.0
    win_sum = 0.0
    for item in reversed(recent):
        factor = 1.0
        if newest is not None:
            moment = _parse_iso(item.get("ts"))
            if moment is not None:
                age_hours = max(0.0, (newest - moment).total_seconds() / 3600.0)
                factor = 0.5 ** (age_hours / RECENCY_HALF_LIFE_HOURS)
        weighted = weight * factor
        weight_sum += weighted
        if item.get("ok"):
            win_sum += weighted
        weight *= decay
    return (win_sum + 1.0) / (weight_sum + 2.0)


def _win_streak(kind: str, context: str, memory: dict[str, Any]) -> int:
    row = (memory.get("stats") or {}).get(kind) or {}
    if not isinstance(row, dict):
        return 0
    kind_streak = int(row.get("win_streak", 0) or 0)
    contexts = row.get("contexts") if isinstance(row.get("contexts"), dict) else {}
    entry = contexts.get(context)
    ctx_streak = int(entry.get("win_streak", 0) or 0) if isinstance(entry, dict) else 0
    return max(kind_streak, ctx_streak)


def _streak_freshness(kind: str, context: str, memory: dict[str, Any]) -> float:
    """Time decay of a streak: 1.0 in the newest hour, half per 24 hours of age."""
    newest = _newest_history_time(memory)
    if newest is None:
        return 1.0
    kind_times: list[datetime] = []
    scope_times: list[datetime] = []
    for item in memory.get("history") or []:
        if not isinstance(item, dict) or item.get("kind") != kind:
            continue
        moment = _parse_iso(item.get("ts"))
        if moment is None:
            continue
        kind_times.append(moment)
        if item.get("context") == context:
            scope_times.append(moment)
    times = scope_times or kind_times
    if not times:
        return 1.0
    age_hours = max(0, int((newest - max(times)).total_seconds() // 3600))
    return 0.5 ** (age_hours / RECENCY_HALF_LIFE_HOURS)


def momentum_bonus(kind: str, context: str, memory: dict[str, Any]) -> float:
    """Small bonus for a run of wins: 2 wins +0.02, 3 wins +0.04, 4+ wins +0.06.

    The bonus loses half its value per 24 hours of age of the newest outcome
    of that kind and scope next to the newest history entry, so a stale streak
    fades away.
    """
    streak = _win_streak(kind, context, memory)
    if streak < 2:
        return 0.0
    bonus = MOMENTUM_STEP * (min(streak, MOMENTUM_CAP) - 1)
    return bonus * _streak_freshness(kind, context, memory)


def effective_rate(
    kind: str, context: str, memory: dict[str, Any] | None = None
) -> float:
    """The learned rate used by the score: scope-aware and recency-weighted.

    The blend gives 0.4 to the scope Laplace rate, 0.3 to the kind recency
    rate and 0.3 to the scope recency rate. A scope with fresh wins rises
    faster and a scope with fresh failures drops faster. A win streak of two
    or more adds a small momentum bonus, capped at 1.0.
    """
    if memory is None:
        memory = load_memory()
    blend = (
        CONTEXT_RATE_WEIGHT * context_rate(kind, context, memory)
        + KIND_RECENCY_WEIGHT * recency_rate(kind, memory)
        + SCOPE_RECENCY_WEIGHT * recency_rate(kind, memory, context=context)
    )
    return min(1.0, blend + momentum_bonus(kind, context, memory))


def kind_confidence(tries: int) -> float:
    """How much the learned rate can be trusted: tries / (tries + 2), 0..1."""
    tries = max(0, int(tries or 0))
    return tries / (tries + CONFIDENCE_PRIOR) if tries else 0.0


def probe_factor(failures: int) -> float:
    """Probe score factor: 0.6 after 2 failures, times 0.7 per extra failure, floor 0.2."""
    extra = max(0, int(failures or 0) - BLOCK_AFTER)
    return max(PROBE_FLOOR, PROBE_FACTOR * (PROBE_DECAY ** extra))


def _blocked_until(item: dict[str, Any]) -> datetime:
    """When a blocked action may be probed again."""
    until = _parse_iso(item.get("until"))
    if until is not None:
        return until
    minutes = int(item.get("cooldown_minutes", COOLDOWN_MINUTES) or COOLDOWN_MINUTES)
    since = _parse_iso(item.get("since"))
    if since is not None:
        return since + timedelta(minutes=max(1, minutes))
    return _now_utc() + timedelta(minutes=max(1, minutes))


def _cooldown_active(item: dict[str, Any], now: datetime | None = None) -> bool:
    moment = now or _now_utc()
    return moment < _blocked_until(item)


def hit_rate(memory: dict[str, Any] | None = None) -> float:
    """Total wins divided by total tries across every action kind."""
    if memory is None:
        memory = load_memory()
    wins = 0
    tries = 0
    for row in (memory.get("stats") or {}).values():
        if not isinstance(row, dict):
            continue
        wins += int(row.get("wins", 0) or 0)
        tries += int(row.get("tries", 0) or 0)
    return wins / tries if tries else 0.0


def _report_line(title: str, summary: dict[str, Any]) -> str:
    pct = round(float(summary.get("hit_rate", 0.0) or 0.0) * 100)
    wins = int(summary.get("wins", 0) or 0)
    tries = int(summary.get("tries", 0) or 0)
    blocked = len(summary.get("blocked") or [])
    return f"agent: {title or 'nothing to do'} · hit rate {pct}% ({wins}/{tries}) · {blocked} blocked"


def _blocked_view(
    blocked: list[Any],
    now: datetime | None = None,
    history: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """Blocked actions with their cooldown and the newest failure detail."""
    moment = now or _now_utc()
    failures: dict[tuple[str, str], dict[str, Any]] = {}
    for item in reversed(history or []):
        if not isinstance(item, dict) or item.get("ok"):
            continue
        key = (str(item.get("kind") or ""), str(item.get("context") or ""))
        if key not in failures:
            failures[key] = item
    view: list[dict[str, Any]] = []
    for item in blocked:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        until = _blocked_until(item)
        retry_in = max(0, int((until - moment).total_seconds()))
        row.setdefault("cooldown_minutes", COOLDOWN_MINUTES)
        row["until"] = _iso(until)
        row["retry_in_s"] = retry_in
        row["cooling"] = retry_in > 0
        last = failures.get((str(item.get("kind") or ""), str(item.get("context") or "")))
        if last is not None:
            row["last_detail"] = str(last.get("detail") or "")[:200]
            row["last_ts"] = last.get("ts")
        view.append(row)
    return view


def _trend(recent: dict[str, Any], overall: float) -> dict[str, Any]:
    """Compare the recent window win rate with the overall hit rate."""
    rate = float(recent.get("rate", 0.0) or 0.0)
    base = float(overall or 0.0)
    delta = rate - base
    if not recent.get("tries"):
        direction = "steady"
    elif delta >= TREND_STEP:
        direction = "warming"
    elif delta <= -TREND_STEP:
        direction = "cooling"
    else:
        direction = "steady"
    return {
        "direction": direction,
        "recent_rate": rate,
        "overall_rate": base,
        "delta": delta,
    }


def _contexts_view(row: dict[str, Any], kind: str, memory: dict[str, Any]) -> dict[str, Any]:
    contexts = row.get("contexts") if isinstance(row, dict) else None
    view: dict[str, Any] = {}
    if not isinstance(contexts, dict):
        return view
    for context, entry in sorted(contexts.items()):
        if not isinstance(entry, dict):
            continue
        w = int(entry.get("wins", 0) or 0)
        losses = int(entry.get("losses", 0) or 0)
        t = w + losses
        view[str(context)] = {
            "wins": w,
            "losses": losses,
            "tries": t,
            "rate": context_rate(kind, str(context), memory),
            "recency_rate": recency_rate(kind, memory, context=str(context)),
            "confidence": kind_confidence(t),
            "streak": int(entry.get("streak", 0) or 0),
            "win_streak": int(entry.get("win_streak", 0) or 0),
            "last": entry.get("last"),
        }
    return view


def _rows_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    wins = sum(1 for item in rows if item.get("ok"))
    return {
        "tries": len(rows),
        "wins": wins,
        "rate": wins / len(rows) if rows else 0.0,
    }


def _flag_stats(history: list[Any], flag: str) -> dict[str, Any]:
    """Win rate of the history entries marked with ``flag`` (explore or probe)."""
    return _rows_stats([item for item in history if isinstance(item, dict) and item.get(flag)])


def _fix_verify_stats(history: list[Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Win rates of the fix attempts (from failing checks) and the verify actions."""
    fix_rows = [item for item in history if isinstance(item, dict) and item.get("verify") is False]
    verify_rows = [item for item in history if isinstance(item, dict) and item.get("verify") is True]
    return _rows_stats(fix_rows), _rows_stats(verify_rows)


def _kind_recent(history: list[Any], kind: str) -> dict[str, Any]:
    """Win rate of the last ``RECENT_WINDOW`` outcomes of one action kind."""
    rows = [item for item in history if isinstance(item, dict) and item.get("kind") == kind][-RECENT_WINDOW:]
    wins = sum(1 for item in rows if item.get("ok"))
    return {
        "window": RECENT_WINDOW,
        "wins": wins,
        "tries": len(rows),
        "rate": wins / len(rows) if rows else 0.0,
    }


def _summary(memory: dict[str, Any]) -> dict[str, Any]:
    stats = memory.get("stats") or {}
    history = memory.get("history") or []
    per_kind: dict[str, dict[str, Any]] = {}
    wins = 0
    tries = 0
    for kind, row in sorted(stats.items()):
        if not isinstance(row, dict):
            continue
        w = int(row.get("wins", 0) or 0)
        losses = int(row.get("losses", 0) or 0)
        t = int(row.get("tries", 0) or 0)
        wins += w
        tries += t
        per_kind[kind] = {
            "wins": w,
            "losses": losses,
            "tries": t,
            "rate": (w + 1) / (w + losses + 2),
            "recency_rate": recency_rate(kind, memory),
            "streak": int(row.get("streak", 0) or 0),
            "win_streak": int(row.get("win_streak", 0) or 0),
            "confidence": kind_confidence(t),
            "last": row.get("last"),
            "recent": _kind_recent(history, kind),
            "contexts": _contexts_view(row, kind, memory),
        }
    last = history[-1] if history else None
    blocked = _blocked_view(list(memory.get("blocked") or []), history=history)
    recent_rows = [item for item in history if isinstance(item, dict)][-RECENT_WINDOW:]
    recent_wins = sum(1 for item in recent_rows if item.get("ok"))
    recent = {
        "window": RECENT_WINDOW,
        "wins": recent_wins,
        "tries": len(recent_rows),
        "rate": recent_wins / len(recent_rows) if recent_rows else 0.0,
    }
    overall = wins / tries if tries else 0.0
    fix, verify = _fix_verify_stats(history)
    summary: dict[str, Any] = {
        "hit_rate": overall,
        "wins": wins,
        "tries": tries,
        "recent": recent,
        "trend": _trend(recent, overall),
        "explore": _flag_stats(history, "explore"),
        "probe": _flag_stats(history, "probe"),
        "fix": fix,
        "verify": verify,
        "per_kind": per_kind,
        "blocked": blocked,
        "last": last,
    }
    title = ""
    if isinstance(last, dict):
        title = str(last.get("title") or last.get("kind") or "")
    summary["report_line"] = _report_line(title or "nothing to do", summary)
    return summary


def status(root: str | Path | None = None) -> dict[str, Any]:
    """Memory summary: hit rate, per-kind stats, blocked list and the last entry."""
    memory = load_memory(root)
    summary = _summary(memory)
    summary["memory_path"] = f"{AGENT_DIR}/{MEMORY_NAME}"
    summary["version"] = MEMORY_VERSION
    summary["idle_cycles"] = int(memory.get("idle_cycles", 0) or 0)
    return summary


def reset_memory(root: str | Path | None = None) -> dict[str, Any]:
    """Archive the memory file and start a fresh memory."""
    root_path = _root(root)
    path = _memory_path(root_path)
    archive = None
    if path.is_file():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive_path = path.with_name(f"memory.archive-{stamp}.json")
        archive_path.write_bytes(path.read_bytes())
        archive = archive_path.relative_to(root_path).as_posix()
    save_memory(_fresh_memory(), root_path)
    return {"reset": True, "archive": archive, "memory_path": f"{AGENT_DIR}/{MEMORY_NAME}"}


# --------------------------------------------------------------------------- #
# observe: real repo signals
# --------------------------------------------------------------------------- #


def _read_version(root: Path) -> str:
    path = root / "server" / "__init__.py"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return match.group(1) if match else ""


def _readme_versions(text: str) -> tuple[list[str], str, str]:
    stripped = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    installers = sorted(set(re.findall(r"ezur-setup-(\d+\.\d+\.\d+)\.exe", stripped)))
    badge = re.search(r"Install-ezur--setup--(\d+\.\d+\.\d+)\.exe", stripped)
    release = re.search(r"^Release (\d+\.\d+\.\d+)\b", text, re.MULTILINE)
    return (
        installers,
        badge.group(1) if badge else "",
        release.group(1) if release else "",
    )


def _changelog_top_version(text: str) -> str:
    """The newest version heading in CHANGELOG.md: the first ``## X.Y.Z`` line."""
    match = re.search(r"^##\s+(\d+\.\d+\.\d+)(?:\s|$)", text, re.MULTILINE)
    return match.group(1) if match else ""


def _changelog_has_section(text: str, version: str) -> bool:
    if not version:
        return False
    heading = re.search(rf"^##\s+{re.escape(version)}(?:\s|$).*$", text, re.MULTILINE)
    if not heading:
        return False
    rest = text[heading.end():]
    next_heading = re.search(r"^##\s+", rest, re.MULTILINE)
    body = rest[: next_heading.start()] if next_heading else rest
    return bool(body.strip())


def version_spots(root: str | Path | None = None) -> list[dict[str, Any]]:
    """Every place the repo keeps its version, compared with server/__init__.py."""
    root = _root(root)
    expected = _read_version(root)
    spots: list[dict[str, Any]] = []

    def add(name: str, found: str) -> None:
        spots.append(
            {
                "name": name,
                "found": found,
                "expected": expected,
                "ok": bool(expected) and found == expected,
            }
        )

    add("server/__init__.py", expected)

    try:
        pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        add("pyproject.toml", str((pyproject.get("project") or {}).get("version") or ""))
    except (OSError, ValueError):
        add("pyproject.toml", "")

    try:
        package = json.loads((root / "frontend" / "package.json").read_text(encoding="utf-8"))
        add("frontend/package.json", str(package.get("version") or ""))
    except (OSError, ValueError):
        add("frontend/package.json", "")

    try:
        lock = json.loads((root / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
        add("frontend/package-lock.json", str(lock.get("version") or ""))
        packages = lock.get("packages") if isinstance(lock.get("packages"), dict) else {}
        add(
            "frontend/package-lock.json#packages-root",
            str((packages.get("") or {}).get("version") or ""),
        )
    except (OSError, ValueError):
        add("frontend/package-lock.json", "")
        add("frontend/package-lock.json#packages-root", "")

    try:
        installer = (root / "installer" / "ezur.iss").read_text(encoding="utf-8")
        match = re.search(r'^#define AppVersion "([^"]+)"', installer, re.MULTILINE)
        add("installer/ezur.iss", match.group(1) if match else "")
    except OSError:
        add("installer/ezur.iss", "")

    try:
        readme = (root / "README.md").read_text(encoding="utf-8")
        installers, badge, release = _readme_versions(readme)
        add("README.md assets", ", ".join(installers))
        add("README.md badge", badge)
        add("README.md release line", release)
    except OSError:
        add("README.md assets", "")
        add("README.md badge", "")
        add("README.md release line", "")

    try:
        changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        top = _changelog_top_version(changelog)
        if _changelog_has_section(changelog, expected) and top == expected:
            add("CHANGELOG.md", expected)
        else:
            add("CHANGELOG.md", top if top != expected else "")
    except OSError:
        add("CHANGELOG.md", "")

    try:
        reference = (root / API_REFERENCE).read_text(encoding="utf-8")
    except OSError:
        reference = ""
    if reference:
        match = API_VERSION_HEADING.search(reference)
        add("docs/API.md", match.group(1) if match else "")

    return spots


def _version_detail(spots: list[dict[str, Any]]) -> tuple[bool, str]:
    bad = [spot for spot in spots if not spot["ok"]]
    expected = spots[0]["expected"] if spots else ""
    if not expected:
        return False, "server/__init__.py has no __version__"
    if not bad:
        return True, f"all {len(spots)} version spots match {expected}"
    lines = [
        f"{spot['name']}={spot['found'] or 'missing'} (want {expected})"
        for spot in bad
    ]
    return False, "; ".join(lines)[:600]


def _check_command(name: str, script: str, root: Path, timeout: int = 40) -> dict[str, Any]:
    path = root / script
    if not path.is_file():
        return {"name": name, "ok": False, "detail": f"{script} not found"}
    rc, out, err = _run([sys.executable, script], root, timeout=timeout)
    return {"name": name, "ok": rc == 0, "detail": _output_line(rc, out, err)}


def _manifest_state(root: Path) -> dict[str, Any]:
    manifests = (
        sorted((root / "data").rglob("*.csv.manifest.json"))
        if (root / "data").is_dir()
        else []
    )
    cache: dict[str, tuple[str, int, int]] = {}
    problems: list[str] = []
    for path in manifests:
        rel = path.relative_to(root).as_posix()
        data_path = path.with_name(path.name[: -len(".manifest.json")])
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            problems.append(f"{rel}: unreadable ({error})")
            continue
        if not isinstance(manifest, dict):
            problems.append(f"{rel}: not a JSON object")
            continue
        if not data_path.is_file():
            problems.append(f"{rel}: missing data file {data_path.name}")
            continue
        digest, size, rows = _file_fingerprint(data_path, cache)
        if manifest.get("sha256") != digest:
            problems.append(f"{rel}: sha256 mismatch")
        if "bytes" in manifest and manifest.get("bytes") != size:
            problems.append(f"{rel}: bytes mismatch")
        if "rows" in manifest and manifest.get("rows") != rows:
            problems.append(f"{rel}: rows mismatch")

    dataset_count = 0
    okx_manifest = root / "docs" / "research" / "okx-datasets-manifest.json"
    if okx_manifest.is_file():
        try:
            payload = json.loads(okx_manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            problems.append(f"docs/research/okx-datasets-manifest.json: unreadable ({error})")
            payload = {}
        entries = payload.get("datasets") if isinstance(payload, dict) else None
        if isinstance(entries, list):
            dataset_count = len(entries)
            for entry in entries:
                if not isinstance(entry, dict) or not entry.get("path"):
                    continue
                data_path = root / str(entry["path"])
                if not data_path.is_file():
                    problems.append(f"okx-datasets-manifest: missing {entry['path']}")
                    continue
                digest, size, rows = _file_fingerprint(data_path, cache)
                if entry.get("sha256") != digest:
                    problems.append(f"okx-datasets-manifest: sha256 mismatch for {entry['path']}")
                if "bytes" in entry and entry.get("bytes") != size:
                    problems.append(f"okx-datasets-manifest: bytes mismatch for {entry['path']}")
                if "rows" in entry and entry.get("rows") != rows:
                    problems.append(f"okx-datasets-manifest: rows mismatch for {entry['path']}")
    return {
        "manifests": len(manifests),
        "datasets": dataset_count,
        "problems": problems,
    }


def _check_manifests(root: Path) -> dict[str, Any]:
    state = _manifest_state(root)
    problems = state["problems"]
    if not problems:
        return {
            "name": "manifests",
            "ok": True,
            "detail": f"{state['manifests']} data manifests and {state['datasets']} dataset entries match",
        }
    detail = f"{len(problems)} stale: " + "; ".join(problems[:5])
    return {"name": "manifests", "ok": False, "detail": detail[:600]}


def _tracked_files(root: Path) -> list[str]:
    rc, out, _err = _run(["git", "ls-files", "-z"], root, timeout=20)
    if rc != 0:
        return []
    return [
        item.decode("utf-8", errors="replace")
        for item in out.encode("utf-8").split(b"\0")
        if item
    ]


def _tracked_generated(root: Path) -> list[str]:
    """Tracked files that are build output, logs, caches or temp files."""
    found: list[str] = []
    for relative in _tracked_files(root):
        posix = relative.replace("\\", "/")
        name = posix.rsplit("/", 1)[-1]
        if (
            any(part in posix for part in GENERATED_PATH_PARTS)
            or posix.lower().endswith(GENERATED_SUFFIXES)
            or name in GENERATED_NAMES
        ):
            found.append(posix)
    return found


def _gitignore_missing(root: Path) -> list[str]:
    try:
        lines = {
            line.strip()
            for line in (root / ".gitignore").read_text(encoding="utf-8").splitlines()
        }
    except OSError:
        lines = set()
    return [pattern for pattern in REQUIRED_IGNORE_PATTERNS if pattern not in lines]


def _check_gitignore(root: Path) -> dict[str, Any]:
    missing = _gitignore_missing(root)
    tracked = _tracked_generated(root)
    if not missing and not tracked:
        return {
            "name": "gitignore_hygiene",
            "ok": True,
            "detail": (
                f".gitignore covers {len(REQUIRED_IGNORE_PATTERNS)} generated paths; "
                "0 tracked generated files"
            ),
        }
    parts: list[str] = []
    if missing:
        parts.append("missing patterns: " + ", ".join(missing))
    if tracked:
        parts.append("tracked generated files: " + ", ".join(tracked[:5]))
    return {"name": "gitignore_hygiene", "ok": False, "detail": "; ".join(parts)[:600]}


def _frontend_english_pattern(root: Path) -> re.Pattern[str] | None:
    """Read the banned word pattern from the frontend English test.

    The agent and the test share one word list, so there is nothing to drift.
    """
    path = root / FRONTEND_ENGLISH_TEST
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return None
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        names = [target.id for target in node.targets if isinstance(target, ast.Name)]
        if "BANNED" not in names or not isinstance(node.value, ast.Call):
            continue
        if not node.value.args:
            continue
        argument = node.value.args[0]
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
            try:
                return re.compile(argument.value, re.IGNORECASE)
            except re.error:
                return None
    return None


def _check_frontend_english(root: Path) -> dict[str, Any]:
    source = root / "frontend" / "src"
    if not source.is_dir():
        return {"name": "frontend_english", "ok": True, "detail": "no frontend source"}
    pattern = _frontend_english_pattern(root)
    if pattern is None:
        return {
            "name": "frontend_english",
            "ok": False,
            "detail": f"{FRONTEND_ENGLISH_TEST} has no BANNED pattern for the frontend copy check",
        }
    files = 0
    hits: list[str] = []
    for path in sorted(source.rglob("*")):
        if path.suffix not in {".ts", ".tsx"} or not path.is_file():
            continue
        relative = path.relative_to(source)
        if "__tests__" in relative.parts:
            continue
        files += 1
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for number, line in enumerate(lines, 1):
            match = pattern.search(line)
            if match:
                hits.append(f"{relative.as_posix()}:{number}: {match.group(0)}")
    if hits:
        return {
            "name": "frontend_english",
            "ok": False,
            "detail": f"{len(hits)} banned word(s) in frontend source: " + "; ".join(hits[:5])[:600],
        }
    return {
        "name": "frontend_english",
        "ok": True,
        "detail": f"{files} frontend files checked, 0 banned words",
    }


def _requirements_pins(text: str) -> dict[str, dict[str, Any]]:
    """Read ``name==version`` pins from requirements.txt with their sha256 hash flag."""
    pins: dict[str, dict[str, Any]] = {}
    current: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            current = None
            continue
        if stripped.startswith("--hash="):
            if current is not None and stripped.startswith("--hash=sha256:"):
                pins[current]["hash"] = True
            continue
        if "==" in stripped:
            name, _, rest = stripped.partition("==")
            key = name.strip().lower().replace("_", "-")
            version = rest.split()[0].strip()
            pins[key] = {"version": version, "hash": "--hash=sha256:" in stripped}
            current = key
        else:
            current = None
    return pins


def _check_requirements_sync(root: Path) -> dict[str, Any]:
    """Every pyproject dependency must be pinned in requirements.txt with a sha256 hash."""
    pyproject = root / "pyproject.toml"
    requirements = root / "requirements.txt"
    if not pyproject.is_file() or not requirements.is_file():
        return {"name": "requirements_sync", "ok": True, "detail": "no requirements manifest to compare"}
    try:
        payload = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        specs = [str(item) for item in (payload.get("project") or {}).get("dependencies") or []]
    except (OSError, ValueError) as error:
        return {"name": "requirements_sync", "ok": False, "detail": f"pyproject.toml is unreadable: {error}"[:400]}
    try:
        pins = _requirements_pins(requirements.read_text(encoding="utf-8"))
    except OSError as error:
        return {"name": "requirements_sync", "ok": False, "detail": f"requirements.txt is unreadable: {error}"[:400]}
    problems: list[str] = []
    checked = 0
    for spec in specs:
        match = DEP_SPEC.match(spec.strip())
        if not match:
            continue
        name = match.group(1)
        key = name.lower().replace("_", "-")
        minimum = match.group(2)
        pin = pins.get(key)
        checked += 1
        if pin is None:
            problems.append(f"{name} is not pinned in requirements.txt")
            continue
        if minimum and _version_tuple(str(pin["version"])) < _version_tuple(minimum):
            problems.append(f"{name} pin {pin['version']} is below pyproject minimum {minimum}")
        if not pin.get("hash"):
            problems.append(f"{name} pin has no sha256 hash")
    if problems:
        return {
            "name": "requirements_sync",
            "ok": False,
            "detail": f"{len(problems)} requirements problem(s): " + "; ".join(problems[:5])[:600],
        }
    return {
        "name": "requirements_sync",
        "ok": True,
        "detail": f"{checked} pyproject dependencies pinned with sha256 hashes in requirements.txt",
    }


def _branch_state(head_line: str) -> tuple[str, int, int]:
    """Branch name, commits ahead and behind from the first git status line."""
    branch = head_line.split("...", 1)[0].strip()
    ahead = 0
    behind = 0
    track = re.search(r"\[([^\]]+)\]\s*$", head_line)
    if track:
        ahead_match = re.search(r"ahead (\d+)", track.group(1))
        behind_match = re.search(r"behind (\d+)", track.group(1))
        ahead = int(ahead_match.group(1)) if ahead_match else 0
        behind = int(behind_match.group(1)) if behind_match else 0
    if branch.startswith("HEAD (no branch)"):
        branch = "detached"
    elif branch.startswith("No commits yet on "):
        branch = branch[len("No commits yet on "):]
    return branch, ahead, behind


def _git_signal(root: Path) -> dict[str, Any]:
    """Current branch, short HEAD, ahead/behind counts and dirty file count."""
    rc, out, err = _run(["git", "status", "--porcelain=v1", "--branch"], root, timeout=15)
    if rc != 0:
        return {
            "available": False,
            "branch": "",
            "head": "",
            "dirty": 0,
            "ahead": 0,
            "behind": 0,
            "detail": _output_line(rc, out, err)[:200],
        }
    lines = [line for line in out.splitlines() if line.strip()]
    branch = ""
    ahead = 0
    behind = 0
    if lines and lines[0].startswith("## "):
        branch, ahead, behind = _branch_state(lines.pop(0)[3:])
    rc_sha, sha, _err = _run(["git", "rev-parse", "--short", "HEAD"], root, timeout=15)
    return {
        "available": True,
        "branch": branch or "unknown",
        "head": sha.strip() if rc_sha == 0 else "",
        "dirty": len(lines),
        "ahead": ahead,
        "behind": behind,
    }


def _spec_bundle_paths(root: Path) -> list[str]:
    """Literal ``ROOT / "a" / "b"`` paths from the PyInstaller spec, as posix paths."""
    try:
        text = (root / INSTALLER_SPEC).read_text(encoding="utf-8")
    except OSError:
        return []
    paths: list[str] = []
    for match in SPEC_PATH.finditer(text):
        parts = re.findall(r'"([^"]+)"', match.group(1))
        if parts:
            paths.append("/".join(parts))
    return paths


def _is_generated_bundle(relative: str) -> bool:
    return any(relative == part.rstrip("/") or relative.startswith(part) for part in GENERATED_PATH_PARTS)


def _check_installer_files(root: Path) -> dict[str, Any]:
    """Every literal file the installer spec bundles must exist in the checkout."""
    spec = root / INSTALLER_SPEC
    if not spec.is_file():
        return {"name": "installer_files", "ok": True, "detail": "no installer spec"}
    paths = _spec_bundle_paths(root)
    if not paths:
        return {"name": "installer_files", "ok": False, "detail": f"{INSTALLER_SPEC} lists no bundled paths"}
    checked = 0
    skipped = 0
    missing: list[str] = []
    for relative in paths:
        if _is_generated_bundle(relative):
            skipped += 1
            continue
        checked += 1
        if not (root / relative).exists():
            missing.append(relative)
    if missing:
        return {
            "name": "installer_files",
            "ok": False,
            "detail": f"{INSTALLER_SPEC} bundles missing files: " + ", ".join(missing[:8])[:600],
        }
    detail = f"{checked} bundled paths exist"
    if skipped:
        detail += f"; {skipped} generated path skipped"
    return {"name": "installer_files", "ok": True, "detail": detail}


def _installer_missing(root: Path) -> list[str]:
    """Literal bundle paths from the spec that do not exist and are not generated."""
    missing: list[str] = []
    for relative in _spec_bundle_paths(root):
        if _is_generated_bundle(relative) or (root / relative).exists():
            continue
        missing.append(relative)
    return missing


BUNDLE_SKIP_DIRS = frozenset(
    {".git", "node_modules", "__pycache__", ".pytest_cache", ".build", "dist", "downloaded_files"}
)


def _bundle_candidates(root: Path) -> dict[str, list[str]]:
    """Every checkout file by basename, skipping generated and tool folders."""
    index: dict[str, list[str]] = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(name for name in dirs if name not in BUNDLE_SKIP_DIRS)
        for name in files:
            relative = os.path.relpath(os.path.join(base, name), root).replace("\\", "/")
            index.setdefault(name, []).append(relative)
    return index


def _act_fix_installer_files(root: Path, dry_run: bool) -> dict[str, Any]:
    spec = root / INSTALLER_SPEC
    if not spec.is_file():
        return {"ok": True, "changed": [], "detail": "no installer spec"}
    missing = _installer_missing(root)
    if not missing:
        return {
            "ok": True,
            "changed": [],
            "detail": f"{len(_spec_bundle_paths(root))} bundle paths already exist",
        }
    index = _bundle_candidates(root)
    moves: dict[str, str] = {}
    unresolved: list[str] = []
    for relative in missing:
        matches = index.get(Path(relative).name, [])
        if len(matches) == 1:
            moves[relative] = matches[0]
        elif matches:
            unresolved.append(f"{relative} ({len(matches)} matches)")
        else:
            unresolved.append(relative)
    if unresolved:
        return {
            "ok": False,
            "changed": [],
            "detail": f"cannot fix {len(unresolved)} missing bundle path(s): " + ", ".join(unresolved[:5])[:400],
        }
    try:
        text = spec.read_text(encoding="utf-8")
    except OSError as error:
        return {"ok": False, "changed": [], "detail": f"cannot read {INSTALLER_SPEC}: {error}"[:400]}
    updated = text
    count = 0
    for old, new in moves.items():
        old_expr = "ROOT / " + " / ".join(f'"{part}"' for part in old.split("/"))
        new_expr = "ROOT / " + " / ".join(f'"{part}"' for part in new.split("/"))
        if old_expr in updated:
            updated = updated.replace(old_expr, new_expr)
            count += 1
    if updated == text:
        return {
            "ok": False,
            "changed": [],
            "detail": f"could not rewrite {INSTALLER_SPEC} for {len(moves)} missing path(s)",
        }
    if dry_run:
        return {
            "ok": True,
            "changed": [INSTALLER_SPEC],
            "detail": f"dry run: would rewrite {count} bundle path(s) in {INSTALLER_SPEC}",
        }
    _write_text(spec, updated)
    remaining = _installer_missing(root)
    if remaining:
        return {
            "ok": False,
            "changed": [INSTALLER_SPEC],
            "detail": "bundle paths still missing: " + ", ".join(remaining[:5])[:400],
        }
    return {
        "ok": True,
        "changed": [INSTALLER_SPEC],
        "detail": f"rewrote {count} moved bundle path(s) in {INSTALLER_SPEC}",
    }


def _iss_references(root: Path) -> list[dict[str, Any]]:
    """Literal file paths from installer/ezur.iss, resolved from the repo root."""
    try:
        text = (root / INSTALLER_SCRIPT).read_text(encoding="utf-8")
    except OSError:
        return []
    script = root / INSTALLER_SCRIPT
    refs: list[dict[str, Any]] = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(";"):
            continue
        match = ISS_SOURCE.search(line)
        if match is not None:
            raw = match.group("path")
        else:
            key = ISS_KEY_PATH.match(line)
            if key is None:
                continue
            raw = key.group("path")
        if any(token in raw for token in ("*", "?", "{", "}", "%")):
            continue
        normalized = raw.replace("\\", "/")
        if normalized.startswith("/") or ":" in normalized.split("/")[0]:
            continue
        relative = os.path.relpath(os.path.normpath(os.path.join(script.parent, normalized)), root).replace("\\", "/")
        if relative.startswith(".."):
            continue
        refs.append({"line": number, "raw": raw, "relative": relative})
    return refs


def _is_generated_iss(relative: str) -> bool:
    """Build output paths the release workflow creates before compiling the setup."""
    return _is_generated_bundle(relative) or relative.startswith(("dist_exe/", "dist_installer/", "dist/"))


def _installer_script_state(root: Path) -> dict[str, Any]:
    checked: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for ref in _iss_references(root):
        if _is_generated_iss(ref["relative"]):
            skipped.append(ref)
            continue
        checked.append(ref)
        if not (root / ref["relative"]).exists():
            missing.append(ref)
    return {"checked": checked, "skipped": skipped, "missing": missing}


def _check_installer_script(root: Path) -> dict[str, Any]:
    """Every literal file path in installer/ezur.iss exists in the checkout."""
    if not (root / INSTALLER_SCRIPT).is_file():
        return {"name": "installer_script", "ok": True, "detail": "no installer script"}
    state = _installer_script_state(root)
    if not state["checked"] and not state["skipped"]:
        return {"name": "installer_script", "ok": False, "detail": f"{INSTALLER_SCRIPT} lists no file paths"}
    missing = state["missing"]
    if missing:
        problems = [f"{item['relative']} (line {item['line']})" for item in missing[:6]]
        return {
            "name": "installer_script",
            "ok": False,
            "detail": f"{INSTALLER_SCRIPT} references missing files: " + ", ".join(problems)[:600],
        }
    count = len(state["checked"])
    detail = f"checked {count} installer script path{'s' if count != 1 else ''}"
    if state["skipped"]:
        skipped = len(state["skipped"])
        detail += f"; skipped {skipped} generated path{'s' if skipped != 1 else ''}"
    return {"name": "installer_script", "ok": True, "detail": detail}


def _iss_moves(root: Path) -> tuple[dict[str, str], list[str]]:
    """Moved targets for missing installer script paths, and the unresolved ones."""
    state = _installer_script_state(root)
    index = _bundle_candidates(root)
    moves: dict[str, str] = {}
    unresolved: list[str] = []
    for item in state["missing"]:
        relative = item["relative"]
        matches = index.get(Path(relative).name, [])
        if len(matches) == 1:
            moves[relative] = matches[0]
        elif matches:
            unresolved.append(f"{relative} ({len(matches)} matches)")
        else:
            unresolved.append(relative)
    return moves, unresolved


def _rewrite_iss(root: Path, moves: dict[str, str]) -> str | None:
    """The installer script text with every moved path rewritten for its new file."""
    try:
        text = (root / INSTALLER_SCRIPT).read_text(encoding="utf-8")
    except OSError:
        return None
    lines = text.splitlines()
    changed = 0
    for item in _installer_script_state(root)["missing"]:
        target = moves.get(item["relative"])
        index = int(item["line"]) - 1
        if target is None or index < 0 or index >= len(lines):
            continue
        raw = item["raw"]
        if raw not in lines[index]:
            continue
        new_raw = os.path.relpath(root / target, root / "installer").replace("/", "\\")
        lines[index] = lines[index].replace(raw, new_raw)
        changed += 1
    if not changed:
        return None
    trailing = "\n" if text.endswith("\n") else ""
    return "\n".join(lines) + trailing


def _act_fix_installer_script(root: Path, dry_run: bool) -> dict[str, Any]:
    """Rewrite a moved setup icon or source path in installer/ezur.iss."""
    if not (root / INSTALLER_SCRIPT).is_file():
        return {"ok": True, "changed": [], "detail": "no installer script"}
    state = _installer_script_state(root)
    if not state["missing"]:
        check = _check_installer_script(root)
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    moves, unresolved = _iss_moves(root)
    if unresolved:
        return {
            "ok": False,
            "changed": [],
            "detail": f"cannot fix {len(unresolved)} missing installer script path(s): " + ", ".join(unresolved[:5])[:400],
        }
    updated = _rewrite_iss(root, moves)
    if updated is None:
        return {
            "ok": False,
            "changed": [],
            "detail": f"could not rewrite {INSTALLER_SCRIPT} for {len(moves)} missing path(s)",
        }
    if dry_run:
        return {
            "ok": True,
            "changed": [INSTALLER_SCRIPT],
            "detail": f"dry run: would rewrite {len(moves)} installer script path(s) in {INSTALLER_SCRIPT}",
        }
    _write_text(root / INSTALLER_SCRIPT, updated)
    remaining = _installer_script_state(root)["missing"]
    if remaining:
        return {
            "ok": False,
            "changed": [INSTALLER_SCRIPT],
            "detail": "installer script paths still missing: "
            + ", ".join(item["relative"] for item in remaining[:5])[:400],
        }
    return {
        "ok": True,
        "changed": [INSTALLER_SCRIPT],
        "detail": f"rewrote {len(moves)} moved installer script path(s) in {INSTALLER_SCRIPT}",
    }


def _act_verify_installer_script(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_installer_script(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": f"installer script check failed: {check['detail']}"[:400]}


def _api_routes(root: Path) -> list[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    for name in API_SOURCES:
        try:
            text = (root / "server" / name).read_text(encoding="utf-8")
        except OSError:
            continue
        routes.update((method.upper(), path) for method, path in API_ROUTE.findall(text))
    return sorted(routes)


def _route_documented(lines: list[str], method: str, path: str) -> bool:
    pattern = re.compile(rf"\b{re.escape(method)}\b")
    return any(path in line and pattern.search(line) for line in lines)


def _check_api_docs(root: Path) -> dict[str, Any]:
    """Every route method and path in server/api.py and server/main.py is on one line of docs/API.md."""
    routes = _api_routes(root)
    if not routes:
        return {"name": "api_docs", "ok": True, "detail": "no API routes to check"}
    try:
        reference = (root / API_REFERENCE).read_text(encoding="utf-8")
    except OSError:
        return {"name": "api_docs", "ok": False, "detail": f"{API_REFERENCE} not found"}
    lines = reference.splitlines()
    missing = [
        f"{method} {path}" for method, path in routes if not _route_documented(lines, method, path)
    ]
    if missing:
        return {
            "name": "api_docs",
            "ok": False,
            "detail": f"{len(missing)} route(s) missing from {API_REFERENCE}: " + ", ".join(missing[:8])[:600],
        }
    return {
        "name": "api_docs",
        "ok": True,
        "detail": f"{len(routes)} route method/path pairs documented in {API_REFERENCE}",
    }


def _frontend_lock_problems(root: Path) -> tuple[int, list[str]]:
    try:
        package = json.loads((root / FRONTEND_PACKAGE).read_text(encoding="utf-8"))
        lock = json.loads((root / FRONTEND_LOCK).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0, ["unreadable package.json or package-lock.json"]
    packages = lock.get("packages") if isinstance(lock, dict) else None
    locked = packages.get("") if isinstance(packages, dict) else None
    if not isinstance(package, dict) or not isinstance(locked, dict):
        return 0, ["unreadable package.json or package-lock.json"]
    count = 0
    problems: list[str] = []
    for section in LOCK_SECTIONS:
        wanted = package.get(section) if isinstance(package.get(section), dict) else {}
        found = locked.get(section) if isinstance(locked.get(section), dict) else {}
        count += len(wanted)
        for name in sorted(set(wanted) - set(found)):
            problems.append(f"{name} missing from package-lock.json")
        for name in sorted(set(found) - set(wanted)):
            problems.append(f"{name} only in package-lock.json")
        for name in sorted(set(wanted) & set(found)):
            if wanted[name] != found[name]:
                problems.append(f"{name} {found[name]} != {wanted[name]}")
    return count, problems


def _check_frontend_lock(root: Path) -> dict[str, Any]:
    """frontend/package.json dependencies match the root entry of package-lock.json."""
    if not (root / FRONTEND_PACKAGE).is_file() or not (root / FRONTEND_LOCK).is_file():
        return {"name": "frontend_lock", "ok": True, "detail": "no frontend lock to check"}
    count, problems = _frontend_lock_problems(root)
    if problems:
        return {
            "name": "frontend_lock",
            "ok": False,
            "detail": "package.json and package-lock.json differ: " + "; ".join(problems[:8])[:600],
        }
    return {
        "name": "frontend_lock",
        "ok": True,
        "detail": f"{count} frontend dependencies match package-lock.json",
    }


def _act_verify_installer_files(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_installer_files(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": f"installer bundle check failed: {check['detail']}"[:400]}


def _act_verify_frontend_lock(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_frontend_lock(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": f"frontend lock check failed: {check['detail']}"[:400]}


def _workflow_uses(root: Path) -> list[tuple[str, int, str, str]]:
    base = root / WORKFLOW_DIR
    if not base.is_dir():
        return []
    found: list[tuple[str, int, str, str]] = []
    for path in sorted(base.rglob("*.yml")) + sorted(base.rglob("*.yaml")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        block: int | None = None
        for number, line in enumerate(lines, 1):
            stripped = line.strip()
            if block is not None:
                if stripped and len(line) - len(line.lstrip()) <= block:
                    block = None
                else:
                    continue
            if not stripped or stripped.startswith("#"):
                continue
            if ACTION_BLOCK.search(line):
                block = len(line) - len(line.lstrip())
                continue
            match = ACTION_USE.match(line)
            if match:
                relative = path.relative_to(root).as_posix()
                found.append((relative, number, match.group("ref"), match.group("label") or ""))
    return found


def _check_action_pins(root: Path) -> dict[str, Any]:
    """Every workflow uses: line is pinned to a commit with a release label or a local action that exists."""
    uses = _workflow_uses(root)
    if not uses:
        return {"name": "action_pins", "ok": True, "detail": "no workflow files to check"}
    problems: list[str] = []
    pinned = 0
    local = 0
    for relative, number, ref, label in uses:
        if ref.startswith(("./", "../")):
            local += 1
            if not (root / ref).exists():
                problems.append(f"{ref} does not exist ({relative}:{number})")
            continue
        match = ACTION_PIN.match(ref)
        if not match:
            problems.append(f"{ref} is not a full commit ({relative}:{number})")
            continue
        pinned += 1
        repo, sha = match.group("repo"), match.group("sha").lower()
        if not label or not ACTION_LABEL.match(label):
            problems.append(f"{repo}@{sha[:12]} has no release label ({relative}:{number})")
        elif sha == ACTION_PLACEHOLDER:
            problems.append(f"{repo}@{sha[:12]} is a placeholder commit ({relative}:{number})")
    if problems:
        return {
            "name": "action_pins",
            "ok": False,
            "detail": f"{len(problems)} action pin problem(s): " + "; ".join(problems[:6])[:600],
        }
    detail = f"{pinned} action pins pinned to a commit with a version label"
    if local:
        detail += f"; {local} local action{'s' if local != 1 else ''} exist{'s' if local == 1 else ''}"
    return {"name": "action_pins", "ok": True, "detail": detail}


def _act_verify_action_pins(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_action_pins(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": f"action pins check failed: {check['detail']}"[:400]}


def _ruff_targets(root: Path) -> list[str]:
    """The CI lint targets that exist in this checkout."""
    return [name for name in RUFF_TARGETS if (root / name).exists()]


def _ruff_missing(out: str, err: str) -> bool:
    """True when ruff is not installed in this Python."""
    text = f"{out}\n{err}"
    return "No module named ruff" in text or "No module named 'ruff'" in text


def _ruff_issues(out: str) -> list[str]:
    """Concise ruff diagnostic lines, without the summary lines."""
    issues: list[str] = []
    for raw in out.splitlines():
        line = raw.strip().replace("\\", "/")
        if not line:
            continue
        if line.startswith(("Found ", "Would fix ", "[*]", "All checks passed", "No fixes available")):
            continue
        issues.append(line)
    return issues


def _ruff_error_paths(out: str) -> list[str]:
    """Relative files named by the concise ruff diagnostics, in order."""
    paths: list[str] = []
    for line in _ruff_issues(out):
        match = RUFF_ERROR.match(line)
        if match:
            path = match.group("path")
            if path not in paths:
                paths.append(path)
    return paths


def _check_ruff(root: Path) -> dict[str, Any]:
    """ruff check passes on the same targets as the CI lint gate."""
    targets = _ruff_targets(root)
    if not targets:
        return {"name": "ruff", "ok": True, "detail": "no python targets to lint"}
    rc, out, err = _run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "--output-format", "concise", *targets],
        root,
        timeout=RUFF_TIMEOUT,
    )
    if _ruff_missing(out, err):
        return {"name": "ruff", "ok": True, "detail": "ruff is not installed; lint check skipped"}
    if rc == 0:
        return {
            "name": "ruff",
            "ok": True,
            "detail": f"ruff clean on {len(targets)} targets: {', '.join(targets)}",
        }
    issues = _ruff_issues(out)
    if not issues:
        return {"name": "ruff", "ok": False, "detail": f"ruff failed: {_output_line(rc, out, err)}"[:400]}
    summary = re.search(r"^Found (\d+) error", out, re.MULTILINE)
    count = int(summary.group(1)) if summary else len(issues)
    detail = f"{count} ruff lint problem(s): " + "; ".join(issues[:5])
    return {"name": "ruff", "ok": False, "detail": detail[:600]}


def _act_fix_ruff(root: Path, dry_run: bool) -> dict[str, Any]:
    """Apply the safe ruff --fix fixes on the CI lint targets, then re-check."""
    targets = _ruff_targets(root)
    if not targets:
        return {"ok": True, "changed": [], "detail": "no python targets to lint"}
    check = _check_ruff(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    if dry_run:
        _rc, out, _err = _run(
            [sys.executable, "-m", "ruff", "check", "--no-cache", "--fix", "--diff", *targets],
            root,
            timeout=RUFF_TIMEOUT,
        )
        changed = sorted(
            {
                line[4:].strip().replace("\\", "/")
                for line in out.splitlines()
                if line.startswith("+++ ") and line[4:].strip()
            }
        )
        if not changed:
            return {
                "ok": False,
                "changed": [],
                "detail": f"ruff --fix has no safe fix for this lint problem: {check['detail']}"[:400],
            }
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: ruff --fix would rewrite {len(changed)} file(s): {', '.join(changed[:5])}"[:400],
        }
    _rc, out, _err = _run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "--output-format", "concise", *targets],
        root,
        timeout=RUFF_TIMEOUT,
    )
    stamps: dict[str, tuple[int, int]] = {}
    for relative in _ruff_error_paths(out):
        path = root / relative
        if path.is_file():
            stat = path.stat()
            stamps[relative] = (stat.st_mtime_ns, stat.st_size)
    _run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "--fix", "--output-format", "concise", *targets],
        root,
        timeout=RUFF_TIMEOUT,
    )
    changed: list[str] = []
    for relative, stamp in sorted(stamps.items()):
        path = root / relative
        if not path.is_file():
            continue
        stat = path.stat()
        if (stat.st_mtime_ns, stat.st_size) != stamp:
            changed.append(relative)
    after = _check_ruff(root)
    if after["ok"]:
        if changed:
            detail = f"fixed ruff lint in {len(changed)} file(s): {', '.join(changed[:5])}"
        else:
            detail = f"ruff --fix ran: {after['detail']}"
        return {"ok": True, "changed": changed, "detail": detail[:400]}
    return {
        "ok": False,
        "changed": changed,
        "detail": f"ruff lint still failing after fix: {after['detail']}"[:400],
    }


def _act_verify_ruff(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_ruff(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": f"ruff lint check failed: {check['detail']}"[:400]}


def _module_exists(root: Path, module: str) -> bool:
    """True when a dotted module resolves to a .py file or a package in the checkout."""
    base = root.joinpath(*module.split("."))
    return base.with_suffix(".py").is_file() or (base / "__init__.py").is_file()


def _workflow_refs(root: Path) -> list[tuple[str, int, str, str]]:
    """(workflow, line, kind, ref) for every repo file or module a workflow calls."""
    base = root / WORKFLOW_DIR
    if not base.is_dir():
        return []
    found: list[tuple[str, int, str, str]] = []
    for path in sorted(base.rglob("*.yml")) + sorted(base.rglob("*.yaml")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        relative = path.relative_to(root).as_posix()
        for number, raw in enumerate(lines, 1):
            if raw.lstrip().startswith("#"):
                continue
            line = raw.replace("\\", "/")
            for match in WORKFLOW_REF_FILE.finditer(line):
                found.append((relative, number, "file", match.group("path")))
            for match in WORKFLOW_REF_MODULE.finditer(line):
                found.append((relative, number, "module", match.group("module")))
    return found


def _workflow_ref_state(root: Path) -> dict[str, Any]:
    """The workflow file and module references that exist and the ones that do not."""
    files: set[str] = set()
    modules: set[str] = set()
    missing: dict[str, tuple[str, int, str]] = {}
    for relative, number, kind, ref in _workflow_refs(root):
        if kind == "file":
            files.add(ref)
            ok = (root / ref).is_file()
        else:
            modules.add(ref)
            ok = _module_exists(root, ref)
        if not ok and ref not in missing:
            missing[ref] = (relative, number, kind)
    return {"files": files, "modules": modules, "missing": missing}


def _check_workflow_refs(root: Path) -> dict[str, Any]:
    """Every repo file and module a workflow calls exists in the checkout."""
    state = _workflow_ref_state(root)
    if not state["files"] and not state["modules"]:
        return {"name": "workflow_refs", "ok": True, "detail": "no workflow files to check"}
    missing = state["missing"]
    if missing:
        problems = [
            f"{ref} does not exist ({relative}:{number})"
            for ref, (relative, number, _kind) in list(missing.items())[:6]
        ]
        return {
            "name": "workflow_refs",
            "ok": False,
            "detail": f"{len(missing)} workflow reference problem(s): " + "; ".join(problems)[:600],
        }
    return {
        "name": "workflow_refs",
        "ok": True,
        "detail": f"{len(state['files'])} workflow files and {len(state['modules'])} module calls exist",
    }


def _workflow_ref_moves(root: Path) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """Moved targets for missing references, and the ones that cannot be resolved."""
    state = _workflow_ref_state(root)
    index = _bundle_candidates(root)
    file_moves: dict[str, str] = {}
    module_moves: dict[str, str] = {}
    unresolved: list[str] = []
    for ref, (_relative, _number, kind) in state["missing"].items():
        if kind == "file":
            matches = index.get(Path(ref).name, [])
            if len(matches) == 1:
                file_moves[ref] = matches[0]
            elif matches:
                unresolved.append(f"{ref} ({len(matches)} matches)")
            else:
                unresolved.append(ref)
        else:
            matches = index.get(ref.rsplit(".", 1)[-1] + ".py", [])
            if len(matches) == 1:
                module_moves[ref] = matches[0][:-3].replace("/", ".")
            elif matches:
                unresolved.append(f"{ref} ({len(matches)} matches)")
            else:
                unresolved.append(ref)
    return file_moves, module_moves, unresolved


def _rewrite_workflow_refs(
    root: Path, file_moves: dict[str, str], module_moves: dict[str, str]
) -> dict[Path, str]:
    """The new text of every workflow that names a moved reference."""
    base = root / WORKFLOW_DIR
    updates: dict[Path, str] = {}
    for path in sorted(base.rglob("*.yml")) + sorted(base.rglob("*.yaml")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        updated = text
        for old, new in file_moves.items():
            for variant_old, variant_new in ((old, new), (old.replace("/", "\\"), new.replace("/", "\\"))):
                pattern = rf"(?<![\w/.-])(?P<prefix>\./)?{re.escape(variant_old)}(?![\w./-])"
                updated = re.sub(
                    pattern,
                    lambda match, value=variant_new: (match.group("prefix") or "") + value,
                    updated,
                )
        for old, new in module_moves.items():
            updated = re.sub(
                rf"(-m\s+){re.escape(old)}(?![\w.])",
                lambda match, value=new: match.group(1) + value,
                updated,
            )
        if updated != text:
            updates[path] = updated
    return updates


def _act_fix_workflow_refs(root: Path, dry_run: bool) -> dict[str, Any]:
    """Rewrite a moved workflow script or module path when one file has that name."""
    state = _workflow_ref_state(root)
    if not state["missing"]:
        check = _check_workflow_refs(root)
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    file_moves, module_moves, unresolved = _workflow_ref_moves(root)
    if unresolved:
        return {
            "ok": False,
            "changed": [],
            "detail": f"cannot fix {len(unresolved)} missing workflow reference(s): " + ", ".join(unresolved[:5])[:400],
        }
    updates = _rewrite_workflow_refs(root, file_moves, module_moves)
    changed = sorted(path.relative_to(root).as_posix() for path in updates)
    if not updates:
        return {
            "ok": False,
            "changed": [],
            "detail": f"could not rewrite any workflow for {len(state['missing'])} missing reference(s)",
        }
    moved = len(file_moves) + len(module_moves)
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would rewrite {moved} workflow reference(s) in {', '.join(changed[:5])}"[:400],
        }
    for path, updated in updates.items():
        _write_text(path, updated)
    remaining = _check_workflow_refs(root)
    if not remaining["ok"]:
        return {
            "ok": False,
            "changed": changed,
            "detail": f"workflow references still missing: {remaining['detail']}"[:400],
        }
    return {
        "ok": True,
        "changed": changed,
        "detail": f"rewrote {moved} moved workflow reference(s) in {', '.join(changed[:5])}"[:400],
    }


def _act_verify_workflow_refs(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_workflow_refs(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": f"workflow references check failed: {check['detail']}"[:400]}


def _check_attribution(root: Path) -> dict[str, Any]:
    """Run the repo attribution gate on the newest commit."""
    if not (root / ATTRIBUTION_SCRIPT).is_file():
        return {"name": "attribution", "ok": True, "detail": "no attribution check script"}
    rc, _out, _err = _run(["git", "rev-parse", "--verify", "HEAD"], root, timeout=15)
    if rc != 0:
        return {"name": "attribution", "ok": True, "detail": "no commit to check yet"}
    rc, count, _err = _run(["git", "rev-list", "--count", "HEAD"], root, timeout=15)
    revision_range = "HEAD" if rc == 0 and count.strip() == "1" else "HEAD^..HEAD"
    rc, out, err = _run(
        [sys.executable, ATTRIBUTION_SCRIPT, "--range", revision_range],
        root,
        timeout=ATTRIBUTION_TIMEOUT,
    )
    if rc == 0:
        rc_sha, sha, _err = _run(["git", "rev-parse", "--short", "HEAD"], root, timeout=15)
        short = sha.strip() if rc_sha == 0 and sha.strip() else "HEAD"
        return {
            "name": "attribution",
            "ok": True,
            "detail": f"commit {short} passes the attribution check (ezurinho, no AI attribution)",
        }
    return {
        "name": "attribution",
        "ok": False,
        "detail": f"attribution check failed: {_output_line(rc, out, err)}"[:600],
    }


def _act_flag_attribution(root: Path, dry_run: bool) -> dict[str, Any]:
    """Report a commit that fails the attribution check. History is never rewritten."""
    check = _check_attribution(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {
        "ok": False,
        "changed": [],
        "detail": (
            f"cannot fix commit history: {check['detail']} "
            "Fix the commit author, committer or trailer by hand before pushing."
        )[:400],
    }


def _act_verify_attribution(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_attribution(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": str(check["detail"])[:400]}


def _check_oos_validation(root: Path) -> dict[str, Any]:
    """Validate the saved walk-forward result: complete, no look-ahead, verdicts follow the rule."""
    path = root / OOS_RESULT
    if not path.is_file():
        return {
            "name": "oos_validation",
            "ok": False,
            "detail": "config/walk-forward.json is missing; run python -m server.oos run",
        }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"name": "oos_validation", "ok": False, "detail": f"walk-forward result unreadable: {error}"[:300]}
    from .oos import check_result

    result = check_result(raw)
    return {"name": "oos_validation", "ok": bool(result["ok"]), "detail": str(result["detail"])[:400]}


def _act_flag_oos_validation(root: Path, dry_run: bool) -> dict[str, Any]:
    """Report a walk-forward result that is missing or breaks its own rule. It is never edited here."""
    check = _check_oos_validation(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {
        "ok": False,
        "changed": [],
        "detail": (
            f"cannot fix the walk-forward result by hand: {check['detail']} "
            "Run python -m server.oos run and commit config/walk-forward.json."
        )[:400],
    }


def _act_verify_oos_validation(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_oos_validation(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": str(check["detail"])[:400]}


def _check_nested_walk_forward(root: Path) -> dict[str, Any]:
    """Validate the saved nested walk-forward: train-only choice, no look-ahead, verdicts follow the rule."""
    path = root / NESTED_RESULT
    if not path.is_file():
        return {
            "name": "nested_walk_forward",
            "ok": False,
            "detail": "config/walk-forward-nested.json is missing; run python -m server.nested run",
        }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {
            "name": "nested_walk_forward",
            "ok": False,
            "detail": f"nested walk-forward result unreadable: {error}"[:300],
        }
    from .nested import check_nested

    result = check_nested(raw)
    return {"name": "nested_walk_forward", "ok": bool(result["ok"]), "detail": str(result["detail"])[:400]}


def _act_flag_nested_walk_forward(root: Path, dry_run: bool) -> dict[str, Any]:
    """Report a nested walk-forward result that is missing or breaks its own rule. It is never edited here."""
    check = _check_nested_walk_forward(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {
        "ok": False,
        "changed": [],
        "detail": (
            f"cannot fix the nested walk-forward result by hand: {check['detail']} "
            "Run python -m server.nested run and commit config/walk-forward-nested.json."
        )[:400],
    }


def _act_verify_nested_walk_forward(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_nested_walk_forward(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": str(check["detail"])[:400]}


def _check_strategy_audit(root: Path) -> dict[str, Any]:
    """Run the look-ahead, state and recursive audit on the shipped strategy."""
    try:
        from .strategy_audit import run_audit
    except Exception as error:  # noqa: BLE001 - an unreadable audit module is a failed check
        return {
            "name": "strategy_audit",
            "ok": False,
            "detail": f"audit module unreadable: {type(error).__name__}: {error}"[:300],
        }
    try:
        report = run_audit(mode="fast", root=root, write=False)
    except Exception as error:  # noqa: BLE001
        return {
            "name": "strategy_audit",
            "ok": False,
            "detail": f"audit failed: {type(error).__name__}: {error}"[:300],
        }
    return {
        "name": "strategy_audit",
        "ok": bool(report.get("ok")),
        "detail": str(report.get("detail") or "")[:600],
    }


def _act_flag_strategy_audit(root: Path, dry_run: bool) -> dict[str, Any]:
    """Report a strategy audit failure. The strategy is never edited here."""
    check = _check_strategy_audit(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {
        "ok": False,
        "changed": [],
        "detail": (
            f"the strategy audit failed: {check['detail']} "
            "Run python -m server.strategy_audit run and fix the strategy or indicator."
        )[:400],
    }


def _act_verify_strategy_audit(root: Path, dry_run: bool) -> dict[str, Any]:
    check = _check_strategy_audit(root)
    if check["ok"]:
        return {"ok": True, "changed": [], "detail": str(check["detail"])}
    return {"ok": False, "changed": [], "detail": str(check["detail"])[:400]}


def _int_value(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return max(0, value)
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _memory_problems(root: Path) -> list[str]:
    """What is wrong with .agent/memory.json, from the raw file on disk."""
    path = root / AGENT_DIR / MEMORY_NAME
    problems: list[str] = []
    temporary = path.with_name(path.name + ".tmp")
    if temporary.exists():
        problems.append(f"{AGENT_DIR}/{MEMORY_NAME}.tmp left over")
    if not path.is_file():
        return problems
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return problems + [f"unreadable memory: {error}"]
    if not isinstance(data, dict):
        return problems + ["memory is not a JSON object"]
    if data.get("version") != MEMORY_VERSION:
        problems.append(f"version={data.get('version')} (want {MEMORY_VERSION})")
    stats = data.get("stats")
    if not isinstance(stats, dict):
        problems.append("stats is not an object")
        stats = {}
    for kind, row in sorted(stats.items()):
        if not isinstance(row, dict):
            problems.append(f"stats.{kind} is not an object")
            continue
        wins = row.get("wins", 0)
        losses = row.get("losses", 0)
        tries = row.get("tries", 0)
        if not all(_is_count(value) for value in (wins, losses, tries)):
            problems.append(f"stats.{kind} counts are invalid")
        elif tries != wins + losses:
            problems.append(f"stats.{kind} tries does not equal wins + losses")
        streak = row.get("streak", 0)
        if not _is_count(streak):
            problems.append(f"stats.{kind} streak is invalid")
        if "win_streak" in row and not _is_count(row.get("win_streak")):
            problems.append(f"stats.{kind} win_streak is invalid")
        contexts = row.get("contexts")
        if contexts is not None and not isinstance(contexts, dict):
            problems.append(f"stats.{kind}.contexts is not an object")
        elif isinstance(contexts, dict):
            for context, entry in sorted(contexts.items()):
                if not isinstance(entry, dict):
                    problems.append(f"stats.{kind}.contexts.{context} is not an object")
                    continue
                cw = entry.get("wins", 0)
                cl = entry.get("losses", 0)
                ct = entry.get("tries", 0)
                if not all(_is_count(value) for value in (cw, cl, ct)):
                    problems.append(f"stats.{kind}.contexts.{context} counts are invalid")
                elif ct != cw + cl:
                    problems.append(f"stats.{kind}.contexts.{context} tries does not equal wins + losses")
                if "win_streak" in entry and not _is_count(entry.get("win_streak")):
                    problems.append(f"stats.{kind}.contexts.{context} win_streak is invalid")
    blocked = data.get("blocked")
    if not isinstance(blocked, list):
        problems.append("blocked is not a list")
    else:
        for item in blocked:
            if not isinstance(item, dict) or not item.get("kind") or not item.get("context"):
                problems.append("blocked entry is incomplete")
            elif not _is_count(item.get("failures", 0)) or int(item.get("failures", 0) or 0) < BLOCK_AFTER:
                problems.append(f"blocked {item.get('kind')}/{item.get('context')} has too few failures")
    history = data.get("history")
    if not isinstance(history, list):
        problems.append("history is not a list")
    else:
        if len(history) > HISTORY_CAP:
            problems.append(f"history has {len(history)} entries (cap {HISTORY_CAP})")
        for item in history[-HISTORY_CAP:]:
            if not isinstance(item, dict) or not item.get("kind") or not item.get("ts") or "ok" not in item:
                problems.append("history entry is incomplete")
                break
    idle = data.get("idle_cycles", 0)
    if not _is_count(idle):
        problems.append("idle_cycles is invalid")
    return problems


def _memory_health(root: Path) -> dict[str, Any]:
    path = root / AGENT_DIR / MEMORY_NAME
    problems = _memory_problems(root)
    if problems:
        return {"name": "memory_health", "ok": False, "detail": "; ".join(problems[:5])[:600]}
    if not path.is_file():
        return {"name": "memory_health", "ok": True, "detail": "no memory file yet"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    history = data.get("history") if isinstance(data.get("history"), list) else []
    return {
        "name": "memory_health",
        "ok": True,
        "detail": f"memory ok: {len(stats)} kinds, {len(history)} history entries",
    }


def _normalize_memory(data: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    moment = now or _now_utc()
    normalized: dict[str, Any] = {"version": MEMORY_VERSION}
    raw_stats = data.get("stats") if isinstance(data.get("stats"), dict) else {}
    stats: dict[str, Any] = {}
    for kind, row in raw_stats.items():
        if not isinstance(row, dict) or not str(kind).strip():
            continue
        wins = _int_value(row.get("wins"))
        losses = _int_value(row.get("losses"))
        entry: dict[str, Any] = {
            "wins": wins,
            "losses": losses,
            "tries": wins + losses,
            "streak": _int_value(row.get("streak")),
            "win_streak": _int_value(row.get("win_streak")),
            "last": row.get("last"),
        }
        raw_contexts = row.get("contexts") if isinstance(row.get("contexts"), dict) else {}
        contexts: dict[str, Any] = {}
        for context, crow in raw_contexts.items():
            if not isinstance(crow, dict):
                continue
            cw = _int_value(crow.get("wins"))
            cl = _int_value(crow.get("losses"))
            contexts[str(context)] = {
                "wins": cw,
                "losses": cl,
                "tries": cw + cl,
                "streak": _int_value(crow.get("streak")),
                "win_streak": _int_value(crow.get("win_streak")),
                "last": crow.get("last"),
            }
        if contexts:
            entry["contexts"] = contexts
        stats[str(kind)] = entry
    normalized["stats"] = stats
    raw_blocked = data.get("blocked") if isinstance(data.get("blocked"), list) else []
    blocked: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in raw_blocked:
        if not isinstance(item, dict) or not item.get("kind") or not item.get("context"):
            continue
        kind = str(item["kind"])
        context = str(item["context"])
        if (kind, context) in seen:
            continue
        failures = _int_value(item.get("failures"))
        if failures < BLOCK_AFTER:
            continue
        minutes = max(1, _int_value(item.get("cooldown_minutes"), COOLDOWN_MINUTES) or COOLDOWN_MINUTES)
        since = _parse_iso(item.get("since")) or moment
        until = _parse_iso(item.get("until")) or (since + timedelta(minutes=minutes))
        seen.add((kind, context))
        blocked.append(
            {
                "kind": kind,
                "context": context,
                "failures": failures,
                "since": _iso(since),
                "until": _iso(until),
                "cooldown_minutes": minutes,
            }
        )
    normalized["blocked"] = blocked
    raw_history = data.get("history") if isinstance(data.get("history"), list) else []
    history: list[dict[str, Any]] = []
    for item in raw_history:
        if not isinstance(item, dict) or not item.get("kind") or not item.get("ts") or "ok" not in item:
            continue
        row = dict(item)
        row["kind"] = str(row["kind"])
        row["ts"] = str(row["ts"])
        row["ok"] = bool(row.get("ok"))
        row["context"] = str(row.get("context") or "")
        row["detail"] = str(row.get("detail") or "")[:300]
        history.append(row)
    normalized["history"] = history[-HISTORY_CAP:]
    if isinstance(data.get("last_observation"), dict):
        normalized["last_observation"] = data["last_observation"]
    normalized["idle_cycles"] = _int_value(data.get("idle_cycles"))
    return normalized


def _saved_tests(root: Path) -> dict[str, Any]:
    path = root / AGENT_DIR / LAST_TESTS_NAME
    empty = {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "skipped": 0,
        "command": "no saved test result",
    }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    if not isinstance(payload, dict):
        return empty
    return {
        "total": int(payload.get("total", 0) or 0),
        "passed": int(payload.get("passed", 0) or 0),
        "failed": int(payload.get("failed", 0) or 0),
        "skipped": int(payload.get("skipped", 0) or 0),
        "command": str(payload.get("command") or "no saved test result"),
    }


def _ci_signal(root: Path, options: dict[str, Any]) -> dict[str, Any]:
    workflow_dir = root / ".github" / "workflows"
    workflows = (
        sorted(
            path.name
            for path in workflow_dir.iterdir()
            if path.is_file() and path.suffix in {".yml", ".yaml"}
        )
        if workflow_dir.is_dir()
        else []
    )
    base: dict[str, Any] = {"state": "unknown", "workflows": workflows}
    if not workflows:
        base["detail"] = "no workflow files"
        return base
    disabled = options.get("ci") is False or os.getenv("EZUR_REPO_AGENT_CI", "").strip().lower() in {
        "0",
        "off",
        "false",
    }
    if disabled:
        base["detail"] = "CI check skipped"
        return base
    gh = shutil.which("gh")
    if not gh:
        base["detail"] = "gh is not installed"
        return base
    rc, out, err = _run(
        [
            gh,
            "run",
            "list",
            "--limit",
            "1",
            "--json",
            "workflowName,status,conclusion,headBranch,createdAt,url",
        ],
        root,
        timeout=8,
    )
    if rc != 0:
        base["detail"] = (_output_line(rc, out, err) or "gh failed")[:300]
        return base
    try:
        runs = json.loads(out)
    except ValueError:
        base["detail"] = "gh returned no JSON"
        return base
    if not isinstance(runs, list) or not runs or not isinstance(runs[0], dict):
        base["detail"] = "no workflow runs"
        return base
    run = runs[0]
    state = str(run.get("conclusion") or run.get("status") or "unknown")
    base.update(
        {
            "state": state,
            "status": run.get("status"),
            "conclusion": run.get("conclusion"),
            "workflow": run.get("workflowName"),
            "branch": run.get("headBranch"),
            "created_at": run.get("createdAt"),
            "url": run.get("url"),
        }
    )
    return base


def _deps_signal(root: Path) -> dict[str, Any]:
    pinned = 0
    requirements = root / "requirements.txt"
    if requirements.is_file():
        for line in requirements.read_text(encoding="utf-8", errors="replace").splitlines():
            if re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*(\[[^\]]+\])?==", line.strip()):
                pinned += 1

    missing: list[str] = []
    outdated: list[str] = []
    specs: list[str] = []
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        try:
            payload = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            specs = [str(item) for item in (payload.get("project") or {}).get("dependencies") or []]
        except (OSError, ValueError):
            specs = []
    for spec in specs:
        match = re.match(
            r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?\s*(?:>=\s*([0-9][0-9A-Za-z._-]*))?",
            spec,
        )
        if not match:
            continue
        name = match.group(1)
        minimum = match.group(2)
        module = name.replace("-", "_")
        installed: str | None = None
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed = None
        if installed is None and importlib.util.find_spec(module) is None:
            missing.append(name)
            continue
        if installed and minimum and _version_tuple(installed) < _version_tuple(minimum):
            outdated.append(name)

    frontend_deps: list[str] = []
    frontend_pinned = 0
    package = root / "frontend" / "package.json"
    if package.is_file():
        try:
            payload = json.loads(package.read_text(encoding="utf-8"))
            deps = payload.get("dependencies") if isinstance(payload.get("dependencies"), dict) else {}
            frontend_deps = sorted(deps.keys())
            frontend_pinned = sum(1 for value in deps.values() if str(value)[:1].isdigit())
        except (OSError, ValueError):
            pass

    return {
        "manifest": "requirements.txt + pyproject.toml + frontend/package.json",
        "pinned": pinned,
        "missing": len(missing),
        "outdated": len(outdated),
        "missing_names": missing,
        "outdated_names": outdated,
        "frontend": {
            "deps": len(frontend_deps),
            "pinned": frontend_pinned,
            "node_modules": (root / "frontend" / "node_modules").is_dir(),
        },
    }


def _errors(observation: dict[str, Any], memory: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for check in observation.get("checks") or []:
        if not check.get("ok"):
            found.append(f"{check.get('name')}: {check.get('detail')}"[:240])
    tests = observation.get("tests") or {}
    if int(tests.get("failed") or 0) > 0:
        found.append(f"tests: {tests.get('failed')} failed out of {tests.get('total', 0)}")
    for item in reversed(memory.get("history") or []):
        if isinstance(item, dict) and item.get("ok") is False:
            found.append(f"{item.get('kind')}: {item.get('detail')}"[:240])
        if len(found) >= 10:
            break
    seen: set[str] = set()
    unique: list[str] = []
    for error in found:
        if error in seen:
            continue
        seen.add(error)
        unique.append(error)
        if len(unique) >= 10:
            break
    return unique


CHECK_COMMANDS: list[tuple[str, str, int]] = [
    ("docs_index", "scripts/check_docs_index.py", 60),
    ("docs_placeholders", "scripts/check_docs_placeholders.py", 60),
    ("readme_truth", "tools/check_readme_truth.py", 120),
    ("english", "tools/check_english.py", 60),
    ("workflow_hygiene", "tools/check_workflow_hygiene.py", 60),
]


def _timed(func: Any, *args: Any) -> dict[str, Any]:
    started = time.perf_counter()
    result = func(*args)
    if isinstance(result, dict):
        result = dict(result)
        result["ms"] = int((time.perf_counter() - started) * 1000)
    return result


def _timed_spots(root: Path) -> tuple[list[dict[str, Any]], int]:
    started = time.perf_counter()
    spots = version_spots(root)
    return spots, int((time.perf_counter() - started) * 1000)


def observe(root: str | Path | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Read the real repo signals: version, tests, checks, CI, errors, deps and git.

    The checks, the CI, deps and git probes and the local manifest, memory,
    gitignore, link, frontend copy, requirements, installer, setup script, API
    reference, frontend lock, action pin, ruff lint, workflow reference and
    commit attribution scans run together in a small thread pool, so one slow
    script does not wait for the others. Each check carries its ``ms`` and the
    observation carries a ``summary`` with the check counts, the failed check
    names and the slowest check.
    """
    root_path = _root(root)
    options = dict(options or {})
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=24) as pool:
        spots_future = pool.submit(_timed_spots, root_path)
        manifests_future = pool.submit(_timed, _check_manifests, root_path)
        memory_future = pool.submit(_timed, _memory_health, root_path)
        gitignore_future = pool.submit(_timed, _check_gitignore, root_path)
        docs_links_future = pool.submit(_timed, _check_docs_links, root_path)
        frontend_future = pool.submit(_timed, _check_frontend_english, root_path)
        requirements_future = pool.submit(_timed, _check_requirements_sync, root_path)
        installer_future = pool.submit(_timed, _check_installer_files, root_path)
        installer_script_future = pool.submit(_timed, _check_installer_script, root_path)
        api_docs_future = pool.submit(_timed, _check_api_docs, root_path)
        frontend_lock_future = pool.submit(_timed, _check_frontend_lock, root_path)
        action_pins_future = pool.submit(_timed, _check_action_pins, root_path)
        ruff_future = pool.submit(_timed, _check_ruff, root_path)
        workflow_refs_future = pool.submit(_timed, _check_workflow_refs, root_path)
        attribution_future = pool.submit(_timed, _check_attribution, root_path)
        oos_validation_future = pool.submit(_timed, _check_oos_validation, root_path)
        nested_walk_forward_future = pool.submit(_timed, _check_nested_walk_forward, root_path)
        strategy_audit_future = pool.submit(_timed, _check_strategy_audit, root_path)
        ci_future = pool.submit(_ci_signal, root_path, options)
        deps_future = pool.submit(_deps_signal, root_path)
        git_future = pool.submit(_git_signal, root_path)
        check_futures = [
            (name, pool.submit(_timed, _check_command, name, script, root_path, timeout))
            for name, script, timeout in CHECK_COMMANDS
        ]
        spots, version_ms = spots_future.result()
        version_ok, version_detail = _version_detail(spots)
        checks: list[dict[str, Any]] = [
            {
                "name": "version_consistency",
                "ok": version_ok,
                "detail": version_detail,
                "ms": version_ms,
            }
        ]
        checks.extend(future.result() for _name, future in check_futures)
        checks.append(manifests_future.result())
        checks.append(gitignore_future.result())
        checks.append(docs_links_future.result())
        checks.append(memory_future.result())
        checks.append(frontend_future.result())
        checks.append(requirements_future.result())
        checks.append(installer_future.result())
        checks.append(installer_script_future.result())
        checks.append(api_docs_future.result())
        checks.append(frontend_lock_future.result())
        checks.append(action_pins_future.result())
        checks.append(ruff_future.result())
        checks.append(workflow_refs_future.result())
        checks.append(attribution_future.result())
        checks.append(oos_validation_future.result())
        checks.append(nested_walk_forward_future.result())
        checks.append(strategy_audit_future.result())
        ci = ci_future.result()
        deps = deps_future.result()
        git = git_future.result()

    version = spots[0]["expected"] if spots else _read_version(root_path)
    memory = load_memory(root_path)
    failed = [str(check.get("name")) for check in checks if not check.get("ok")]
    slowest = max(checks, key=lambda check: int(check.get("ms", 0) or 0)) if checks else {}
    observation: dict[str, Any] = {
        "version": version,
        "tests": _saved_tests(root_path),
        "checks": checks,
        "summary": {
            "checks_ok": len(checks) - len(failed),
            "checks_total": len(checks),
            "failed": failed,
            "slowest_check": slowest.get("name"),
            "slowest_ms": int(slowest.get("ms", 0) or 0),
        },
        "ci": ci,
        "errors": [],
        "deps": deps,
        "git": git,
        "timestamp": _now_iso(),
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "root": str(root_path),
    }
    observation["errors"] = _errors(observation, memory)
    return observation


# --------------------------------------------------------------------------- #
# decide: rules and scores
# --------------------------------------------------------------------------- #


def _expected_for(kind: str, observation: dict[str, Any]) -> str:
    version = str(observation.get("version") or "the current version")
    if kind == "fix_version_consistency":
        return f"Every version spot matches {version} and CHANGELOG has a {version} section."
    if kind == "fix_readme_truth":
        return "tools/check_readme_truth.py passes."
    if kind == "fix_docs_index":
        return "scripts/check_docs_index.py passes."
    if kind == "fix_docs_placeholders":
        return "scripts/check_docs_placeholders.py passes."
    if kind == "refresh_manifests":
        return "Every data manifest matches its CSV and the OKX dataset manifest is fresh."
    if kind == "repair_memory":
        return "The agent memory file is valid, capped and consistent."
    if kind == "fix_gitignore":
        return "The .gitignore rules pass."
    if kind == "fix_docs_links":
        return "Every relative Markdown link points to a real file."
    if kind == "fix_workflow_hygiene":
        return "tools/check_workflow_hygiene.py passes."
    if kind in {"fix_installer_files", "verify_installer_files"}:
        return "Every literal file the installer spec bundles exists in the checkout."
    if kind in {"fix_installer_script", "verify_installer_script"}:
        return "Every literal file path installer/ezur.iss names exists in the checkout."
    if kind == "verify_frontend_lock":
        return "package.json and package-lock.json list the same dependencies with the same specs."
    if kind == "verify_action_pins":
        return "Every workflow uses: line is pinned to a commit with a release label or points to a local action that exists."
    if kind in {"fix_ruff", "verify_ruff"}:
        return "ruff check passes on server, tests, research_engine, installer, run.py and scripts."
    if kind in {"fix_workflow_refs", "verify_workflow_refs"}:
        return "Every repo file and module a workflow calls exists in the checkout."
    if kind in {"flag_attribution", "verify_attribution"}:
        return "The newest commit author and committer are ezurinho with no AI attribution line."
    if kind in {"flag_oos_validation", "verify_oos_validation"}:
        return "The saved walk-forward result is complete, has no look-ahead and its verdicts follow the rule."
    if kind in {"flag_nested_walk_forward", "verify_nested_walk_forward"}:
        return "The saved nested walk-forward chose its base params on train only, has no look-ahead and its verdicts follow the rule."
    if kind in {"flag_strategy_audit", "verify_strategy_audit"}:
        return "The shipped strategy passes the look-ahead, state and recursive audit and the canaries are caught."
    return "The check passes."


def _candidate(
    kind: str,
    context: str,
    title: str,
    reason: str,
    base: float,
    expected: str,
    memory: dict[str, Any],
) -> dict[str, Any]:
    rate = effective_rate(kind, context, memory)
    row = (memory.get("stats") or {}).get(kind) or {}
    tries = int(row.get("tries", 0) or 0) if isinstance(row, dict) else 0
    return {
        "id": f"{kind}:{context}",
        "kind": kind,
        "context": context,
        "title": title,
        "reason": reason,
        "base": base,
        "score": base * (0.25 + 0.75 * rate),
        "rate": rate,
        "confidence": kind_confidence(tries),
        "expected": expected,
    }


def decide(
    observation: dict[str, Any],
    memory: dict[str, Any] | None = None,
    root: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Turn failing checks into ranked candidates using the learned rates."""
    if memory is None:
        memory = load_memory(root or observation.get("root"))
    candidates: list[dict[str, Any]] = []
    failed_names: set[str] = set()
    passed_names: set[str] = set()
    for check in observation.get("checks") or []:
        name = str(check.get("name") or "")
        if check.get("ok"):
            passed_names.add(name)
            continue
        rule = CHECK_RULES.get(name)
        if rule is None:
            continue
        failed_names.add(name)
        kind = rule["kind"]
        candidates.append(
            _candidate(
                kind,
                rule["context"],
                rule["title"],
                f"{rule['reason']} ({str(check.get('detail') or '')[:220]})",
                float(rule["base"]),
                _expected_for(kind, observation),
                memory,
            )
        )

    for fallback in FALLBACK_CANDIDATES:
        check_name = fallback["check"]
        if check_name in failed_names or check_name not in passed_names:
            continue
        candidate = _candidate(
            fallback["kind"],
            fallback["context"],
            fallback["title"],
            fallback["reason"],
            float(fallback["base"]),
            fallback["expected"],
            memory,
        )
        candidate["verify"] = True
        candidates.append(candidate)

    candidates.sort(
        key=lambda item: (-item["score"], -item["base"], item["kind"], item["context"])
    )
    return candidates


# --------------------------------------------------------------------------- #
# act: safe and idempotent fixes
# --------------------------------------------------------------------------- #


def _sync_readme_versions(readme: str, version: str) -> str:
    updated = re.sub(r"ezur-setup-\d+\.\d+\.\d+\.exe", f"ezur-setup-{version}.exe", readme)
    updated = re.sub(r"ezur--setup--\d+\.\d+\.\d+\.exe", f"ezur--setup--{version}.exe", updated)
    updated = re.sub(r"^Release \d+\.\d+\.\d+", f"Release {version}", updated, flags=re.MULTILINE)
    return updated


def _act_fix_version_consistency(root: Path, dry_run: bool) -> dict[str, Any]:
    spots = version_spots(root)
    expected = spots[0]["expected"] if spots else ""
    if not expected:
        return {"ok": False, "changed": [], "detail": "server/__init__.py has no __version__"}
    bad = {spot["name"] for spot in spots if not spot["ok"]}
    if not bad:
        return {
            "ok": True,
            "changed": [],
            "detail": f"all {len(spots)} version spots already match {expected}",
        }
    blocked = sorted(name for name in bad if name in {"CHANGELOG.md", "README.md badge", "README.md release line", "README.md assets"})
    unfixable = [name for name in blocked if name == "CHANGELOG.md" or name in {"README.md badge", "README.md release line"}]
    if unfixable:
        return {
            "ok": False,
            "changed": [],
            "detail": f"cannot sync {', '.join(unfixable)}: write the README release line, badge and CHANGELOG {expected} section first",
        }
    reference = root / API_REFERENCE
    api_text = reference.read_text(encoding="utf-8") if reference.is_file() else ""
    if "docs/API.md" in bad and not API_VERSION_HEADING.search(api_text):
        return {
            "ok": False,
            "changed": [],
            "detail": f"cannot sync docs/API.md: add the '## Repo agent ({expected})' heading first",
        }

    changes: dict[Path, str] = {}

    pyproject = root / "pyproject.toml"
    if "pyproject.toml" in bad and pyproject.is_file():
        text = pyproject.read_text(encoding="utf-8")
        updated = re.sub(r'(?m)^(version\s*=\s*")[^"]+(")', rf"\g<1>{expected}\g<2>", text, count=1)
        if updated != text:
            changes[pyproject] = updated

    package = root / "frontend" / "package.json"
    if "frontend/package.json" in bad and package.is_file():
        text = package.read_text(encoding="utf-8")
        updated = re.sub(r'("version"\s*:\s*")[^"]+(")', rf"\g<1>{expected}\g<2>", text, count=1)
        if updated != text:
            changes[package] = updated

    lock = root / "frontend" / "package-lock.json"
    if ("frontend/package-lock.json" in bad or "frontend/package-lock.json#packages-root" in bad) and lock.is_file():
        try:
            payload = json.loads(lock.read_text(encoding="utf-8"))
        except ValueError:
            payload = None
        if isinstance(payload, dict):
            payload["version"] = expected
            packages = payload.get("packages")
            if not isinstance(packages, dict):
                packages = {}
                payload["packages"] = packages
            root_package = packages.get("")
            if not isinstance(root_package, dict):
                root_package = {}
                packages[""] = root_package
            root_package["version"] = expected
            updated = json.dumps(payload, indent=2) + "\n"
            if updated != lock.read_text(encoding="utf-8"):
                changes[lock] = updated

    installer = root / "installer" / "ezur.iss"
    if "installer/ezur.iss" in bad and installer.is_file():
        text = installer.read_text(encoding="utf-8")
        updated = re.sub(r'(^#define AppVersion ")[^"]+(")', rf"\g<1>{expected}\g<2>", text, count=1, flags=re.MULTILINE)
        if updated != text:
            changes[installer] = updated

    readme = root / "README.md"
    if bad & {"README.md assets"} and readme.is_file():
        text = readme.read_text(encoding="utf-8")
        updated = _sync_readme_versions(text, expected)
        if updated != text:
            changes[readme] = updated

    if "docs/API.md" in bad and reference.is_file():
        updated = API_VERSION_HEADING.sub(f"## Repo agent ({expected})", api_text, count=1)
        if updated != api_text:
            changes[reference] = updated

    changed = [path.relative_to(root).as_posix() for path in changes]
    if dry_run:
        detail = (
            f"dry run: would update {len(changed)} version files to {expected}"
            if changed
            else f"dry run: nothing to update; version spots still disagree with {expected}"
        )
        return {"ok": True, "changed": changed, "detail": detail}
    for path, text in changes.items():
        _write_text(path, text)
    ok, detail = _version_detail(version_spots(root))
    if ok:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"updated {len(changed)} version files to {expected}" if changed else detail,
        }
    return {"ok": False, "changed": changed, "detail": f"version spots still disagree: {detail}"}


def _first_heading(path: Path) -> str:
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("#"):
                return line.lstrip("#").strip()
    except OSError:
        return ""
    return ""


def _expected_doc_lines(docs: Path) -> list[str]:
    lines: list[str] = []
    index_name = "README.md"
    paths = [path for path in sorted(docs.glob("*.md")) if path.name != index_name]
    paths += sorted(docs.glob("research/*.md")) + sorted(docs.glob("plans/*.md"))
    for path in paths:
        heading = _first_heading(path)
        target = path.relative_to(docs).as_posix()
        line = f"- [{path.name}]({target})"
        lines.append(line + (f" - {heading}" if heading else ""))
    return lines


def _docs_index_problems(text: str, docs: Path) -> list[str]:
    missing = [line for line in _expected_doc_lines(docs) if line not in text]
    links = re.findall(r"^\- \[([^\]]+)\]\(([^)]+)\)", text, re.MULTILINE)
    dead = [name for name, target in links if not (docs / target).exists()]
    seen: set[str] = set()
    duplicates: list[str] = []
    for _name, target in links:
        if target in seen and target not in duplicates:
            duplicates.append(target)
        seen.add(target)
    problems: list[str] = []
    for line in missing:
        problems.append(f"missing: {line}")
    for name in dead:
        problems.append(f"dead link: {name}")
    for target in sorted(duplicates):
        problems.append(f"listed twice: {target}")
    return problems


def _act_fix_docs_index(root: Path, dry_run: bool) -> dict[str, Any]:
    docs = root / "docs"
    index = docs / "README.md"
    if not index.is_file():
        return {"ok": False, "changed": [], "detail": "docs/README.md not found"}
    current = index.read_text(encoding="utf-8")
    problems = _docs_index_problems(current, docs)
    if not problems:
        return {"ok": True, "changed": [], "detail": "docs index already current"}

    expected = _expected_doc_lines(docs)
    expected_by_target: dict[str, str] = {}
    for line in expected:
        target = line.split("](", 1)[1].split(")", 1)[0]
        expected_by_target[target] = line
    lines = current.splitlines()
    link_re = re.compile(r"^\- \[([^\]]+)\]\(([^)]+)\)")
    seen: set[str] = set()
    kept: list[str] = []
    removed: list[str] = []
    for line in lines:
        match = link_re.match(line)
        if match:
            target = match.group(2)
            if not (docs / target).exists() or target in seen:
                removed.append(target)
                continue
            seen.add(target)
            wanted = expected_by_target.get(target)
            if wanted is not None and line != wanted:
                kept.append(wanted)
                continue
        kept.append(line)

    missing = [line for line in expected if line not in kept]
    top_missing = [line for line in missing if "](" in line and "/" not in line.split("](", 1)[1].split(")", 1)[0]]
    research_missing = [line for line in missing if line.split("](", 1)[1].startswith("research/")]
    plan_missing = [line for line in missing if line.split("](", 1)[1].startswith("plans/")]
    other_missing = [line for line in missing if line not in top_missing + research_missing + plan_missing]

    def insert_before_section(target_lines: list[str], heading: str, extra: list[str]) -> list[str]:
        if not extra:
            return target_lines
        position = None
        for index_line, line in enumerate(target_lines):
            if line.strip().lower() == heading.lower():
                position = index_line
                break
        if position is None:
            return target_lines + extra
        while position > 0 and not target_lines[position - 1].strip():
            position -= 1
        return target_lines[:position] + extra + target_lines[position:]

    updated_lines = list(kept)
    updated_lines = insert_before_section(updated_lines, "## Research notes", top_missing + other_missing)
    updated_lines = insert_before_section(updated_lines, "## Plans", research_missing)
    if plan_missing:
        while updated_lines and not updated_lines[-1].strip():
            updated_lines.pop()
        updated_lines += plan_missing
    updated = "\n".join(updated_lines).rstrip("\n") + "\n"

    changed = [index.relative_to(root).as_posix()] if updated != current else []
    if dry_run:
        remaining = _docs_index_problems(updated, docs)
        detail = (
            f"dry run: would add {len(missing)} and remove {len(removed)} docs index lines"
            if updated != current
            else "dry run: docs index unchanged"
        )
        if remaining:
            detail += f"; {len(remaining)} problem(s) would remain"
        return {"ok": not remaining, "changed": changed, "detail": detail}
    if updated != current:
        _write_text(index, updated)
    remaining = _docs_index_problems(index.read_text(encoding="utf-8"), docs)
    if remaining:
        return {"ok": False, "changed": changed, "detail": "; ".join(remaining[:3])[:500]}
    return {
        "ok": True,
        "changed": changed,
        "detail": f"docs index fixed: {len(missing)} added, {len(removed)} removed",
    }


def _strip_code(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.sub(r"`[^`\n]*`", "", text)


def _local_link_target(raw: str) -> str:
    cleaned = raw.strip().strip("<>")
    if not cleaned or cleaned.startswith(("#", "/", "http://", "https://", "mailto:", "data:", "ftp://")):
        return ""
    return cleaned.split("#", 1)[0].strip()


def _markdown_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for name in ("README.md", "CHANGELOG.md"):
        path = root / name
        if path.is_file():
            files.append(path)
    docs = root / "docs"
    if docs.is_dir():
        files.extend(sorted(docs.rglob("*.md")))
    return files


def _docs_link_state(root: Path) -> dict[str, Any]:
    """Check every relative Markdown link in README.md, CHANGELOG.md and docs.

    A broken link that matches exactly one file by name in docs/ or the repo
    root is a moved file and gets a repair target; anything else is reported
    as broken.
    """
    index: dict[str, list[Path]] = {}
    docs = root / "docs"
    if docs.is_dir():
        for candidate in docs.rglob("*"):
            if candidate.is_file():
                index.setdefault(candidate.name, []).append(candidate)
    for candidate in root.iterdir():
        if candidate.is_file():
            index.setdefault(candidate.name, []).append(candidate)
    files = _markdown_files(root)
    links = 0
    broken: list[tuple[Path, str]] = []
    fixes: dict[Path, list[tuple[str, str]]] = {}
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for match in MARKDOWN_LINK.finditer(_strip_code(text)):
            raw = match.group(1)
            target = _local_link_target(raw)
            if not target:
                continue
            links += 1
            if (path.parent / target).exists():
                continue
            matches = index.get(Path(target).name, [])
            if len(matches) == 1:
                base, sep, anchor = raw.partition("#")
                relative = os.path.relpath(matches[0], path.parent).replace("\\", "/")
                fixes.setdefault(path, []).append((raw, relative + (sep + anchor if sep else "")))
            else:
                broken.append((path, raw))
    return {"files": files, "links": links, "broken": broken, "fixes": fixes}


def _check_docs_links(root: Path) -> dict[str, Any]:
    state = _docs_link_state(root)
    if not state["broken"] and not state["fixes"]:
        return {
            "name": "docs_links",
            "ok": True,
            "detail": f"{state['links']} relative links point to real files",
        }
    problems = [
        f"{path.relative_to(root).as_posix()} -> {raw}"
        for path, raw in state["broken"]
    ]
    problems += [
        f"{path.relative_to(root).as_posix()} -> {raw} (moved?)"
        for path, pairs in state["fixes"].items()
        for raw, _new in pairs
    ]
    return {
        "name": "docs_links",
        "ok": False,
        "detail": f"{len(problems)} broken relative links: " + "; ".join(problems[:5])[:600],
    }


def _act_fix_docs_links(root: Path, dry_run: bool) -> dict[str, Any]:
    state = _docs_link_state(root)
    if not state["broken"] and not state["fixes"]:
        return {
            "ok": True,
            "changed": [],
            "detail": f"{state['links']} relative links already point to real files",
        }
    if state["broken"]:
        first_path, first_raw = state["broken"][0]
        detail = (
            f"cannot fix {len(state['broken'])} broken link(s): "
            f"{first_path.relative_to(root).as_posix()} -> {first_raw}"
        )
        return {"ok": False, "changed": [], "detail": detail[:400]}
    changes: dict[Path, str] = {}
    count = 0
    for path, pairs in state["fixes"].items():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        updated = text
        for raw, new_raw in pairs:
            old = f"]({raw})"
            if old in updated:
                updated = updated.replace(old, f"]({new_raw})")
                count += 1
        if updated != text:
            changes[path] = updated
    changed = [path.relative_to(root).as_posix() for path in changes]
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would fix {count} moved link(s) in {len(changed)} file(s)",
        }
    for path, text in changes.items():
        _write_text(path, text)
    state = _docs_link_state(root)
    if state["broken"] or state["fixes"]:
        return {
            "ok": False,
            "changed": changed,
            "detail": f"links still broken after the fix: {len(state['broken']) + len(state['fixes'])}",
        }
    return {
        "ok": True,
        "changed": changed,
        "detail": f"fixed {count} moved link(s) in {len(changed)} file(s)",
    }


def _tracked_text_files(root: Path) -> list[Path]:
    tracked = _tracked_files(root)
    if tracked:
        paths = [Path(item) for item in tracked]
    else:
        paths = [path.relative_to(root) for path in root.rglob("*") if path.is_file()]
    files: list[Path] = []
    for relative in paths:
        posix = relative.as_posix()
        if relative.suffix.lower() not in PLACEHOLDER_SUFFIXES:
            continue
        if posix.startswith(PLACEHOLDER_SKIP_PREFIXES) or posix == PLACEHOLDER_SELF:
            continue
        files.append(root / relative)
    return files


def _act_fix_docs_placeholders(root: Path, dry_run: bool) -> dict[str, Any]:
    files = _tracked_text_files(root)
    changes: dict[Path, str] = {}
    unsafe: list[str] = []
    hits = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        updated = text
        for token, replacement in PLACEHOLDER_SAFE.items():
            count = updated.count(token)
            if count:
                hits += count
                updated = updated.replace(token, replacement)
        for token in PLACEHOLDER_TOKENS:
            if token in PLACEHOLDER_SAFE:
                continue
            if token in updated:
                unsafe.append(f"{path.relative_to(root).as_posix()}: {token}")
        if updated != text:
            changes[path] = updated
    if unsafe:
        return {
            "ok": False,
            "changed": [],
            "detail": f"no safe automatic replacement for {unsafe[0]}",
        }
    changed = [path.relative_to(root).as_posix() for path in changes]
    if not changes:
        return {"ok": True, "changed": [], "detail": "no doc placeholders found"}
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would replace {hits} placeholder tokens in {len(changed)} files",
        }
    for path, text in changes.items():
        _write_text(path, text)
    rc, out, err = _run([sys.executable, "scripts/check_docs_placeholders.py"], root, timeout=40)
    if rc == 0:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"replaced {hits} placeholder tokens in {len(changed)} files",
        }
    return {"ok": False, "changed": changed, "detail": _output_line(rc, out, err)}


def _act_fix_readme_truth(root: Path, dry_run: bool) -> dict[str, Any]:
    script = root / "tools" / "check_readme_truth.py"
    if not script.is_file():
        return {"ok": False, "changed": [], "detail": "tools/check_readme_truth.py not found"}
    rc, out, err = _run([sys.executable, "tools/check_readme_truth.py"], root, timeout=120)
    if rc == 0:
        return {"ok": True, "changed": [], "detail": "README truth already passes"}
    output = "\n".join(part for part in (out, err) if part)
    version_problem = "README versions differ" in output or "README names no version" in output
    if not version_problem:
        return {"ok": False, "changed": [], "detail": _output_line(rc, out, err)}
    version = _read_version(root)
    readme = root / "README.md"
    if not version or not readme.is_file():
        return {"ok": False, "changed": [], "detail": "README.md or server/__init__.py is missing"}
    current = readme.read_text(encoding="utf-8")
    updated = _sync_readme_versions(current, version)
    changed = [readme.relative_to(root).as_posix()] if updated != current else []
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would sync README versions to {version}" if changed else "dry run: README unchanged",
        }
    if updated != current:
        _write_text(readme, updated)
    rc, out, err = _run([sys.executable, "tools/check_readme_truth.py"], root, timeout=120)
    if rc == 0:
        return {"ok": True, "changed": changed, "detail": f"README versions synced to {version}"}
    return {"ok": False, "changed": changed, "detail": _output_line(rc, out, err)}


def _act_refresh_manifests(root: Path, dry_run: bool) -> dict[str, Any]:
    changes: dict[Path, str] = {}
    keys: list[str] = []
    cache: dict[str, tuple[str, int, int]] = {}
    manifests = (
        sorted((root / "data").rglob("*.csv.manifest.json"))
        if (root / "data").is_dir()
        else []
    )
    for path in manifests:
        rel = path.relative_to(root).as_posix()
        data_path = path.with_name(path.name[: -len(".manifest.json")])
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(manifest, dict) or not data_path.is_file():
            continue
        digest, size, rows = _file_fingerprint(data_path, cache)
        updated = dict(manifest)
        touched: list[str] = []
        if updated.get("sha256") != digest:
            updated["sha256"] = digest
            touched.append("sha256")
        if "bytes" in updated and updated.get("bytes") != size:
            updated["bytes"] = size
            touched.append("bytes")
        if "rows" in updated and updated.get("rows") != rows:
            updated["rows"] = rows
            touched.append("rows")
        if touched:
            changes[path] = json.dumps(updated, indent=2, sort_keys=True) + "\n"
            keys.append(f"{rel} ({', '.join(touched)})")

    okx_manifest = root / "docs" / "research" / "okx-datasets-manifest.json"
    if okx_manifest.is_file():
        try:
            payload = json.loads(okx_manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            payload = None
        if isinstance(payload, dict) and isinstance(payload.get("datasets"), list):
            touched_any = False
            updated_payload = json.loads(json.dumps(payload))
            for entry in updated_payload["datasets"]:
                if not isinstance(entry, dict) or not entry.get("path"):
                    continue
                data_path = root / str(entry["path"])
                if not data_path.is_file():
                    continue
                digest, size, rows = _file_fingerprint(data_path, cache)
                touched: list[str] = []
                if entry.get("sha256") != digest:
                    entry["sha256"] = digest
                    touched.append("sha256")
                if "bytes" in entry and entry.get("bytes") != size:
                    entry["bytes"] = size
                    touched.append("bytes")
                if "rows" in entry and entry.get("rows") != rows:
                    entry["rows"] = rows
                    touched.append("rows")
                if touched:
                    touched_any = True
                    keys.append(f"docs/research/okx-datasets-manifest.json [{entry['path']}] ({', '.join(touched)})")
            if touched_any:
                changes[okx_manifest] = json.dumps(updated_payload, indent=2, sort_keys=True) + "\n"

    changed = [path.relative_to(root).as_posix() for path in changes]
    state = _manifest_state(root)
    if not changes:
        if state["problems"]:
            return {
                "ok": False,
                "changed": [],
                "detail": "manifests could not be refreshed: " + "; ".join(state["problems"][:3])[:400],
            }
        return {
            "ok": True,
            "changed": [],
            "detail": f"{state['manifests']} data manifests and {state['datasets']} dataset entries match",
        }
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would refresh {len(changed)} manifests: " + "; ".join(keys[:5])[:400],
        }
    for path, text in changes.items():
        _write_text(path, text)
    state = _manifest_state(root)
    if state["problems"]:
        return {
            "ok": False,
            "changed": changed,
            "detail": "manifests still stale: " + "; ".join(state["problems"][:3])[:400],
        }
    return {
        "ok": True,
        "changed": changed,
        "detail": f"refreshed {len(changed)} manifests: " + "; ".join(keys[:5])[:400],
    }


def _act_fix_gitignore(root: Path, dry_run: bool) -> dict[str, Any]:
    tracked = _tracked_generated(root)
    if tracked:
        return {
            "ok": False,
            "changed": [],
            "detail": "tracked generated files need git rm --cached: " + ", ".join(tracked[:5]),
        }
    missing = _gitignore_missing(root)
    if not missing:
        return {"ok": True, "changed": [], "detail": ".gitignore already covers the generated paths"}
    path = root / ".gitignore"
    try:
        current = path.read_text(encoding="utf-8")
    except OSError:
        current = ""
    lines = current.rstrip("\n").splitlines() if current.strip() else []
    if lines:
        lines.append("")
    lines.append("# Repo agent: temp files, memory archives and local downloads.")
    lines.extend(missing)
    updated = "\n".join(lines) + "\n"
    if dry_run:
        return {
            "ok": True,
            "changed": [".gitignore"],
            "detail": f"dry run: would add {len(missing)} ignore patterns: " + ", ".join(missing),
        }
    _write_text(path, updated)
    remaining = _gitignore_missing(root)
    if remaining:
        return {
            "ok": False,
            "changed": [".gitignore"],
            "detail": "missing patterns remain: " + ", ".join(remaining),
        }
    return {
        "ok": True,
        "changed": [".gitignore"],
        "detail": f"added {len(missing)} ignore patterns to .gitignore: " + ", ".join(missing),
    }


def _workflow_fix_text(text: str) -> tuple[str, int, str]:
    """Add timeout-minutes and persist-credentials to one workflow file.

    Returns the new text, the number of lines added or fixed, and a problem
    when the missing part cannot be added safely.
    """
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.rstrip() == "jobs:"), None)
    if start is None:
        return text, 0, "no jobs block"
    heads = [
        (i, WORKFLOW_JOB.match(lines[i]).group("name"))
        for i in range(start + 1, len(lines))
        if WORKFLOW_JOB.match(lines[i])
    ]
    fixes = 0
    for k in range(len(heads) - 1, -1, -1):
        head, _name = heads[k]
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        block = lines[head:end]
        reusable_only = any(WORKFLOW_REUSABLE.match(line) for line in block) and not any(
            line.strip() == "steps:" for line in block
        )
        if reusable_only:
            continue
        if any(WORKFLOW_TIMEOUT.match(line) for line in block):
            continue
        timeout_index = next(
            (j for j in range(head + 1, end) if lines[j].strip().startswith("timeout-minutes:")),
            None,
        )
        if timeout_index is not None:
            lines[timeout_index] = "    timeout-minutes: 30"
        else:
            lines.insert(head + 1, "    timeout-minutes: 30")
        fixes += 1
    code_lines = [line for line in lines if not line.lstrip().startswith("#")]
    pushes = any(WORKFLOW_PUSH.search(line) for line in code_lines)
    if not pushes:
        i = 0
        while i < len(lines):
            match = WORKFLOW_CHECKOUT.match(lines[i])
            if not match or lines[i].lstrip().startswith("#"):
                i += 1
                continue
            indent = len(match.group(1))
            end = i + 1
            while end < len(lines):
                stripped = lines[end].strip()
                if stripped and (len(lines[end]) - len(lines[end].lstrip()) <= indent):
                    break
                end += 1
            with_index = next(
                (
                    j
                    for j in range(i + 1, end)
                    if lines[j].strip() == "with:"
                    and (len(lines[j]) - len(lines[j].lstrip())) > indent
                ),
                None,
            )
            if with_index is not None:
                with_indent = len(lines[with_index]) - len(lines[with_index].lstrip())
                cred_index = None
                for j in range(with_index + 1, end):
                    stripped = lines[j].strip()
                    if stripped and (len(lines[j]) - len(lines[j].lstrip())) <= with_indent:
                        break
                    if stripped.startswith("persist-credentials:"):
                        cred_index = j
                        break
                if cred_index is not None:
                    if lines[cred_index].strip() != "persist-credentials: false":
                        lines[cred_index] = " " * (with_indent + 2) + "persist-credentials: false"
                        fixes += 1
                else:
                    lines.insert(with_index + 1, " " * (with_indent + 2) + "persist-credentials: false")
                    fixes += 1
                    end += 1
            else:
                lines.insert(i + 1, " " * (indent + 2) + "with:")
                lines.insert(i + 2, " " * (indent + 4) + "persist-credentials: false")
                fixes += 2
                end += 2
            i = end
    updated = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    if WORKFLOW_PIN_GATE in updated:
        lint_ok = any(
            WORKFLOW_ACTIONLINT.search(line)
            for line in updated.splitlines()
            if not line.lstrip().startswith("#")
        )
        if not lint_ok:
            return updated, fixes, "missing pinned actionlint step"
    return updated, fixes, ""


def _act_fix_workflow_hygiene(root: Path, dry_run: bool) -> dict[str, Any]:
    script = root / "tools" / "check_workflow_hygiene.py"
    if not script.is_file():
        return {"ok": False, "changed": [], "detail": "tools/check_workflow_hygiene.py not found"}
    workflow_dir = root / ".github" / "workflows"
    paths = (
        sorted(list(workflow_dir.glob("*.yml")) + list(workflow_dir.glob("*.yaml")))
        if workflow_dir.is_dir()
        else []
    )
    if not paths:
        return {"ok": True, "changed": [], "detail": "no workflow files to fix"}
    changes: dict[Path, str] = {}
    fixes = 0
    problems: list[str] = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        updated, count, problem = _workflow_fix_text(text)
        if problem:
            problems.append(f"{path.relative_to(root).as_posix()}: {problem}")
            continue
        if updated != text:
            changes[path] = updated
            fixes += count
    if problems:
        return {
            "ok": False,
            "changed": [],
            "detail": "cannot fix workflow hygiene automatically: " + "; ".join(problems[:3])[:400],
        }
    changed = [path.relative_to(root).as_posix() for path in changes]
    if not changes:
        return {"ok": True, "changed": [], "detail": "workflow hygiene already passes"}
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would add or fix {fixes} workflow lines in {len(changed)} file(s)",
        }
    for path, text in changes.items():
        _write_text(path, text)
    rc, out, err = _run([sys.executable, "tools/check_workflow_hygiene.py"], root, timeout=40)
    if rc == 0:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"fixed workflow hygiene in {len(changed)} file(s)",
        }
    return {"ok": False, "changed": changed, "detail": _output_line(rc, out, err)}


def _act_repair_memory(root: Path, dry_run: bool) -> dict[str, Any]:
    path = root / AGENT_DIR / MEMORY_NAME
    temporary = path.with_name(path.name + ".tmp")
    problems = _memory_problems(root)
    if not problems:
        return {"ok": True, "changed": [], "detail": "agent memory already valid"}
    content_problems = [problem for problem in problems if ".tmp" not in problem]
    if not content_problems:
        if dry_run:
            return {
                "ok": True,
                "changed": [f"{AGENT_DIR}/{MEMORY_NAME}.tmp"],
                "detail": f"dry run: would remove the leftover temp file {AGENT_DIR}/{MEMORY_NAME}.tmp",
            }
        try:
            temporary.unlink()
        except OSError as error:
            return {"ok": False, "changed": [], "detail": f"could not remove temp file: {error}"[:400]}
        return {
            "ok": True,
            "changed": [f"{AGENT_DIR}/{MEMORY_NAME}.tmp"],
            "detail": f"removed the leftover temp file {AGENT_DIR}/{MEMORY_NAME}.tmp",
        }
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"ok": False, "changed": [], "detail": f"memory is unreadable; left alone ({error})"[:400]}
    if not isinstance(raw, dict):
        return {"ok": False, "changed": [], "detail": "memory is not a JSON object; left alone"}
    normalized = _normalize_memory(raw)
    text = json.dumps(normalized, indent=2, ensure_ascii=False) + "\n"
    try:
        current = path.read_text(encoding="utf-8")
    except OSError:
        current = ""
    changed: list[str] = []
    if text != current:
        changed.append(f"{AGENT_DIR}/{MEMORY_NAME}")
    if temporary.exists():
        changed.append(f"{AGENT_DIR}/{MEMORY_NAME}.tmp")
    if dry_run:
        return {
            "ok": True,
            "changed": changed,
            "detail": f"dry run: would repair {len(problems)} memory problem(s): {'; '.join(problems[:3])}"[:400],
        }
    if text != current:
        _write_text(path, text)
    if temporary.exists():
        try:
            temporary.unlink()
        except OSError:
            pass
    remaining = _memory_problems(root)
    if remaining:
        return {"ok": False, "changed": changed, "detail": "; ".join(remaining[:3])[:400]}
    return {
        "ok": True,
        "changed": changed,
        "detail": f"repaired agent memory: {'; '.join(problems[:3])}"[:400],
    }


def act(candidate: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Apply one action for real. Safe, idempotent and honest about failures."""
    options = dict(options or {})
    root = _root(options.get("root"))
    dry_run = bool(options.get("dryRun", options.get("dry_run", False)))
    kind = str(candidate.get("kind") or "")
    try:
        if kind == "fix_version_consistency":
            return _act_fix_version_consistency(root, dry_run)
        if kind == "fix_docs_index":
            return _act_fix_docs_index(root, dry_run)
        if kind == "fix_docs_placeholders":
            return _act_fix_docs_placeholders(root, dry_run)
        if kind == "fix_readme_truth":
            return _act_fix_readme_truth(root, dry_run)
        if kind == "refresh_manifests":
            return _act_refresh_manifests(root, dry_run)
        if kind == "fix_gitignore":
            return _act_fix_gitignore(root, dry_run)
        if kind == "fix_docs_links":
            return _act_fix_docs_links(root, dry_run)
        if kind == "fix_workflow_hygiene":
            return _act_fix_workflow_hygiene(root, dry_run)
        if kind == "fix_installer_files":
            return _act_fix_installer_files(root, dry_run)
        if kind == "fix_installer_script":
            return _act_fix_installer_script(root, dry_run)
        if kind == "verify_installer_script":
            return _act_verify_installer_script(root, dry_run)
        if kind == "verify_installer_files":
            return _act_verify_installer_files(root, dry_run)
        if kind == "verify_frontend_lock":
            return _act_verify_frontend_lock(root, dry_run)
        if kind == "verify_action_pins":
            return _act_verify_action_pins(root, dry_run)
        if kind == "fix_ruff":
            return _act_fix_ruff(root, dry_run)
        if kind == "verify_ruff":
            return _act_verify_ruff(root, dry_run)
        if kind == "fix_workflow_refs":
            return _act_fix_workflow_refs(root, dry_run)
        if kind == "verify_workflow_refs":
            return _act_verify_workflow_refs(root, dry_run)
        if kind == "flag_attribution":
            return _act_flag_attribution(root, dry_run)
        if kind == "verify_attribution":
            return _act_verify_attribution(root, dry_run)
        if kind == "flag_oos_validation":
            return _act_flag_oos_validation(root, dry_run)
        if kind == "verify_oos_validation":
            return _act_verify_oos_validation(root, dry_run)
        if kind == "flag_nested_walk_forward":
            return _act_flag_nested_walk_forward(root, dry_run)
        if kind == "verify_nested_walk_forward":
            return _act_verify_nested_walk_forward(root, dry_run)
        if kind == "flag_strategy_audit":
            return _act_flag_strategy_audit(root, dry_run)
        if kind == "verify_strategy_audit":
            return _act_verify_strategy_audit(root, dry_run)
        if kind == "repair_memory":
            return _act_repair_memory(root, dry_run)
    except Exception as error:  # noqa: BLE001 - an action failure is learned, never hidden
        return {"ok": False, "changed": [], "detail": f"{type(error).__name__}: {error}"[:400]}
    return {"ok": False, "changed": [], "detail": f"unknown action kind: {kind}"}


# --------------------------------------------------------------------------- #
# learn: memory of what worked and what failed
# --------------------------------------------------------------------------- #


def learn(
    candidate: dict[str, Any],
    result: dict[str, Any],
    root: str | Path | None = None,
    memory: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Save one outcome, move the learned rate and return the memory summary.

    The failure streak of the kind and of the kind+scope resets on success.
    At ``BLOCK_AFTER`` failures the scope is blocked for a cooldown; each
    extra failure doubles the cooldown up to one day. A success clears the
    block.
    """
    root_path = _root(root)
    if memory is None:
        memory = load_memory(root_path)
    now = _now_utc()
    timestamp = _iso(now)
    kind = str(candidate.get("kind") or "unknown")
    context = str(candidate.get("context") or "")
    ok = bool(result.get("ok")) if isinstance(result, dict) else False
    detail = str(result.get("detail") or "")[:300] if isinstance(result, dict) else ""
    title = str(candidate.get("title") or kind)
    score = float(candidate.get("score") or 0.0)

    stats = memory.setdefault("stats", {})
    row = stats.get(kind)
    if not isinstance(row, dict):
        row = {"wins": 0, "losses": 0, "tries": 0, "streak": 0, "win_streak": 0, "last": None}
        stats[kind] = row
    row["tries"] = int(row.get("tries", 0) or 0) + 1
    if ok:
        row["wins"] = int(row.get("wins", 0) or 0) + 1
        row["streak"] = 0
        row["win_streak"] = int(row.get("win_streak", 0) or 0) + 1
    else:
        row["losses"] = int(row.get("losses", 0) or 0) + 1
        row["streak"] = int(row.get("streak", 0) or 0) + 1
        row["win_streak"] = 0
    row["last"] = timestamp

    contexts = row.get("contexts")
    if not isinstance(contexts, dict):
        contexts = {}
        row["contexts"] = contexts
    ctx = contexts.get(context)
    if not isinstance(ctx, dict):
        ctx = {"wins": 0, "losses": 0, "tries": 0, "streak": 0, "win_streak": 0, "last": None}
        contexts[context] = ctx
    ctx["tries"] = int(ctx.get("tries", 0) or 0) + 1
    if ok:
        ctx["wins"] = int(ctx.get("wins", 0) or 0) + 1
        ctx["streak"] = 0
        ctx["win_streak"] = int(ctx.get("win_streak", 0) or 0) + 1
    else:
        ctx["losses"] = int(ctx.get("losses", 0) or 0) + 1
        ctx["streak"] = int(ctx.get("streak", 0) or 0) + 1
        ctx["win_streak"] = 0
    ctx["last"] = timestamp

    history = memory.setdefault("history", [])
    streak_since = timestamp
    if not ok:
        for item in reversed(history):
            if not isinstance(item, dict):
                continue
            if item.get("kind") != kind or item.get("context") != context:
                continue
            if item.get("ok"):
                break
            streak_since = str(item.get("ts") or timestamp)

    blocked = memory.setdefault("blocked", [])
    blocked = [item for item in blocked if isinstance(item, dict)]
    if ok:
        blocked = [
            item
            for item in blocked
            if not (item.get("kind") == kind and item.get("context") == context)
        ]
    else:
        failures = int(ctx.get("streak", 0) or 0)
        if failures >= BLOCK_AFTER:
            cooldown = min(
                COOLDOWN_MAX_MINUTES,
                COOLDOWN_MINUTES * (2 ** (failures - BLOCK_AFTER)),
            )
            until = _iso(now + timedelta(minutes=cooldown))
            existing = next(
                (
                    item
                    for item in blocked
                    if item.get("kind") == kind and item.get("context") == context
                ),
                None,
            )
            if existing is not None:
                existing["failures"] = failures
                existing["until"] = until
                existing["cooldown_minutes"] = cooldown
                existing.setdefault("since", streak_since)
            else:
                blocked.append(
                    {
                        "kind": kind,
                        "context": context,
                        "failures": failures,
                        "since": streak_since,
                        "until": until,
                        "cooldown_minutes": cooldown,
                    }
                )
    memory["blocked"] = blocked

    entry = {
        "ts": timestamp,
        "kind": kind,
        "context": context,
        "title": title,
        "score": score,
        "ok": ok,
        "detail": detail,
        "verify": bool(candidate.get("verify")),
    }
    if candidate.get("probe"):
        entry["probe"] = True
        if ok:
            entry["recovered"] = True
    if candidate.get("explore"):
        entry["explore"] = True
    history.append(entry)
    memory["history"] = history[-HISTORY_CAP:]
    memory["version"] = MEMORY_VERSION
    save_memory(memory, root_path)
    return _summary(memory)


# --------------------------------------------------------------------------- #
# run cycle
# --------------------------------------------------------------------------- #


def _compact_observation(observation: dict[str, Any]) -> dict[str, Any]:
    return {
        "version": observation.get("version"),
        "timestamp": observation.get("timestamp"),
        "duration_ms": observation.get("duration_ms"),
        "tests": observation.get("tests"),
        "checks": observation.get("checks"),
        "summary": observation.get("summary"),
        "ci": observation.get("ci"),
        "errors": observation.get("errors"),
        "deps": observation.get("deps"),
        "git": observation.get("git"),
    }


def _last_success_kind(memory: dict[str, Any]) -> str | None:
    history = memory.get("history") or []
    if not history or not isinstance(history[-1], dict):
        return None
    last = history[-1]
    if last.get("ok") and last.get("kind"):
        return str(last["kind"])
    return None


def _total_tries(memory: dict[str, Any]) -> int:
    total = 0
    for row in (memory.get("stats") or {}).values():
        if isinstance(row, dict):
            total += _int_value(row.get("tries"))
    return total


def _kind_tries(kind: str, memory: dict[str, Any]) -> int:
    row = (memory.get("stats") or {}).get(kind)
    return _int_value(row.get("tries")) if isinstance(row, dict) else 0


def _arm_tries(kind: str, context: str | None, memory: dict[str, Any]) -> int:
    row = (memory.get("stats") or {}).get(kind)
    if isinstance(row, dict) and context is not None:
        contexts = row.get("contexts")
        if isinstance(contexts, dict) and isinstance(contexts.get(context), dict):
            return _int_value(contexts[context].get("tries"))
    return _int_value(row.get("tries")) if isinstance(row, dict) else 0


def exploration_bonus(kind: str, memory: dict[str, Any], context: str | None = None) -> float:
    """UCB bonus for an under-tried arm (kind+scope); zero until something was tried."""
    total = _total_tries(memory)
    if total <= 0:
        return 0.0
    tries = _arm_tries(kind, context, memory)
    return EXPLORE_BONUS_WEIGHT * math.sqrt(math.log(1 + total) / (1 + tries))


def _kind_last_used(memory: dict[str, Any]) -> dict[str, int]:
    used: dict[str, int] = {}
    for index, item in enumerate(memory.get("history") or []):
        if isinstance(item, dict) and item.get("kind"):
            used[str(item["kind"])] = index
    return used


def _explore_alternative(
    available: list[dict[str, Any]], memory: dict[str, Any]
) -> list[dict[str, Any]]:
    """Rotate to the action that has waited longest after a successful repeat.

    When the top action is the same kind that just succeeded, the agent tries
    the highest-priority alternative that is above ``EXPLORE_FLOOR`` of the
    top score and has waited the longest since its last try. A kind that was
    never tried waits longer than any tried kind. A verify action (a
    fallback candidate) that has won ``ROTATE_STREAK`` times in a row
    ignores the floor, so the agent still tries the other verify actions
    instead of repeating the same one when its learned rate lifts it far
    above them.
    """
    last_kind = _last_success_kind(memory)
    if not last_kind or not available or available[0]["kind"] != last_kind:
        return available
    top = available[0]
    streak = _win_streak(str(top["kind"]), str(top["context"]), memory)
    widen = bool(top.get("verify")) and streak >= ROTATE_STREAK
    floor = 0.0 if widen else float(top["score"]) * EXPLORE_FLOOR
    others = [
        item
        for item in available
        if item["kind"] != last_kind and float(item["score"]) >= floor
    ]
    if not others:
        return available
    used = _kind_last_used(memory)
    pick = min(
        others,
        key=lambda item: (
            used.get(item["kind"], -1),
            -float(item["score"]),
            item["kind"],
            item["context"],
        ),
    )
    explore = dict(pick)
    explore["explore"] = True
    explore["reason"] = f"explore: {pick['reason']}"
    rest = [item for item in available if item is not pick]
    return [explore] + rest


def _select_candidate(
    candidates: list[dict[str, Any]],
    memory: dict[str, Any],
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Drop blocked actions in cooldown; after cooldown, offer a probe retry.

    A probe keeps the learned score but is multiplied by ``PROBE_FACTOR`` so
    the agent tries the next best action first and only comes back to the
    blocked one with a lower priority. Every available action gets a UCB
    ``rank``: its score plus ``exploration_bonus`` (bigger for arms, kind and
    scope, with fewer tries), so a close lower-ranked action that was rarely
    tried can move up; when that rank puts a different arm (kind and scope)
    on top than the plain score, the pick is marked ``explore``. When the
    top action is blocked in its cooldown and a lower-ranked action is picked
    instead, that pick is marked ``explore`` too. After a successful action,
    if the same kind is on top again, the agent explores the best alternative
    that has waited longest.
    """
    moment = now or _now_utc()
    blocked: dict[tuple[str, str], dict[str, Any]] = {}
    for item in memory.get("blocked") or []:
        if isinstance(item, dict):
            blocked[(str(item.get("kind")), str(item.get("context")))] = item
    available: list[dict[str, Any]] = []
    blocked_top = 0.0
    for candidate in candidates:
        key = (candidate["kind"], candidate["context"])
        item = blocked.get(key)
        if item is None:
            available.append(dict(candidate))
            continue
        if _cooldown_active(item, moment):
            blocked_top = max(blocked_top, float(candidate["score"]))
            continue
        probe = dict(candidate)
        probe["probe"] = True
        factor = probe_factor(int(item.get("failures", BLOCK_AFTER) or BLOCK_AFTER))
        probe["probe_factor"] = factor
        probe["score"] = float(candidate["score"]) * factor
        probe["reason"] = f"probe retry after cooldown: {candidate['reason']}"
        available.append(probe)
    for item in available:
        item["rank"] = float(item["score"]) + exploration_bonus(
            str(item["kind"]), memory, str(item["context"])
        )
    score_top = min(
        available,
        key=lambda item: (-item["score"], -item["base"], item["kind"], item["context"]),
        default=None,
    )
    available.sort(
        key=lambda item: (
            -item["rank"],
            -item["score"],
            -item["base"],
            item["kind"],
            item["context"],
        )
    )
    if (
        available
        and score_top is not None
        and (available[0]["kind"], available[0]["context"]) != (score_top["kind"], score_top["context"])
    ):
        pick = dict(available[0])
        pick["explore"] = True
        pick["reason"] = f"explore: {pick['reason']}"
        available = [pick] + available[1:]
    available = _explore_alternative(available, memory)
    if (
        available
        and blocked_top > 0.0
        and float(available[0]["score"]) < blocked_top
        and not available[0].get("explore")
    ):
        pick = dict(available[0])
        pick["explore"] = True
        pick["reason"] = f"explore: top action blocked; {pick['reason']}"
        available = [pick] + available[1:]
    return available


def _cycle_memory(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "hit_rate": summary["hit_rate"],
        "wins": summary["wins"],
        "tries": summary["tries"],
        "recent": summary["recent"],
        "trend": summary["trend"],
        "explore": summary["explore"],
        "probe": summary["probe"],
        "fix": summary["fix"],
        "verify": summary["verify"],
        "per_kind": summary["per_kind"],
        "blocked": summary["blocked"],
        "last": summary.get("last"),
    }


def run_cycle(options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Observe, decide, skip blocked actions, act the best one and learn."""
    options = dict(options or {})
    root = _root(options.get("root"))
    dry_run = bool(options.get("dryRun", options.get("dry_run", False)))
    if getattr(sys, "frozen", False) and not options.get("root") and not os.getenv("EZUR_REPO_ROOT"):
        raise RepoAgentUnavailable("the repo agent only runs from a source checkout")
    if not _CYCLE_LOCK.acquire(blocking=False):
        raise RepoAgentBusy("a repo agent cycle is already running")
    try:
        observation = observe(root, options)
        memory = load_memory(root)
        candidates = decide(observation, memory=memory, root=root)
        available = _select_candidate(candidates, memory)
        chosen = available[0] if available else None

        if dry_run:
            summary = _summary(memory)
            title = chosen["title"] if chosen else "nothing to do"
            report_line = _report_line(title, summary)
            return {
                "observation": observation,
                "candidates": candidates,
                "available": available,
                "chosen": chosen,
                "result": None,
                "memory": _cycle_memory(summary),
                "report_line": report_line,
                "dry_run": True,
            }

        if chosen is None:
            memory["last_observation"] = _compact_observation(observation)
            memory["idle_cycles"] = int(memory.get("idle_cycles", 0) or 0) + 1
            memory["version"] = MEMORY_VERSION
            save_memory(memory, root)
            summary = _summary(memory)
            report_line = _report_line("nothing to do", summary)
            return {
                "observation": observation,
                "candidates": candidates,
                "available": available,
                "chosen": None,
                "result": None,
                "memory": _cycle_memory(summary),
                "report_line": report_line,
                "dry_run": False,
            }

        act_options = dict(options)
        act_options["root"] = str(root)
        result = act(chosen, act_options)
        learned = learn(chosen, result, root=root)
        return {
            "observation": observation,
            "candidates": candidates,
            "available": available,
            "chosen": chosen,
            "result": result,
            "memory": _cycle_memory(learned),
            "report_line": learned["report_line"],
            "dry_run": False,
        }
    finally:
        _CYCLE_LOCK.release()


def agent_payload(root: str | Path | None = None) -> dict[str, Any]:
    """What the API and the dashboard row read: memory summary and one line."""
    root_path = _root(root)
    summary = status(root_path)
    frozen = bool(getattr(sys, "frozen", False))
    summary["available"] = (not frozen) and (root_path / "scripts" / "check_docs_index.py").is_file()
    summary["frozen"] = frozen
    summary["note"] = (
        "Deterministic repo agent, no LLM. It observes and times the repo checks in "
        "parallel, including frontend copy, requirements pins, installer bundle "
        "files, installer setup script paths (the setup icon and source files in "
        "installer/ezur.iss), the API reference (method and path), the frontend "
        "lock, action pins, ruff lint on the CI targets, workflow references "
        "(every repo file and module a workflow calls), commit attribution (the "
        "newest commit author, committer and trailer) and git branch state with "
        "ahead and behind counts, fixes the safe ones (including a moved bundle "
        "path in the installer spec, a moved setup icon or source path in the "
        "installer script, a moved workflow script or module, the safe ruff --fix "
        "lint fixes and the docs/API.md heading), flags a bad commit attribution "
        "without rewriting history and learns from each outcome with scope-aware "
        "rates whose prior follows the kind recency and decays with time, win "
        "streak momentum that fades with age, failure streaks and cooldowns whose "
        "probe factor drops with each extra failure. A probe that succeeds is "
        "saved as recovered and every outcome records whether it was a verify "
        "action. Selection adds a UCB exploration bonus for under-tried arms (kind "
        "and scope, marked explore when it changes the pick or when the top action "
        "is blocked), and after a successful action it rotates to the alternative "
        "that has waited longest (a verify action with a two-win streak ignores the "
        "floor so the other verify actions still get a turn). status also shows the "
        "recent window win rate with a trend against the lifetime hit rate, a "
        "recent window per kind, how exploration picks and probe retries did, the "
        "fix and verify win rates, the last outcome detail and the newest failure "
        "detail of every blocked action."
    )
    return summary


def record_tests(
    total: int,
    passed: int,
    failed: int,
    skipped: int,
    command: str,
    root: str | Path | None = None,
) -> dict[str, Any]:
    """Save the last test result read by observe."""
    root_path = _root(root)
    payload = {
        "total": max(0, int(total)),
        "passed": max(0, int(passed)),
        "failed": max(0, int(failed)),
        "skipped": max(0, int(skipped)),
        "command": str(command or ""),
        "recorded_utc": _now_iso(),
    }
    path = root_path / AGENT_DIR / LAST_TESTS_NAME
    _write_text(path, json.dumps(payload, indent=2) + "\n")
    return payload


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m server.repo_agent",
        description="Repo agent: observe the repository, decide with rules, act the best safe fix and learn.",
    )
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="Run one cycle: observe, decide, act the best action and learn.")
    run.add_argument("--dry-run", action="store_true", help="Observe, decide and report without writing files or memory.")
    run.add_argument("--json", action="store_true", help="Print the full report as JSON.")
    run.add_argument("--root", default=None, help="Repository root to inspect (default: this checkout).")
    state = sub.add_parser("status", help="Print the memory summary and the one-line report.")
    state.add_argument("--json", action="store_true", help="Print the summary as JSON.")
    state.add_argument("--root", default=None, help="Repository root to inspect (default: this checkout).")
    reset = sub.add_parser("reset-memory", help="Archive the memory file and start a fresh memory.")
    reset.add_argument("--json", action="store_true", help="Print the result as JSON.")
    reset.add_argument("--root", default=None, help="Repository root to inspect (default: this checkout).")
    record = sub.add_parser("record-tests", help="Save the last test result read by observe.")
    record.add_argument("--total", type=int, default=0, help="Total tests in the run.")
    record.add_argument("--passed", type=int, default=0, help="Passed tests in the run.")
    record.add_argument("--failed", type=int, default=0, help="Failed tests in the run.")
    record.add_argument("--skipped", type=int, default=0, help="Skipped tests in the run.")
    record.add_argument("--command", dest="test_command", default="", help="Command that produced the result.")
    record.add_argument("--root", default=None, help="Repository root to inspect (default: this checkout).")
    record.add_argument("--json", action="store_true", help="Print the saved result as JSON.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "run":
        try:
            report = run_cycle({"dryRun": bool(args.dry_run), "root": args.root})
        except (RepoAgentBusy, RepoAgentUnavailable) as error:
            print(f"repo agent: {error}")
            return 1
        if args.json:
            print(json.dumps(report, indent=2, default=str))
            return 0
        print(report["report_line"])
        checks = report["observation"].get("checks") or []
        ok_count = sum(1 for check in checks if check.get("ok"))
        chosen = report.get("chosen")
        chosen_text = f"{chosen['kind']}/{chosen['context']}" if chosen else "nothing to do"
        if chosen and chosen.get("probe"):
            chosen_text += " (probe)"
        if chosen and chosen.get("explore"):
            chosen_text += " (explore)"
        summary = report["observation"].get("summary") or {}
        slowest = summary.get("slowest_check")
        slowest_text = f" · slowest: {slowest} ({summary.get('slowest_ms', 0)}ms)" if slowest else ""
        print(f"checks: {ok_count}/{len(checks)} ok{slowest_text} · candidates: {len(report.get('candidates') or [])} · chosen: {chosen_text}")
        result = report.get("result")
        if result is None:
            print("result: dry run, no files written and memory unchanged")
        else:
            changed = result.get("changed") or []
            print(f"result: ok={bool(result.get('ok'))} · changed={len(changed)} · {result.get('detail', '')}")
        return 0
    if args.command == "status":
        summary = status(args.root)
        if args.json:
            print(json.dumps(summary, indent=2, default=str))
            return 0
        print(summary["report_line"])
        for kind, row in summary["per_kind"].items():
            win_streak = f" · win streak {row['win_streak']}" if row.get("win_streak") else ""
            recent = row.get("recent") or {}
            recent_text = f" · recent {recent['wins']}/{recent['tries']}" if recent.get("tries") else ""
            print(
                f"  {kind}: {row['wins']}/{row['tries']} wins · "
                f"rate {round(row['rate'] * 100)}% · confidence {round(row['confidence'] * 100)}% · "
                f"streak {row['streak']} · last {row.get('last') or 'never'}{win_streak}{recent_text}"
            )
        for item in summary["blocked"]:
            retry = "retry now" if not item.get("cooling") else f"retry in {item.get('retry_in_s', 0)}s"
            last_detail = f" · last: {str(item['last_detail'])[:120]}" if item.get("last_detail") else ""
            print(
                f"  blocked: {item.get('kind')}/{item.get('context')} "
                f"after {item.get('failures')} failures (since {item.get('since')}; {retry}){last_detail}"
            )
        last = summary.get("last")
        if isinstance(last, dict):
            detail = " ".join(str(last.get("detail") or "").split())
            detail_text = f" · {detail[:100]}" if detail else ""
            print(
                f"  last: {last.get('title') or last.get('kind')} at {last.get('ts')} · ok={last.get('ok')}{detail_text}"
            )
        recent = summary.get("recent") or {}
        if recent.get("tries"):
            trend = (summary.get("trend") or {}).get("direction") or "steady"
            print(
                f"  recent: {recent['wins']}/{recent['tries']} wins "
                f"({round(recent['rate'] * 100)}%) in the last {recent['window']} · trend: {trend}"
            )
        explore = summary.get("explore") or {}
        probe = summary.get("probe") or {}
        picks: list[str] = []
        if explore.get("tries"):
            picks.append(
                f"explore: {explore['wins']}/{explore['tries']} wins "
                f"({round(explore['rate'] * 100)}%)"
            )
        if probe.get("tries"):
            picks.append(
                f"probe: {probe['wins']}/{probe['tries']} recovered "
                f"({round(probe['rate'] * 100)}%)"
            )
        if picks:
            print("  " + " · ".join(picks))
        fix = summary.get("fix") or {}
        verify = summary.get("verify") or {}
        kinds: list[str] = []
        if fix.get("tries"):
            kinds.append(f"fix: {fix['wins']}/{fix['tries']} wins ({round(fix['rate'] * 100)}%)")
        if verify.get("tries"):
            kinds.append(f"verify: {verify['wins']}/{verify['tries']} wins ({round(verify['rate'] * 100)}%)")
        if kinds:
            print("  " + " · ".join(kinds))
        return 0
    if args.command == "reset-memory":
        result = reset_memory(args.root)
        if args.json:
            print(json.dumps(result, indent=2))
            return 0
        archive = result.get("archive") or "no previous memory"
        print(f"repo agent memory reset; archive: {archive}")
        return 0
    if args.command == "record-tests":
        payload = record_tests(
            args.total,
            args.passed,
            args.failed,
            args.skipped,
            args.test_command,
            root=args.root,
        )
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(
                f"saved test result: {payload['passed']}/{payload['total']} passed, "
                f"{payload['failed']} failed, {payload['skipped']} skipped"
            )
        return 0
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
