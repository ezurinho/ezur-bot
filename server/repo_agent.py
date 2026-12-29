"""The repo agent: observe the repo, decide with rules, act and learn.

Deterministic and local. No LLM, not a chatbot.

- OBSERVE: version consistency, docs index, docs placeholders, README truth,
  English copy, data manifests, the last saved test result, CI and deps.
- DECIDE: every failing check becomes a ranked candidate. The score is the
  rule weight times the learned success rate of the action kind.
- ACT: safe and idempotent fixes only. It never deletes user data, never
  pushes, never tags and never publishes a release.
- LEARN: every action and its outcome is saved in ``.agent/memory.json``.
  An action kind and scope that fails twice is left alone until a success
  clears it.

CLI:
    python -m server.repo_agent run [--dry-run] [--json]
    python -m server.repo_agent status [--json]
    python -m server.repo_agent reset-memory
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = ".agent"
MEMORY_NAME = "memory.json"
LAST_TESTS_NAME = "last-tests.json"
HISTORY_CAP = 200
BLOCK_AFTER = 2
MEMORY_VERSION = 1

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
}
FALLBACK_CANDIDATE = {
    "kind": "refresh_manifests",
    "context": "data",
    "title": "Verify data manifests",
    "base": 0.35,
    "reason": "No failing check left: verify the committed data manifests and refresh any stale hash.",
    "expected": "Every data manifest matches its CSV and the OKX dataset manifest is fresh.",
}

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


def _file_fingerprint(path: Path) -> tuple[str, int, int]:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    size = path.stat().st_size
    rows = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.strip():
                    rows += 1
    except OSError:
        rows = 0
    return digest.hexdigest(), size, max(0, rows - 1)


def _version_tuple(value: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", value)
    return tuple(int(part) for part in parts[:4]) or (0,)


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
    temporary.write_text(json.dumps(memory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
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


def _summary(memory: dict[str, Any]) -> dict[str, Any]:
    stats = memory.get("stats") or {}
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
            "last": row.get("last"),
        }
    history = memory.get("history") or []
    last = history[-1] if history else None
    blocked = list(memory.get("blocked") or [])
    summary: dict[str, Any] = {
        "hit_rate": wins / tries if tries else 0.0,
        "wins": wins,
        "tries": tries,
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
        add("CHANGELOG.md", expected if _changelog_has_section(changelog, expected) else "")
    except OSError:
        add("CHANGELOG.md", "")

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
        digest, size, rows = _file_fingerprint(data_path)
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
                digest, size, rows = _file_fingerprint(data_path)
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


def observe(root: str | Path | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
    """Read the real repo signals: version, tests, checks, CI, errors and deps."""
    root_path = _root(root)
    options = dict(options or {})
    version = _read_version(root_path)

    spots = version_spots(root_path)
    version_ok, version_detail = _version_detail(spots)
    checks: list[dict[str, Any]] = [
        {"name": "version_consistency", "ok": version_ok, "detail": version_detail},
        _check_command("docs_index", "scripts/check_docs_index.py", root_path),
        _check_command("docs_placeholders", "scripts/check_docs_placeholders.py", root_path),
        _check_command("readme_truth", "tools/check_readme_truth.py", root_path, timeout=60),
        _check_command("english", "tools/check_english.py", root_path),
        _check_manifests(root_path),
    ]

    memory = load_memory(root_path)
    observation: dict[str, Any] = {
        "version": version,
        "tests": _saved_tests(root_path),
        "checks": checks,
        "ci": _ci_signal(root_path, options),
        "errors": [],
        "deps": _deps_signal(root_path),
        "timestamp": _now_iso(),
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
    return "The check passes."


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
    for check in observation.get("checks") or []:
        if check.get("ok"):
            continue
        name = str(check.get("name") or "")
        rule = CHECK_RULES.get(name)
        if rule is None:
            continue
        failed_names.add(name)
        kind = rule["kind"]
        base = float(rule["base"])
        rate = kind_rate(kind, memory)
        candidates.append(
            {
                "id": f"{kind}:{rule['context']}",
                "kind": kind,
                "context": rule["context"],
                "title": rule["title"],
                "reason": f"{rule['reason']} ({str(check.get('detail') or '')[:220]})",
                "base": base,
                "score": base * (0.25 + 0.75 * rate),
                "expected": _expected_for(kind, observation),
            }
        )

    if "manifests" not in failed_names:
        kind = FALLBACK_CANDIDATE["kind"]
        base = float(FALLBACK_CANDIDATE["base"])
        rate = kind_rate(kind, memory)
        candidates.append(
            {
                "id": f"{kind}:{FALLBACK_CANDIDATE['context']}",
                "kind": kind,
                "context": FALLBACK_CANDIDATE["context"],
                "title": FALLBACK_CANDIDATE["title"],
                "reason": FALLBACK_CANDIDATE["reason"],
                "base": base,
                "score": base * (0.25 + 0.75 * rate),
                "expected": FALLBACK_CANDIDATE["expected"],
            }
        )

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


def _tracked_text_files(root: Path) -> list[Path]:
    rc, out, _err = _run(["git", "ls-files", "-z"], root, timeout=20)
    if rc == 0:
        paths = [Path(item.decode("utf-8", errors="replace")) for item in out.encode("utf-8").split(b"\0") if item]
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
    rc, out, err = _run([sys.executable, "tools/check_readme_truth.py"], root, timeout=60)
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
    rc, out, err = _run([sys.executable, "tools/check_readme_truth.py"], root, timeout=60)
    if rc == 0:
        return {"ok": True, "changed": changed, "detail": f"README versions synced to {version}"}
    return {"ok": False, "changed": changed, "detail": _output_line(rc, out, err)}


def _act_refresh_manifests(root: Path, dry_run: bool) -> dict[str, Any]:
    changes: dict[Path, str] = {}
    keys: list[str] = []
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
        digest, size, rows = _file_fingerprint(data_path)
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
                digest, size, rows = _file_fingerprint(data_path)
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
    """Save one outcome, move the learned rate and return the memory summary."""
    root_path = _root(root)
    if memory is None:
        memory = load_memory(root_path)
    timestamp = _now_iso()
    kind = str(candidate.get("kind") or "unknown")
    context = str(candidate.get("context") or "")
    ok = bool(result.get("ok")) if isinstance(result, dict) else False
    detail = str(result.get("detail") or "")[:300] if isinstance(result, dict) else ""
    title = str(candidate.get("title") or kind)
    score = float(candidate.get("score") or 0.0)

    stats = memory.setdefault("stats", {})
    row = stats.get(kind)
    if not isinstance(row, dict):
        row = {"wins": 0, "losses": 0, "tries": 0, "last": None}
        stats[kind] = row
    row["tries"] = int(row.get("tries", 0) or 0) + 1
    if ok:
        row["wins"] = int(row.get("wins", 0) or 0) + 1
    else:
        row["losses"] = int(row.get("losses", 0) or 0) + 1
    row["last"] = timestamp

    history = memory.setdefault("history", [])
    streak = 0
    streak_since = timestamp
    for item in reversed(history):
        if not isinstance(item, dict):
            continue
        if item.get("kind") != kind or item.get("context") != context:
            continue
        if item.get("ok"):
            break
        streak += 1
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
        failures = streak + 1
        if failures >= BLOCK_AFTER:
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
            else:
                blocked.append(
                    {
                        "kind": kind,
                        "context": context,
                        "failures": failures,
                        "since": streak_since,
                    }
                )
    memory["blocked"] = blocked

    history.append(
        {
            "ts": timestamp,
            "kind": kind,
            "context": context,
            "title": title,
            "score": score,
            "ok": ok,
            "detail": detail,
        }
    )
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
        "tests": observation.get("tests"),
        "checks": observation.get("checks"),
        "ci": observation.get("ci"),
        "errors": observation.get("errors"),
        "deps": observation.get("deps"),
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
        blocked_keys = {
            (str(item.get("kind")), str(item.get("context")))
            for item in memory.get("blocked") or []
            if isinstance(item, dict)
        }
        available = [
            candidate
            for candidate in candidates
            if (candidate["kind"], candidate["context"]) not in blocked_keys
        ]
        chosen = available[0] if available else None

        if dry_run:
            summary = _summary(memory)
            title = chosen["title"] if chosen else "nothing to do"
            report_line = _report_line(title, summary)
            return {
                "observation": observation,
                "candidates": candidates,
                "chosen": chosen,
                "result": None,
                "memory": {
                    "hit_rate": summary["hit_rate"],
                    "wins": summary["wins"],
                    "tries": summary["tries"],
                    "per_kind": summary["per_kind"],
                    "blocked": summary["blocked"],
                },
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
                "chosen": None,
                "result": None,
                "memory": {
                    "hit_rate": summary["hit_rate"],
                    "wins": summary["wins"],
                    "tries": summary["tries"],
                    "per_kind": summary["per_kind"],
                    "blocked": summary["blocked"],
                },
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
            "chosen": chosen,
            "result": result,
            "memory": {
                "hit_rate": learned["hit_rate"],
                "wins": learned["wins"],
                "tries": learned["tries"],
                "per_kind": learned["per_kind"],
                "blocked": learned["blocked"],
            },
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
        "Deterministic repo agent, no LLM. It observes the repo checks, "
        "fixes the safe ones and learns from each outcome."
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
        print(f"checks: {ok_count}/{len(checks)} ok · candidates: {len(report.get('candidates') or [])} · chosen: {chosen_text}")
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
            print(
                f"  {kind}: {row['wins']}/{row['tries']} wins · "
                f"rate {round(row['rate'] * 100)}% · last {row.get('last') or 'never'}"
            )
        for item in summary["blocked"]:
            print(
                f"  blocked: {item.get('kind')}/{item.get('context')} "
                f"after {item.get('failures')} failures (since {item.get('since')})"
            )
        last = summary.get("last")
        if isinstance(last, dict):
            print(f"  last: {last.get('title') or last.get('kind')} at {last.get('ts')} · ok={last.get('ok')}")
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
