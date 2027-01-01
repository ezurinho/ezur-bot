"""Repo agent tests: observe, decide, act, learn, CLI and API.

The learning tests prove the shared contract: the rate starts at 0.5, a
success moves the score and the chosen action, two failures block a kind and
scope, a success clears the block, memory survives a reload, a dry run writes
nothing and the real cycle writes .agent/memory.json.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

import pytest

from server import __version__, repo_agent as ra

ROOT = Path(__file__).resolve().parent.parent
COPY_FILES = (
    "run.py",
    "desktop.py",
    "pyproject.toml",
    "requirements.txt",
    "README.md",
    "CHANGELOG.md",
    ".gitignore",
    "installer/ezur.iss",
    "installer/ezur.ico",
    "frontend/package.json",
    "frontend/package-lock.json",
    "server/__init__.py",
    "server/env.py",
    "server/instance_lock.py",
    "server/paths.py",
    "server/runtime.py",
    "server/repo_agent.py",
    "scripts/check_docs_index.py",
    "scripts/check_docs_placeholders.py",
    "tools/check_readme_truth.py",
    "tools/check_english.py",
    "tools/check_workflow_hygiene.py",
    "tests/test_frontend_english.py",
    "config/walk-forward.json",
    "config/walk-forward-nested.json",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(root: Path, *args: str) -> None:
    for attempt in range(3):
        done = subprocess.run(
            ["git", *args],
            cwd=root,
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if done.returncode == 0:
            return
        if attempt == 2:
            raise subprocess.CalledProcessError(done.returncode, ["git", *args], done.stdout, done.stderr)
        time.sleep(0.5)


def _write_manifest(root: Path, csv_path: Path) -> None:
    rows = max(0, sum(1 for line in csv_path.read_text(encoding="utf-8").splitlines() if line.strip()) - 1)
    manifest = {
        "bytes": csv_path.stat().st_size,
        "rows": rows,
        "schema": "ezur-bot.macro-x.v1",
        "sha256": _sha256(csv_path),
        "source": "test",
    }
    manifest_path = csv_path.with_name(csv_path.name + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def make_repo(root: Path) -> Path:
    """A small real checkout: the real check scripts, version files and docs."""
    for relative in COPY_FILES:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())

    docs = root / "docs"
    (docs / "research").mkdir(parents=True, exist_ok=True)
    (docs / "plans").mkdir(parents=True, exist_ok=True)
    (docs / "changelog").mkdir(parents=True, exist_ok=True)
    (docs / "changelog" / "CHANGELOG-0.1-0.9.md").write_text("# Old changelog\n", encoding="utf-8")
    (docs / "A.md").write_text("# Doc A\n", encoding="utf-8")
    (docs / "research" / "r.md").write_text("# Research R\n", encoding="utf-8")
    (docs / "plans" / "p.md").write_text("# Plan P\n", encoding="utf-8")
    (docs / "README.md").write_text(
        "# Docs index\n\n"
        "- [A.md](A.md) - Doc A\n\n"
        "## Research notes\n\n"
        "- [r.md](research/r.md) - Research R\n\n"
        "## Plans\n\n"
        "- [p.md](plans/p.md) - Plan P\n",
        encoding="utf-8",
    )

    csv_path = root / "data" / "macro" / "X_1d.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.write_text("date,close\n2026-01-01,1.0\n2026-01-02,2.0\n", encoding="utf-8")
    _write_manifest(root, csv_path)
    manifest = json.loads(csv_path.with_name(csv_path.name + ".manifest.json").read_text(encoding="utf-8"))
    (docs / "research" / "okx-datasets-manifest.json").write_text(
        json.dumps(
            {
                "datasets": [
                    {
                        "bytes": manifest["bytes"],
                        "path": "data/macro/X_1d.csv",
                        "rows": manifest["rows"],
                        "sha256": manifest["sha256"],
                    }
                ],
                "schema": "ezur-bot.okx-datasets.v1",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    _git(root, "init", "-q")
    _git(root, "add", "-A")
    return root


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


def _candidate(kind: str, context: str = "ctx", base: float = 0.8) -> dict:
    return {
        "id": f"{kind}:{context}",
        "kind": kind,
        "context": context,
        "title": kind,
        "reason": "test",
        "base": base,
        "score": base,
        "expected": "test",
    }


def _observation(*failing: str) -> dict:
    names = [
        "version_consistency",
        "docs_index",
        "docs_placeholders",
        "docs_links",
        "readme_truth",
        "english",
        "frontend_english",
        "workflow_hygiene",
        "gitignore_hygiene",
        "manifests",
        "memory_health",
        "requirements_sync",
        "installer_files",
        "api_docs",
        "frontend_lock",
        "action_pins",
        "ruff",
        "workflow_refs",
        "attribution",
        "oos_validation",
        "nested_walk_forward",
        "strategy_audit",
        "installer_script",
    ]
    checks = [
        {"name": name, "ok": name not in failing, "detail": "failed" if name in failing else "ok"}
        for name in names
    ]
    return {
        "version": "0.27.0",
        "tests": {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "command": "test"},
        "checks": checks,
        "ci": {"state": "unknown", "workflows": []},
        "errors": [],
        "deps": {"pinned": 0, "missing": 0, "outdated": 0},
        "timestamp": "2026-12-29T20:00:00Z",
    }


# --------------------------------------------------------------------------- #
# learning contract
# --------------------------------------------------------------------------- #


def test_initial_rate_is_half_and_scores_use_it() -> None:
    memory = ra._fresh_memory()
    assert ra.kind_rate("fix_docs_index", memory) == pytest.approx(0.5)
    assert ra.context_rate("fix_docs_index", "docs/README.md", memory) == pytest.approx(0.5)
    assert ra.recency_rate("fix_docs_index", memory) == pytest.approx(0.5)
    assert ra.effective_rate("fix_docs_index", "docs/README.md", memory) == pytest.approx(0.5)
    assert ra.hit_rate(memory) == 0.0
    candidates = ra.decide(_observation("docs_index"), memory=memory)
    docs = next(item for item in candidates if item["kind"] == "fix_docs_index")
    assert docs["base"] == 0.85
    assert docs["rate"] == pytest.approx(0.5)
    assert docs["confidence"] == 0.0
    assert docs["score"] == pytest.approx(0.85 * (0.25 + 0.75 * 0.5))
    assert set(docs) == {
        "id",
        "kind",
        "context",
        "title",
        "reason",
        "base",
        "score",
        "rate",
        "confidence",
        "expected",
    }
    assert [item["score"] for item in candidates] == sorted((item["score"] for item in candidates), reverse=True)


def test_success_raises_rate_and_changes_the_chosen_action(tmp_path: Path) -> None:
    memory = ra._fresh_memory()
    memory["stats"]["refresh_manifests"] = {"wins": 4, "losses": 0, "tries": 4, "last": "2026-12-29T19:00:00Z"}
    assert ra.kind_rate("refresh_manifests", memory) == pytest.approx(5 / 6)
    assert ra.effective_rate("refresh_manifests", "data", memory) == pytest.approx(5 / 6)
    observation = _observation("docs_index", "manifests")
    candidates = ra.decide(observation, memory=memory)
    by_kind = {item["kind"]: item for item in candidates}
    assert by_kind["refresh_manifests"]["score"] == pytest.approx(0.8 * (0.25 + 0.75 * 5 / 6))
    assert by_kind["refresh_manifests"]["confidence"] == pytest.approx(4 / 6)
    assert by_kind["fix_docs_index"]["score"] == pytest.approx(0.85 * 0.625)
    assert candidates[0]["kind"] == "refresh_manifests"

    before = by_kind["fix_docs_index"]["score"]
    ra.learn(
        by_kind["fix_docs_index"],
        {"ok": True, "changed": [], "detail": "fixed"},
        root=tmp_path,
        memory=memory,
    )
    assert ra.kind_rate("fix_docs_index", memory) == pytest.approx(2 / 3)
    assert ra.context_rate("fix_docs_index", "docs/README.md", memory) == pytest.approx(7 / 9)
    assert ra.recency_rate("fix_docs_index", memory) == pytest.approx(2 / 3)
    assert ra.recency_rate("fix_docs_index", memory, context="docs/README.md") == pytest.approx(2 / 3)
    assert ra.effective_rate("fix_docs_index", "docs/README.md", memory) == pytest.approx(32 / 45)
    after = ra.decide(observation, memory=memory)
    docs_after = next(item for item in after if item["kind"] == "fix_docs_index")
    assert docs_after["score"] > before
    assert docs_after["score"] == pytest.approx(0.85 * (0.25 + 0.75 * 32 / 45))
    assert docs_after["confidence"] == pytest.approx(1 / 3)


def test_two_failures_block_an_action_and_the_cycle_skips_it(repo: Path, monkeypatch) -> None:
    index = repo / "docs" / "README.md"
    index.write_text(index.read_text(encoding="utf-8").replace("- [A.md](A.md) - Doc A\n", ""), encoding="utf-8")
    calls: list[str] = []
    real_act = ra.act

    def fake_act(candidate, options=None):
        calls.append(candidate["kind"])
        if candidate["kind"] == "fix_docs_index":
            return {"ok": False, "changed": [], "detail": "simulated failure"}
        return real_act(candidate, options)

    monkeypatch.setattr(ra, "act", fake_act)
    first = ra.run_cycle({"root": repo, "ci": False})
    assert first["chosen"]["kind"] == "fix_docs_index"
    assert first["memory"]["blocked"] == []
    observation = first["observation"]
    monkeypatch.setattr(ra, "observe", lambda root=None, options=None: observation)
    second = ra.run_cycle({"root": repo, "ci": False})
    assert second["chosen"]["kind"] == "fix_docs_index"
    assert second["memory"]["blocked"][0]["kind"] == "fix_docs_index"
    assert second["memory"]["blocked"][0]["failures"] == 2
    assert second["memory"]["blocked"][0]["context"] == "docs/README.md"
    third = ra.run_cycle({"root": repo, "ci": False})
    assert third["chosen"]["kind"] == "refresh_manifests"
    assert calls == ["fix_docs_index", "fix_docs_index", "refresh_manifests"]
    memory = ra.load_memory(repo)
    assert memory["history"][-1]["kind"] == "refresh_manifests"
    assert memory["history"][-1]["ok"] is True
    assert memory["stats"]["fix_docs_index"]["losses"] == 2
    assert memory["stats"]["refresh_manifests"]["wins"] == 1
    assert third["report_line"].startswith("agent: Verify data manifests · hit rate 33% (1/3) · 1 blocked")


def test_a_success_clears_a_block(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": False, "changed": [], "detail": "first"}, root=tmp_path)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "second"}, root=tmp_path)
    assert ra.load_memory(tmp_path)["blocked"][0]["failures"] == 2
    other = _candidate("refresh_manifests", "data")
    ra.learn(other, {"ok": False, "changed": [], "detail": "x"}, root=tmp_path)
    ra.learn(other, {"ok": False, "changed": [], "detail": "y"}, root=tmp_path)
    summary = ra.learn(cand, {"ok": True, "changed": ["docs/README.md"], "detail": "fixed"}, root=tmp_path)
    assert [item["kind"] for item in summary["blocked"]] == ["refresh_manifests"]
    assert summary["per_kind"]["fix_docs_index"]["wins"] == 1
    assert summary["per_kind"]["fix_docs_index"]["losses"] == 2
    assert summary["report_line"].startswith("agent: fix_docs_index · hit rate 20% (1/5) · 1 blocked")


def test_history_is_capped_at_200_newest(tmp_path: Path) -> None:
    cand = _candidate("refresh_manifests", "data")
    memory = ra._fresh_memory()
    for index in range(205):
        ra.learn(cand, {"ok": True, "changed": [], "detail": str(index)}, root=tmp_path, memory=memory)
    saved = ra.load_memory(tmp_path)
    assert len(saved["history"]) == 200
    assert saved["history"][0]["detail"] == "5"
    assert saved["history"][-1]["detail"] == "204"
    assert saved["stats"]["refresh_manifests"]["tries"] == 205


def test_memory_persists_across_runs_and_processes(repo: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": True, "changed": ["docs/README.md"], "detail": "fixed"}, root=repo)
    ra.learn(_candidate("refresh_manifests", "data"), {"ok": False, "changed": [], "detail": "stale"}, root=repo)
    saved = json.loads((repo / ".agent" / "memory.json").read_text(encoding="utf-8"))
    assert saved["version"] == 1
    assert saved["stats"]["fix_docs_index"]["wins"] == 1
    assert saved["stats"]["refresh_manifests"]["losses"] == 1
    assert len(saved["history"]) == 2
    assert not (repo / ".agent" / "memory.json.tmp").exists()

    reloaded = ra.load_memory(repo)
    assert reloaded["stats"] == saved["stats"]
    summary = ra.status(repo)
    assert summary["wins"] == 1 and summary["tries"] == 2
    assert summary["hit_rate"] == pytest.approx(0.5)

    done = subprocess.run(
        [sys.executable, "-m", "server.repo_agent", "status", "--json", "--root", str(repo)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert done.returncode == 0, done.stderr
    payload = json.loads(done.stdout)
    assert payload["wins"] == 1 and payload["tries"] == 2
    assert payload["report_line"] == summary["report_line"]


def test_dry_run_writes_nothing_and_keeps_memory(repo: Path) -> None:
    index = repo / "docs" / "README.md"
    before = index.read_text(encoding="utf-8")
    index.write_text(before.replace("- [A.md](A.md) - Doc A\n", ""), encoding="utf-8")
    changed_text = index.read_text(encoding="utf-8")
    report = ra.run_cycle({"root": repo, "dryRun": True, "ci": False})
    assert report["dry_run"] is True
    assert report["chosen"]["kind"] == "fix_docs_index"
    assert report["result"] is None
    assert report["report_line"] == "agent: Fix docs index · hit rate 0% (0/0) · 0 blocked"
    assert index.read_text(encoding="utf-8") == changed_text
    assert not (repo / ".agent" / "memory.json").exists()

    preview = ra.act(report["chosen"], {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == ["docs/README.md"]
    assert index.read_text(encoding="utf-8") == changed_text


def test_real_cycle_on_the_repo_checks_writes_memory(repo: Path) -> None:
    report = ra.run_cycle({"root": repo, "ci": False})
    checks = {check["name"]: check for check in report["observation"]["checks"]}
    assert set(checks) == {
        "version_consistency",
        "docs_index",
        "docs_placeholders",
        "docs_links",
        "readme_truth",
        "english",
        "frontend_english",
        "workflow_hygiene",
        "gitignore_hygiene",
        "manifests",
        "memory_health",
        "requirements_sync",
        "installer_files",
        "api_docs",
        "frontend_lock",
        "action_pins",
        "ruff",
        "workflow_refs",
        "attribution",
        "oos_validation",
        "nested_walk_forward",
        "strategy_audit",
        "installer_script",
    }
    assert all(check["ok"] for check in checks.values()), checks
    assert checks["attribution"]["detail"] == "no attribution check script"
    assert checks["oos_validation"]["detail"].startswith("6 ideas: ")
    assert checks["installer_script"]["detail"] == "checked 1 installer script path; skipped 1 generated path"
    assert report["chosen"]["kind"] == "refresh_manifests"
    assert report["result"]["ok"] is True
    assert report["result"]["changed"] == []
    assert report["report_line"] == "agent: Verify data manifests · hit rate 100% (1/1) · 0 blocked"
    memory = ra.load_memory(repo)
    assert memory["stats"]["refresh_manifests"]["wins"] == 1
    assert memory["stats"]["refresh_manifests"]["tries"] == 1
    assert memory["stats"]["refresh_manifests"]["contexts"]["data"]["wins"] == 1
    assert len(memory["history"]) == 1
    assert memory["history"][0]["kind"] == "refresh_manifests"
    assert memory["history"][0]["ok"] is True

    again = ra.run_cycle({"root": repo, "ci": False})
    assert again["chosen"]["kind"] == "fix_docs_index"
    assert again["chosen"]["explore"] is True
    assert again["report_line"] == "agent: Verify docs index · hit rate 100% (2/2) · 0 blocked"
    third = ra.run_cycle({"root": repo, "ci": False})
    assert third["chosen"]["kind"] == "refresh_manifests"
    assert "explore" not in third["chosen"]
    assert third["report_line"] == "agent: Verify data manifests · hit rate 100% (3/3) · 0 blocked"


def test_nothing_to_do_keeps_the_observation_in_memory(repo: Path) -> None:
    memory = ra._fresh_memory()
    future = "2099-01-01T00:00:00Z"
    memory["blocked"] = [
        {"kind": "refresh_manifests", "context": "data", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "fix_docs_index", "context": "docs/README.md", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "repair_memory", "context": ".agent/memory.json", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "fix_gitignore", "context": ".gitignore", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_installer_files", "context": "installer/ezur.spec", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_frontend_lock", "context": "frontend/package-lock.json", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_action_pins", "context": ".github/workflows", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_ruff", "context": "lint", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_workflow_refs", "context": ".github/workflows", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_attribution", "context": "HEAD", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_oos_validation", "context": "config/walk-forward.json", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_installer_script", "context": "installer/ezur.iss", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_strategy_audit", "context": "server/strategy", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
        {"kind": "verify_nested_walk_forward", "context": "config/walk-forward-nested.json", "failures": 2, "since": "2026-12-29T19:00:00Z", "until": future},
    ]
    ra.save_memory(memory, repo)
    report = ra.run_cycle({"root": repo, "ci": False})
    assert report["chosen"] is None
    assert report["result"] is None
    assert report["report_line"] == "agent: nothing to do · hit rate 0% (0/0) · 14 blocked"
    saved = ra.load_memory(repo)
    assert saved["idle_cycles"] == 1
    assert saved["last_observation"]["checks"]
    assert saved["stats"] == {}


# --------------------------------------------------------------------------- #
# observe on the real repo and on the temp checkout
# --------------------------------------------------------------------------- #


def test_observe_runs_the_real_repo_checks() -> None:
    observation = ra.observe(options={"ci": False})
    assert observation["version"] == __version__
    assert observation["timestamp"].endswith("Z")
    assert observation["root"] == str(ROOT.resolve())
    assert isinstance(observation["duration_ms"], int) and observation["duration_ms"] >= 0
    checks = {check["name"]: check for check in observation["checks"]}
    assert set(checks) == {
        "version_consistency",
        "docs_index",
        "docs_placeholders",
        "docs_links",
        "readme_truth",
        "english",
        "frontend_english",
        "workflow_hygiene",
        "gitignore_hygiene",
        "manifests",
        "memory_health",
        "requirements_sync",
        "installer_files",
        "api_docs",
        "frontend_lock",
        "action_pins",
        "ruff",
        "workflow_refs",
        "attribution",
        "oos_validation",
        "nested_walk_forward",
        "strategy_audit",
        "installer_script",
    }
    assert all(check["ok"] for check in checks.values()), checks
    assert checks["attribution"]["detail"].startswith("commit ")
    assert checks["oos_validation"]["detail"].startswith("6 ideas: ")
    assert checks["nested_walk_forward"]["detail"].startswith("nested walk-forward on 3 folds")
    assert "passes the attribution check" in checks["attribution"]["detail"]
    assert checks["installer_script"]["detail"] == "checked 1 installer script path; skipped 1 generated path"
    assert observation["summary"]["checks_ok"] == len(observation["checks"])
    assert observation["summary"]["checks_total"] == 23
    assert observation["summary"]["failed"] == []
    assert observation["summary"]["slowest_check"] in checks
    assert observation["summary"]["slowest_ms"] >= 0
    assert all(isinstance(check.get("ms"), int) and check["ms"] >= 0 for check in observation["checks"])
    assert set(observation["tests"]) == {"total", "passed", "failed", "skipped", "command"}
    assert observation["deps"]["missing"] == 0
    assert observation["deps"]["pinned"] >= 30
    assert observation["git"]["available"] is True
    assert isinstance(observation["git"]["branch"], str) and observation["git"]["branch"]
    assert observation["git"]["head"] and len(observation["git"]["head"]) >= 7
    assert isinstance(observation["git"]["dirty"], int) and observation["git"]["dirty"] >= 0
    assert observation["git"]["ahead"] == 0 and observation["git"]["behind"] == 0
    assert isinstance(observation["errors"], list) and len(observation["errors"]) <= 10
    assert observation["ci"]["state"] in {"unknown", "success", "failure", "completed", "queued", "in_progress"}


def test_record_tests_is_read_by_observe(repo: Path) -> None:
    done = _cli(
        "record-tests",
        "--total",
        "12",
        "--passed",
        "11",
        "--failed",
        "1",
        "--skipped",
        "0",
        "--command",
        "python -m pytest tests/test_x.py",
        "--root",
        str(repo),
    )
    assert done.returncode == 0, done.stderr
    assert "11/12 passed" in done.stdout
    observation = ra.observe(repo, {"ci": False})
    assert observation["tests"] == {
        "total": 12,
        "passed": 11,
        "failed": 1,
        "skipped": 0,
        "command": "python -m pytest tests/test_x.py",
    }
    assert any("tests: 1 failed out of 12" in error for error in observation["errors"])


# --------------------------------------------------------------------------- #
# real actions
# --------------------------------------------------------------------------- #


def test_fix_version_consistency_syncs_and_is_idempotent(repo: Path) -> None:
    version = ra._read_version(repo)
    package = repo / "frontend" / "package.json"
    payload = json.loads(package.read_text(encoding="utf-8"))
    payload["version"] = "0.0.1"
    package.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    version_ok, version_detail = ra._version_detail(ra.version_spots(repo))
    assert version_ok is False
    assert "frontend/package.json=0.0.1" in version_detail
    chosen = ra.decide(_observation("version_consistency"))[0]
    assert chosen["kind"] == "fix_version_consistency"

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert "frontend/package.json" in result["changed"]
    assert json.loads(package.read_text(encoding="utf-8"))["version"] == version
    assert ra._version_detail(ra.version_spots(repo))[0] is True
    second = ra.act(chosen, {"root": repo})
    assert second["ok"] is True
    assert second["changed"] == []


def test_fix_version_consistency_refuses_when_changelog_section_is_missing(repo: Path) -> None:
    version = ra._read_version(repo)
    changelog = repo / "CHANGELOG.md"
    changelog.write_text(
        changelog.read_text(encoding="utf-8").replace(f"## {version}", "## 0.0.0", 1),
        encoding="utf-8",
    )
    package = repo / "frontend" / "package.json"
    original = package.read_text(encoding="utf-8")
    package.write_text(original.replace(f'"version": "{version}"', '"version": "0.0.1"', 1), encoding="utf-8")
    result = ra.act({"kind": "fix_version_consistency", "context": "version-files"}, {"root": repo})
    assert result["ok"] is False
    assert "CHANGELOG.md" in result["detail"]
    assert '"version": "0.0.1"' in package.read_text(encoding="utf-8")


def test_fix_docs_index_adds_missing_removes_dead_and_dedupes(repo: Path) -> None:
    index = repo / "docs" / "README.md"
    text = index.read_text(encoding="utf-8")
    text = text.replace("- [A.md](A.md) - Doc A\n", "")
    text += "- [gone.md](gone.md) - Gone\n- [r.md](research/r.md) - Research R\n"
    index.write_text(text, encoding="utf-8")
    docs_check = ra._check_command("docs_index", "scripts/check_docs_index.py", repo)
    assert docs_check["ok"] is False
    chosen = ra.decide(_observation("docs_index"))[0]
    assert chosen["kind"] == "fix_docs_index"

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["docs/README.md"]
    fixed = index.read_text(encoding="utf-8")
    assert fixed.count("- [A.md](A.md) - Doc A") == 1
    assert fixed.count("- [r.md](research/r.md) - Research R") == 1
    assert "gone.md" not in fixed
    assert "- [A.md](A.md) - Doc A" in fixed.split("## Research notes")[0]
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []
    assert ra._check_command("docs_index", "scripts/check_docs_index.py", repo)["ok"] is True


def test_fix_docs_placeholders_replaces_known_tokens_and_refuses_unknown(repo: Path) -> None:
    old_host = "mi-" + "servidor"
    old_profile = "<" + "perfil>"
    unknown_token = "ZPH" + "0Z"
    doc = repo / "docs" / "A.md"
    doc.write_text(f"# Doc A\n\nUse https://{old_host}/ezur and {old_profile}/terminal.db.\n", encoding="utf-8")
    assert ra._check_command("docs_placeholders", "scripts/check_docs_placeholders.py", repo)["ok"] is False
    chosen = next(c for c in ra.decide(_observation("docs_placeholders")) if c["kind"] == "fix_docs_placeholders")
    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["docs/A.md"]
    text = doc.read_text(encoding="utf-8")
    assert "updates.example.com/ezur" in text and "<profile>/terminal.db" in text
    assert ra.act(chosen, {"root": repo})["changed"] == []

    doc.write_text(f"# Doc A\n\n{unknown_token}\n", encoding="utf-8")
    refused = ra.act(chosen, {"root": repo})
    assert refused["ok"] is False
    assert unknown_token in refused["detail"]
    assert doc.read_text(encoding="utf-8") == f"# Doc A\n\n{unknown_token}\n"


def test_fix_readme_truth_syncs_version_and_reports_flag_drift(repo: Path) -> None:
    version = ra._read_version(repo)
    readme = repo / "README.md"
    text = readme.read_text(encoding="utf-8")
    readme.write_text(text.replace(f"Release {version}", "Release 0.0.1", 1), encoding="utf-8")
    candidate = {"kind": "fix_readme_truth", "context": "README.md"}
    result = ra.act(candidate, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["README.md"]
    assert f"Release {version}" in readme.read_text(encoding="utf-8")
    assert ra.act(candidate, {"root": repo})["changed"] == []

    readme.write_text(readme.read_text(encoding="utf-8") + "\nUse `--not-a-real-flag` here.\n", encoding="utf-8")
    refused = ra.act(candidate, {"root": repo})
    assert refused["ok"] is False
    assert "not-a-real-flag" in refused["detail"]


def test_refresh_manifests_fixes_stale_hash_rows_and_okx_manifest(repo: Path) -> None:
    csv_path = repo / "data" / "macro" / "X_1d.csv"
    csv_path.write_text("date,close\n2026-01-01,1.0\n2026-01-02,2.0\n2026-01-03,3.0\n", encoding="utf-8")
    manifests_check = ra._check_manifests(repo)
    assert manifests_check["ok"] is False
    chosen = ra.decide(_observation("manifests"))[0]
    assert chosen["kind"] == "refresh_manifests"

    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == [
        "data/macro/X_1d.csv.manifest.json",
        "docs/research/okx-datasets-manifest.json",
    ]
    assert json.loads(csv_path.with_name(csv_path.name + ".manifest.json").read_text(encoding="utf-8"))["rows"] == 2

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert set(result["changed"]) == set(preview["changed"])
    manifest = json.loads(csv_path.with_name(csv_path.name + ".manifest.json").read_text(encoding="utf-8"))
    assert manifest["rows"] == 3
    assert manifest["bytes"] == csv_path.stat().st_size
    assert manifest["sha256"] == _sha256(csv_path)
    okx = json.loads((repo / "docs" / "research" / "okx-datasets-manifest.json").read_text(encoding="utf-8"))
    assert okx["datasets"][0]["rows"] == 3
    assert okx["datasets"][0]["sha256"] == _sha256(csv_path)
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []
    assert ra._check_manifests(repo)["ok"] is True


def test_act_unknown_kind_fails_honestly(tmp_path: Path) -> None:
    result = ra.act({"kind": "launch_rocket", "context": "x"}, {"root": tmp_path})
    assert result == {"ok": False, "changed": [], "detail": "unknown action kind: launch_rocket"}


# --------------------------------------------------------------------------- #
# CLI and API
# --------------------------------------------------------------------------- #


def _cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "server.repo_agent", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def test_cli_run_dry_status_and_reset(repo: Path) -> None:
    help_done = _cli("--help")
    assert help_done.returncode == 0
    assert "observe" in help_done.stdout.lower()

    dry = _cli("run", "--dry-run", "--json", "--root", str(repo))
    assert dry.returncode == 0, dry.stderr
    report = json.loads(dry.stdout)
    assert report["dry_run"] is True
    assert report["chosen"]["kind"] == "refresh_manifests"
    assert not (repo / ".agent" / "memory.json").exists()

    real = _cli("run", "--json", "--root", str(repo))
    assert real.returncode == 0, real.stderr
    report = json.loads(real.stdout)
    assert report["report_line"] == "agent: Verify data manifests · hit rate 100% (1/1) · 0 blocked"
    assert (repo / ".agent" / "memory.json").is_file()

    status_done = _cli("status", "--json", "--root", str(repo))
    assert status_done.returncode == 0, status_done.stderr
    status_payload = json.loads(status_done.stdout)
    assert status_payload["wins"] == 1 and status_payload["tries"] == 1
    assert status_payload["per_kind"]["refresh_manifests"]["rate"] == pytest.approx(2 / 3)

    reset = _cli("reset-memory", "--json", "--root", str(repo))
    assert reset.returncode == 0, reset.stderr
    reset_payload = json.loads(reset.stdout)
    assert reset_payload["reset"] is True
    assert reset_payload["archive"].startswith(".agent/memory.archive-")
    assert (repo / reset_payload["archive"]).is_file()
    fresh = json.loads((repo / ".agent" / "memory.json").read_text(encoding="utf-8"))
    assert fresh == {"version": 1, "stats": {}, "blocked": [], "history": []}


def test_cli_plain_output_shows_the_report_line(repo: Path) -> None:
    done = _cli("run", "--root", str(repo))
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines()[0] == "agent: Verify data manifests · hit rate 100% (1/1) · 0 blocked"
    assert "checks: 23/23 ok" in done.stdout
    assert "slowest:" in done.stdout
    plain = _cli("status", "--root", str(repo))
    assert plain.returncode == 0
    assert plain.stdout.splitlines()[0].startswith("agent: Verify data manifests")


def test_api_routes_return_status_and_run_a_cycle(client, monkeypatch) -> None:
    response = client.get("/api/repo-agent")
    assert response.status_code == 200
    payload = response.json()
    assert "report_line" in payload
    assert "hit_rate" in payload and "per_kind" in payload and "blocked" in payload
    assert payload["memory_path"] == ".agent/memory.json"
    assert payload["available"] is True

    seen: list[dict] = []

    def fake_cycle(options=None):
        seen.append(dict(options or {}))
        return {
            "observation": {"version": "0.25.0", "checks": []},
            "candidates": [],
            "chosen": None,
            "result": None,
            "memory": {"hit_rate": 0.0, "per_kind": {}, "blocked": []},
            "report_line": "agent: nothing to do · hit rate 0% (0/0) · 0 blocked",
            "dry_run": True,
        }

    monkeypatch.setattr(ra, "run_cycle", fake_cycle)
    run = client.post("/api/repo-agent/run", json={"dry_run": True})
    assert run.status_code == 200
    assert run.json()["report_line"].startswith("agent: nothing to do")
    assert seen == [{"dryRun": True}]

    def busy(_options=None):
        raise ra.RepoAgentBusy("a repo agent cycle is already running")

    monkeypatch.setattr(ra, "run_cycle", busy)
    conflict = client.post("/api/repo-agent/run", json={})
    assert conflict.status_code == 409
    assert "already running" in conflict.json()["detail"]


def test_api_route_runs_the_real_cycle_on_a_temp_checkout(client, repo, monkeypatch) -> None:
    monkeypatch.setattr(ra, "ROOT", repo)
    response = client.post("/api/repo-agent/run", json={"dry_run": False})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["report_line"] == "agent: Verify data manifests · hit rate 100% (1/1) · 0 blocked"
    assert (repo / ".agent" / "memory.json").is_file()
    status_after = client.get("/api/repo-agent").json()
    assert status_after["wins"] == 1 and status_after["tries"] == 1
    assert status_after["available"] is True


# --------------------------------------------------------------------------- #
# round 0.26.0: sharper learning, cooldowns, new checks and faster observe
# --------------------------------------------------------------------------- #


def test_context_rate_differs_by_scope_and_moves_the_score() -> None:
    memory = ra._fresh_memory()
    memory["stats"]["refresh_manifests"] = {
        "wins": 3,
        "losses": 1,
        "tries": 4,
        "streak": 0,
        "last": "2026-12-29T19:00:00Z",
        "contexts": {
            "data": {"wins": 3, "losses": 0, "tries": 3, "streak": 0, "last": "2026-12-29T19:00:00Z"},
            "docs": {"wins": 0, "losses": 1, "tries": 1, "streak": 1, "last": "2026-12-29T19:00:00Z"},
        },
    }
    kind = ra.kind_rate("refresh_manifests", memory)
    good = ra.context_rate("refresh_manifests", "data", memory)
    bad = ra.context_rate("refresh_manifests", "docs", memory)
    assert good > kind > bad
    assert ra.context_rate("refresh_manifests", "unknown", memory) == pytest.approx(kind)
    cand_good = ra._candidate("refresh_manifests", "data", "t", "r", 0.8, "e", memory)
    cand_bad = ra._candidate("refresh_manifests", "docs", "t", "r", 0.8, "e", memory)
    assert cand_good["score"] > cand_bad["score"]
    assert cand_good["rate"] > cand_bad["rate"]


def test_recency_rate_reacts_faster_than_laplace(tmp_path: Path) -> None:
    memory = ra._fresh_memory()
    cand = _candidate("fix_docs_index", "docs/README.md")
    for _ in range(5):
        ra.learn(cand, {"ok": False, "changed": [], "detail": "fail"}, root=tmp_path, memory=memory)
    laplace_before = ra.kind_rate("fix_docs_index", memory)
    recency_before = ra.recency_rate("fix_docs_index", memory)
    for _ in range(2):
        ra.learn(cand, {"ok": True, "changed": [], "detail": "fixed"}, root=tmp_path, memory=memory)
    laplace_after = ra.kind_rate("fix_docs_index", memory)
    recency_after = ra.recency_rate("fix_docs_index", memory)
    assert laplace_after == pytest.approx(3 / 9)
    assert recency_after > laplace_after
    assert (recency_after - recency_before) > (laplace_after - laplace_before)

    other = ra._fresh_memory()
    cand2 = _candidate("refresh_manifests", "data")
    for _ in range(5):
        ra.learn(cand2, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path, memory=other)
    for _ in range(2):
        ra.learn(cand2, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path, memory=other)
    assert ra.recency_rate("refresh_manifests", other) < ra.kind_rate("refresh_manifests", other)


def test_failure_streak_resets_on_success_and_shows_in_status(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": False, "changed": [], "detail": "1"}, root=tmp_path)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "2"}, root=tmp_path)
    memory = ra.load_memory(tmp_path)
    assert memory["stats"]["fix_docs_index"]["streak"] == 2
    assert memory["stats"]["fix_docs_index"]["contexts"]["docs/README.md"]["streak"] == 2
    assert memory["blocked"][0]["failures"] == 2
    assert memory["blocked"][0]["cooldown_minutes"] == ra.COOLDOWN_MINUTES
    summary = ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path)
    assert summary["per_kind"]["fix_docs_index"]["streak"] == 0
    assert summary["per_kind"]["fix_docs_index"]["contexts"]["docs/README.md"]["streak"] == 0
    assert summary["per_kind"]["fix_docs_index"]["confidence"] == pytest.approx(3 / 5)
    assert summary["blocked"] == []
    assert ra.kind_confidence(0) == 0.0
    assert ra.kind_confidence(2) == pytest.approx(0.5)
    assert ra.kind_confidence(10) == pytest.approx(10 / 12)


def test_status_shows_confidence_streak_and_cooldown(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path)
    summary = ra.status(tmp_path)
    row = summary["per_kind"]["fix_docs_index"]
    assert row["tries"] == 2
    assert row["streak"] == 1
    assert row["confidence"] == pytest.approx(0.5)
    assert row["contexts"]["docs/README.md"]["tries"] == 2
    assert row["contexts"]["docs/README.md"]["streak"] == 1
    assert row["recency_rate"] > 0.0
    assert summary["blocked"] == []
    blocked_summary = ra.learn(cand, {"ok": False, "changed": [], "detail": "bad again"}, root=tmp_path)
    blocked = blocked_summary["blocked"][0]
    assert blocked["kind"] == "fix_docs_index"
    assert blocked["failures"] == 2
    assert blocked["cooldown_minutes"] == ra.COOLDOWN_MINUTES
    assert blocked["cooling"] is True
    assert blocked["retry_in_s"] > 0
    assert blocked["until"].endswith("Z")
    assert blocked_summary["per_kind"]["fix_docs_index"]["streak"] == 2


def test_probe_failure_extends_the_cooldown_and_success_clears_it(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": False, "changed": [], "detail": "1"}, root=tmp_path)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "2"}, root=tmp_path)
    first = ra.status(tmp_path)["blocked"][0]
    assert first["cooldown_minutes"] == ra.COOLDOWN_MINUTES
    probe = dict(cand)
    probe["probe"] = True
    summary = ra.learn(probe, {"ok": False, "changed": [], "detail": "3"}, root=tmp_path)
    second = summary["blocked"][0]
    assert second["failures"] == 3
    assert second["cooldown_minutes"] == ra.COOLDOWN_MINUTES * 2
    assert second["until"] > first["until"]
    assert summary["per_kind"]["fix_docs_index"]["streak"] == 3
    cleared = ra.learn(probe, {"ok": True, "changed": [], "detail": "fixed"}, root=tmp_path)
    assert cleared["blocked"] == []
    assert cleared["per_kind"]["fix_docs_index"]["streak"] == 0
    assert cleared["per_kind"]["fix_docs_index"]["contexts"]["docs/README.md"]["streak"] == 0


def _blocked_memory(kind: str, context: str, until: str) -> dict:
    memory = ra._fresh_memory()
    memory["stats"][kind] = {
        "wins": 4,
        "losses": 2,
        "tries": 6,
        "streak": 2,
        "last": "2026-12-29T19:00:00Z",
        "contexts": {
            context: {"wins": 4, "losses": 2, "tries": 6, "streak": 2, "last": "2026-12-29T19:00:00Z"}
        },
    }
    memory["history"] = [
        {"ts": f"2026-12-29T18:0{i}:00Z", "kind": kind, "context": context, "title": kind, "score": 0.6, "ok": True, "detail": "ok"}
        for i in range(4)
    ] + [
        {"ts": "2026-12-29T19:00:00Z", "kind": kind, "context": context, "title": kind, "score": 0.6, "ok": False, "detail": "bad"},
        {"ts": "2026-12-29T19:05:00Z", "kind": kind, "context": context, "title": kind, "score": 0.6, "ok": False, "detail": "bad"},
    ]
    memory["blocked"] = [
        {
            "kind": kind,
            "context": context,
            "failures": 2,
            "since": "2026-12-29T19:00:00Z",
            "until": until,
            "cooldown_minutes": ra.COOLDOWN_MINUTES,
        }
    ]
    return memory


def test_blocked_action_cools_down_then_probes_with_a_lower_score() -> None:
    memory = _blocked_memory("fix_version_consistency", "version-files", "2026-12-29T19:30:00Z")
    observation = _observation("version_consistency")
    candidates = ra.decide(observation, memory=memory)
    top = candidates[0]
    assert top["kind"] == "fix_version_consistency"
    cooling = ra._select_candidate(candidates, memory, now=ra._parse_iso("2026-12-29T19:10:00Z"))
    assert all(item["kind"] != "fix_version_consistency" for item in cooling)
    assert cooling[0]["kind"] == "refresh_manifests"
    later = ra._select_candidate(candidates, memory, now=ra._parse_iso("2026-12-29T19:31:00Z"))
    probe = next(item for item in later if item["kind"] == "fix_version_consistency")
    assert probe["probe"] is True
    assert probe["score"] == pytest.approx(top["score"] * ra.PROBE_FACTOR)
    assert later[0]["kind"] == "fix_version_consistency"


def test_blocked_top_explores_the_next_best_action(repo: Path, monkeypatch) -> None:
    observation = _observation("docs_index")
    now = ra._now_utc()
    memory = ra._fresh_memory()
    memory["blocked"] = [
        {
            "kind": "fix_docs_index",
            "context": "docs/README.md",
            "failures": 2,
            "since": ra._iso(now),
            "until": ra._iso(now + timedelta(minutes=ra.COOLDOWN_MINUTES)),
        }
    ]
    ra.save_memory(memory, repo)
    monkeypatch.setattr(ra, "observe", lambda root=None, options=None: observation)
    report = ra.run_cycle({"root": repo, "dryRun": True, "ci": False})
    assert report["candidates"][0]["kind"] == "fix_docs_index"
    assert report["chosen"]["kind"] == "refresh_manifests"
    assert report["chosen"]["title"] == "Verify data manifests"
    assert report["chosen"]["explore"] is True
    assert report["chosen"]["reason"].startswith("explore: top action blocked; ")
    assert ra.load_memory(repo)["blocked"][0]["kind"] == "fix_docs_index"


def test_cycle_probes_an_expired_block_and_clears_it_on_success(repo: Path, monkeypatch) -> None:
    observation = _observation("version_consistency")
    now = ra._now_utc()
    memory = _blocked_memory(
        "fix_version_consistency",
        "version-files",
        ra._iso(now - timedelta(minutes=5)),
    )
    ra.save_memory(memory, repo)
    monkeypatch.setattr(ra, "observe", lambda root=None, options=None: observation)
    calls: list[tuple[str, bool]] = []

    def fake_act(candidate, options=None):
        calls.append((candidate["kind"], bool(candidate.get("probe"))))
        return {"ok": True, "changed": [], "detail": "probe worked"}

    monkeypatch.setattr(ra, "act", fake_act)
    report = ra.run_cycle({"root": repo, "ci": False})
    assert report["chosen"]["kind"] == "fix_version_consistency"
    assert report["chosen"]["probe"] is True
    assert calls == [("fix_version_consistency", True)]
    saved = ra.load_memory(repo)
    assert saved["blocked"] == []
    assert saved["stats"]["fix_version_consistency"]["streak"] == 0
    assert saved["history"][-1]["probe"] is True
    assert saved["history"][-1]["ok"] is True


def test_memory_health_detects_problems_and_repair_memory_fixes_them(repo: Path) -> None:
    path = repo / ".agent" / "memory.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "version": 0,
                "stats": {"fix_docs_index": {"wins": 2, "losses": 0, "tries": 5, "streak": -1}},
                "blocked": [
                    {
                        "kind": "fix_docs_index",
                        "context": "docs/README.md",
                        "failures": 1,
                        "since": "2026-12-29T19:00:00Z",
                    }
                ],
                "history": [{"ts": "2026-12-29T19:00:00Z", "kind": "fix_docs_index", "ok": True}] * 205,
                "idle_cycles": -3,
            }
        ),
        encoding="utf-8",
    )
    (repo / ".agent" / "memory.json.tmp").write_text("stale", encoding="utf-8")
    health = ra._memory_health(repo)
    assert health["ok"] is False
    assert "tmp left over" in health["detail"]
    chosen = ra.decide(_observation("memory_health"))[0]
    assert chosen["kind"] == "repair_memory"
    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == [".agent/memory.json", ".agent/memory.json.tmp"]
    assert (repo / ".agent" / "memory.json.tmp").exists()
    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert set(result["changed"]) == {".agent/memory.json", ".agent/memory.json.tmp"}
    assert not (repo / ".agent" / "memory.json.tmp").exists()
    fixed = json.loads(path.read_text(encoding="utf-8"))
    assert fixed["version"] == 1
    assert fixed["stats"]["fix_docs_index"]["tries"] == 2
    assert fixed["stats"]["fix_docs_index"]["streak"] == 0
    assert fixed["blocked"] == []
    assert len(fixed["history"]) == ra.HISTORY_CAP
    assert fixed["idle_cycles"] == 0
    assert ra._memory_health(repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []


def test_repair_memory_refuses_unreadable_memory(repo: Path) -> None:
    path = repo / ".agent" / "memory.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert ra._memory_health(repo)["ok"] is False
    result = ra.act({"kind": "repair_memory", "context": ".agent/memory.json"}, {"root": repo})
    assert result["ok"] is False
    assert "unreadable" in result["detail"]
    assert path.read_text(encoding="utf-8") == "{not json"


def test_memory_health_passes_after_a_real_cycle(repo: Path) -> None:
    ra.run_cycle({"root": repo, "ci": False})
    assert ra._memory_health(repo)["ok"] is True
    memory = ra.load_memory(repo)
    assert memory["stats"]["refresh_manifests"]["contexts"]["data"]["tries"] == 1
    assert memory["history"][-1]["ok"] is True


def test_workflow_hygiene_check_catches_a_bad_workflow(repo: Path) -> None:
    workflow = repo / ".github" / "workflows" / "bad.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(
        "name: bad\non: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n",
        encoding="utf-8",
    )
    check = ra._check_command("workflow_hygiene", "tools/check_workflow_hygiene.py", repo)
    assert check["ok"] is False
    assert "timeout-minutes" in check["detail"] or "persist-credentials" in check["detail"]
    observation = ra.observe(repo, {"ci": False})
    hygiene = next(item for item in observation["checks"] if item["name"] == "workflow_hygiene")
    assert hygiene["ok"] is False
    assert any("workflow_hygiene" in error for error in observation["errors"])


def test_file_fingerprint_counts_rows_in_one_pass(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text("date,close\n2026-01-01,1.0\n\n2026-01-02,2.0", encoding="utf-8")
    digest, size, rows = ra._file_fingerprint(path)
    assert digest == _sha256(path)
    assert size == path.stat().st_size
    assert rows == 2
    cache: dict[str, tuple[str, int, int]] = {}
    ra._file_fingerprint(path, cache)
    assert str(path) in cache


def test_manifest_scan_hashes_each_file_once(repo: Path, monkeypatch) -> None:
    calls: list[Path] = []
    real = ra._file_fingerprint

    def counting(path, cache=None):
        if cache is None or str(path) not in cache:
            calls.append(Path(path).resolve())
        return real(path, cache)

    monkeypatch.setattr(ra, "_file_fingerprint", counting)
    state = ra._manifest_state(repo)
    assert state["problems"] == []
    assert state["manifests"] == 1 and state["datasets"] == 1
    csv_path = (repo / "data" / "macro" / "X_1d.csv").resolve()
    assert calls.count(csv_path) == 1


def test_fallbacks_offer_verify_actions_when_all_checks_pass(repo: Path) -> None:
    observation = ra.observe(repo, {"ci": False})
    candidates = ra.decide(observation, memory=ra._fresh_memory())
    assert [item["kind"] for item in candidates] == [
        "refresh_manifests",
        "fix_docs_index",
        "repair_memory",
        "fix_gitignore",
        "verify_installer_files",
        "verify_frontend_lock",
        "verify_action_pins",
        "verify_ruff",
        "verify_workflow_refs",
        "verify_installer_script",
        "verify_attribution",
        "verify_oos_validation",
        "verify_strategy_audit",
        "verify_nested_walk_forward",
    ]
    assert [item["title"] for item in candidates] == [
        "Verify data manifests",
        "Verify docs index",
        "Verify agent memory",
        "Verify gitignore rules",
        "Verify installer bundle files",
        "Verify frontend lock",
        "Verify action pins",
        "Verify ruff lint",
        "Verify workflow references",
        "Verify installer script paths",
        "Verify commit attribution",
        "Verify out-of-sample validation",
        "Verify strategy audit",
        "Verify nested walk-forward",
    ]
    for candidate in candidates:
        result = ra.act(candidate, {"root": repo})
        assert result["ok"] is True
        assert result["changed"] == []


def test_cli_status_shows_confidence_streak_and_retry(repo: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": False, "changed": [], "detail": "1"}, root=repo)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "2"}, root=repo)
    done = _cli("status", "--root", str(repo))
    assert done.returncode == 0, done.stderr
    assert "confidence 50%" in done.stdout
    assert "streak 2" in done.stdout
    assert "retry in" in done.stdout


# --------------------------------------------------------------------------- #
# round 0.27.0: scope recency, exploration rotation, gitignore hygiene
# --------------------------------------------------------------------------- #


def _history_row(kind: str, context: str, ok: bool, index: int = 0) -> dict:
    return {
        "ts": f"2026-12-29T19:0{index}:00Z",
        "kind": kind,
        "context": context,
        "title": kind,
        "score": 0.3,
        "ok": ok,
        "detail": "test",
    }


def test_scope_recency_reacts_faster_than_kind_recency(tmp_path: Path) -> None:
    memory = ra._fresh_memory()
    good = _candidate("refresh_manifests", "data")
    bad = _candidate("refresh_manifests", "docs")
    for _ in range(4):
        ra.learn(good, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path, memory=memory)
    for _ in range(2):
        ra.learn(bad, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path, memory=memory)
    kind_recent = ra.recency_rate("refresh_manifests", memory)
    scope_recent = ra.recency_rate("refresh_manifests", memory, context="docs")
    assert scope_recent < kind_recent
    assert ra.recency_rate("refresh_manifests", memory, context="never") == pytest.approx(
        ra.context_rate("refresh_manifests", "never", memory)
    )
    assert ra.effective_rate("refresh_manifests", "docs", memory) < ra.effective_rate(
        "refresh_manifests", "data", memory
    )


def test_status_shows_context_confidence_and_scope_recency(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    for _ in range(2):
        ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path)
    summary = ra.status(tmp_path)
    ctx = summary["per_kind"]["fix_docs_index"]["contexts"]["docs/README.md"]
    assert ctx["confidence"] == pytest.approx(2 / 4)
    assert ctx["recency_rate"] == pytest.approx(2.75 / 3.75)
    prior = 2.75 / 3.75
    assert ctx["rate"] == pytest.approx((2 + 2 * prior) / 4)


def test_explore_rotates_to_the_longest_waiting_alternative() -> None:
    memory = ra._fresh_memory()
    memory["history"] = [_history_row("refresh_manifests", "data", True)]
    candidates = ra.decide(_observation(), memory=memory)
    selected = ra._select_candidate(candidates, memory)
    assert selected[0]["kind"] == "fix_docs_index"
    assert selected[0]["explore"] is True
    assert selected[0]["reason"].startswith("explore: ")
    assert selected[1]["kind"] == "refresh_manifests"

    memory["history"] = [
        _history_row("refresh_manifests", "data", True, 0),
        _history_row("fix_docs_index", "docs/README.md", True, 1),
    ]
    selected = ra._select_candidate(candidates, memory)
    assert selected[0]["kind"] == "refresh_manifests"
    assert "explore" not in selected[0]

    memory["history"] = [
        _history_row("refresh_manifests", "data", True, 0),
        _history_row("fix_docs_index", "docs/README.md", True, 1),
        _history_row("refresh_manifests", "data", True, 2),
    ]
    selected = ra._select_candidate(candidates, memory)
    assert selected[0]["kind"] == "repair_memory"
    assert selected[0]["explore"] is True

    memory["history"] = [
        _history_row("refresh_manifests", "data", True, 0),
        _history_row("refresh_manifests", "data", False, 1),
    ]
    selected = ra._select_candidate(candidates, memory)
    assert selected[0]["kind"] == "refresh_manifests"
    assert "explore" not in selected[0]


def test_explore_skips_alternatives_below_the_floor() -> None:
    memory = ra._fresh_memory()
    memory["history"] = [_history_row("fix_version_consistency", "version-files", True)]
    top = ra._candidate("fix_version_consistency", "version-files", "Sync version spots", "r", 0.95, "e", memory)
    low = ra._candidate("fix_gitignore", ".gitignore", "Verify gitignore rules", "r", 0.15, "e", memory)
    top["score"] = 1.0
    low["score"] = 0.2
    selected = ra._select_candidate([top, low], memory)
    assert selected[0]["kind"] == "fix_version_consistency"
    assert "explore" not in selected[0]


def test_cycle_explores_and_records_the_explore_flag(repo: Path, monkeypatch) -> None:
    observation = ra.observe(repo, {"ci": False})
    monkeypatch.setattr(ra, "observe", lambda root=None, options=None: observation)
    first = ra.run_cycle({"root": repo, "ci": False})
    assert first["chosen"]["kind"] == "refresh_manifests"
    assert "explore" not in first["chosen"]
    second = ra.run_cycle({"root": repo, "ci": False})
    assert second["chosen"]["kind"] == "fix_docs_index"
    assert second["chosen"]["explore"] is True
    assert second["report_line"] == "agent: Verify docs index · hit rate 100% (2/2) · 0 blocked"
    saved = ra.load_memory(repo)
    assert saved["history"][-1]["explore"] is True
    assert saved["history"][-1]["kind"] == "fix_docs_index"


def test_gitignore_hygiene_check_and_fix_gitignore(repo: Path) -> None:
    ignore = repo / ".gitignore"
    original = ignore.read_text(encoding="utf-8")
    stripped = (
        "\n".join(
            line
            for line in original.splitlines()
            if line.strip() not in ra.REQUIRED_IGNORE_PATTERNS
        ).rstrip("\n")
        + "\n"
    )
    ignore.write_text(stripped, encoding="utf-8")
    _git(repo, "add", "-A")
    check = ra._check_gitignore(repo)
    assert check["ok"] is False
    assert "missing patterns" in check["detail"]
    observation = ra.observe(repo, {"ci": False})
    hygiene = next(item for item in observation["checks"] if item["name"] == "gitignore_hygiene")
    assert hygiene["ok"] is False
    assert observation["summary"]["failed"] == ["gitignore_hygiene"]
    chosen = ra.decide(observation, memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_gitignore"
    assert chosen["title"] == "Fix gitignore rules"

    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == [".gitignore"]
    assert ignore.read_text(encoding="utf-8") == stripped

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == [".gitignore"]
    fixed = ignore.read_text(encoding="utf-8")
    for pattern in ra.REQUIRED_IGNORE_PATTERNS:
        assert pattern in fixed.splitlines()
    assert "# Repo agent: temp files, memory archives and local downloads." in fixed
    assert ra._check_gitignore(repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []


def test_fix_gitignore_refuses_tracked_generated_files(repo: Path) -> None:
    (repo / "debug.log").write_text("log\n", encoding="utf-8")
    _git(repo, "add", "-f", "debug.log")
    check = ra._check_gitignore(repo)
    assert check["ok"] is False
    assert "tracked generated files" in check["detail"]
    assert "debug.log" in check["detail"]
    result = ra.act({"kind": "fix_gitignore", "context": ".gitignore"}, {"root": repo})
    assert result["ok"] is False
    assert "git rm --cached" in result["detail"]
    assert (repo / "debug.log").exists()


def test_observe_runs_ci_and_deps_inside_the_pool(repo: Path, monkeypatch) -> None:
    calls: list[str] = []
    real_ci = ra._ci_signal
    real_deps = ra._deps_signal

    def fake_ci(root, options):
        calls.append("ci")
        return real_ci(root, options)

    def fake_deps(root):
        calls.append("deps")
        return real_deps(root)

    monkeypatch.setattr(ra, "_ci_signal", fake_ci)
    monkeypatch.setattr(ra, "_deps_signal", fake_deps)
    observation = ra.observe(repo, {"ci": False})
    assert sorted(calls) == ["ci", "deps"]
    assert observation["summary"]["checks_total"] == 23
    assert observation["summary"]["checks_ok"] == 23
    assert observation["summary"]["failed"] == []
    assert observation["ci"]["state"] == "unknown"
    assert observation["deps"]["manifest"].startswith("requirements.txt")
    assert observation["git"]["available"] is True
    assert observation["git"]["branch"] in {"master", "main"}
    assert observation["git"]["head"] == ""
    assert observation["git"]["dirty"] >= 1
    assert observation["git"]["ahead"] == 0 and observation["git"]["behind"] == 0


# --------------------------------------------------------------------------- #
# round 0.28.0: win streak momentum, decaying probes, docs links and workflow fix
# --------------------------------------------------------------------------- #


def test_win_streak_momentum_and_status(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    memory = ra._fresh_memory()
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == 0.0
    ra.learn(cand, {"ok": True, "changed": [], "detail": "1"}, root=tmp_path, memory=memory)
    assert memory["stats"]["fix_docs_index"]["win_streak"] == 1
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == 0.0
    ra.learn(cand, {"ok": True, "changed": [], "detail": "2"}, root=tmp_path, memory=memory)
    assert memory["stats"]["fix_docs_index"]["win_streak"] == 2
    assert memory["stats"]["fix_docs_index"]["contexts"]["docs/README.md"]["win_streak"] == 2
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == pytest.approx(0.02)
    ra.learn(cand, {"ok": True, "changed": [], "detail": "3"}, root=tmp_path, memory=memory)
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == pytest.approx(0.04)
    blend = (
        ra.CONTEXT_RATE_WEIGHT * ra.context_rate("fix_docs_index", "docs/README.md", memory)
        + ra.KIND_RECENCY_WEIGHT * ra.recency_rate("fix_docs_index", memory)
        + ra.SCOPE_RECENCY_WEIGHT * ra.recency_rate("fix_docs_index", memory, context="docs/README.md")
    )
    assert ra.effective_rate("fix_docs_index", "docs/README.md", memory) == pytest.approx(
        min(1.0, blend + 0.04)
    )
    summary = ra.status(tmp_path)
    assert summary["per_kind"]["fix_docs_index"]["win_streak"] == 3
    assert summary["per_kind"]["fix_docs_index"]["contexts"]["docs/README.md"]["win_streak"] == 3
    normalized = ra._normalize_memory(
        {"stats": {"fix_docs_index": {"wins": 2, "losses": 0, "win_streak": 2}}}
    )
    assert normalized["stats"]["fix_docs_index"]["win_streak"] == 2
    ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path, memory=memory)
    assert memory["stats"]["fix_docs_index"]["win_streak"] == 0
    assert memory["stats"]["fix_docs_index"]["contexts"]["docs/README.md"]["win_streak"] == 0
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == 0.0


def test_probe_factor_decays_with_failures() -> None:
    assert ra.probe_factor(2) == pytest.approx(ra.PROBE_FACTOR)
    assert ra.probe_factor(3) == pytest.approx(0.6 * 0.7)
    assert ra.probe_factor(4) == pytest.approx(0.6 * 0.7 * 0.7)
    assert ra.probe_factor(20) == pytest.approx(ra.PROBE_FLOOR)
    memory = _blocked_memory("fix_version_consistency", "version-files", "2026-12-29T19:00:00Z")
    memory["blocked"][0]["failures"] = 4
    candidates = ra.decide(_observation("version_consistency"), memory=memory)
    top = candidates[0]
    later = ra._select_candidate(candidates, memory, now=ra._parse_iso("2026-12-29T19:31:00Z"))
    probe = next(item for item in later if item["kind"] == "fix_version_consistency")
    assert probe["probe"] is True
    assert probe["probe_factor"] == pytest.approx(0.6 * 0.7 * 0.7)
    assert probe["score"] == pytest.approx(top["score"] * 0.6 * 0.7 * 0.7)


def test_fix_docs_links_repairs_moved_doc_and_refuses_unknown(repo: Path) -> None:
    (repo / "docs" / "A.md").rename(repo / "docs" / "research" / "A.md")
    _git(repo, "add", "-A")
    check = ra._check_docs_links(repo)
    assert check["ok"] is False
    assert "(moved?)" in check["detail"]
    assert "docs/README.md -> A.md" in check["detail"]
    chosen = ra.decide(_observation("docs_links"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_docs_links"
    assert chosen["title"] == "Fix docs links"

    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == ["docs/README.md"]
    assert "- [A.md](A.md) - Doc A" in (repo / "docs" / "README.md").read_text(encoding="utf-8")

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["docs/README.md"]
    fixed = (repo / "docs" / "README.md").read_text(encoding="utf-8")
    assert "- [A.md](research/A.md) - Doc A" in fixed
    assert ra._check_docs_links(repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []

    (repo / "docs" / "B.md").write_text("# B\n\n[gone](missing.md)\n", encoding="utf-8")
    _git(repo, "add", "-A")
    refused = ra.act(chosen, {"root": repo})
    assert refused["ok"] is False
    assert "cannot fix" in refused["detail"]
    assert "[gone](missing.md)" in (repo / "docs" / "B.md").read_text(encoding="utf-8")


def test_fix_workflow_hygiene_adds_timeout_and_persist_credentials(repo: Path) -> None:
    workflow = repo / ".github" / "workflows" / "bad.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(
        "name: bad\non: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n",
        encoding="utf-8",
    )
    check = ra._check_command("workflow_hygiene", "tools/check_workflow_hygiene.py", repo)
    assert check["ok"] is False
    chosen = ra.decide(_observation("workflow_hygiene"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_workflow_hygiene"
    assert chosen["title"] == "Fix workflow hygiene"

    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == [".github/workflows/bad.yml"]
    assert "timeout-minutes" not in workflow.read_text(encoding="utf-8")

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == [".github/workflows/bad.yml"]
    fixed = workflow.read_text(encoding="utf-8").splitlines()
    assert "    timeout-minutes: 30" in fixed
    assert "        with:" in fixed
    assert "          persist-credentials: false" in fixed
    assert ra._check_command("workflow_hygiene", "tools/check_workflow_hygiene.py", repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []


def test_fix_workflow_hygiene_refuses_missing_actionlint(repo: Path) -> None:
    workflow = repo / ".github" / "workflows" / "gate.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    text = (
        "name: gate\non: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n"
        "    timeout-minutes: 20\n    steps:\n"
        "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
        "        with:\n          persist-credentials: false\n"
        "      - run: python3 tools/check_action_pins.py\n"
    )
    workflow.write_text(text, encoding="utf-8")
    assert ra._check_command("workflow_hygiene", "tools/check_workflow_hygiene.py", repo)["ok"] is False
    result = ra.act({"kind": "fix_workflow_hygiene", "context": ".github/workflows"}, {"root": repo})
    assert result["ok"] is False
    assert "actionlint" in result["detail"]
    assert workflow.read_text(encoding="utf-8") == text


def test_fix_workflow_hygiene_keeps_token_when_workflow_pushes(repo: Path) -> None:
    workflow = repo / ".github" / "workflows" / "push.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(
        "name: push\non: push\njobs:\n  build:\n    runs-on: ubuntu-latest\n    steps:\n"
        "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
        "      - run: git push origin main\n",
        encoding="utf-8",
    )
    result = ra.act({"kind": "fix_workflow_hygiene", "context": ".github/workflows"}, {"root": repo})
    assert result["ok"] is True
    fixed = workflow.read_text(encoding="utf-8")
    assert "    timeout-minutes: 30" in fixed.splitlines()
    assert "persist-credentials" not in fixed
    assert ra._check_command("workflow_hygiene", "tools/check_workflow_hygiene.py", repo)["ok"] is True


# --------------------------------------------------------------------------- #
# round 0.29.0: frontend English and requirements checks, CHANGELOG top rule,
# UCB exploration bonus and git branch signal
# --------------------------------------------------------------------------- #


def test_ucb_exploration_prefers_untried_kind_when_close() -> None:
    memory = ra._fresh_memory()
    memory["stats"]["refresh_manifests"] = {"wins": 12, "losses": 0, "tries": 12}
    tried = _candidate("refresh_manifests", "data", 0.35)
    fresh = _candidate("fix_docs_index", "docs/README.md", 0.25)
    tried["score"] = 0.32
    fresh["score"] = 0.28
    assert ra._total_tries(memory) == 12
    assert ra._kind_tries("refresh_manifests", memory) == 12
    assert ra._kind_tries("fix_docs_index", memory) == 0
    assert ra.exploration_bonus("refresh_manifests", memory) == pytest.approx(
        ra.EXPLORE_BONUS_WEIGHT * math.sqrt(math.log(13) / 13)
    )
    assert ra.exploration_bonus("fix_docs_index", memory) == pytest.approx(
        ra.EXPLORE_BONUS_WEIGHT * math.sqrt(math.log(13))
    )
    selected = ra._select_candidate([tried, fresh], memory)
    assert selected[0]["kind"] == "fix_docs_index"
    assert selected[0]["rank"] == pytest.approx(0.28 + ra.exploration_bonus("fix_docs_index", memory))
    assert selected[0]["explore"] is True
    assert selected[0]["reason"].startswith("explore: ")
    assert selected[1]["rank"] == pytest.approx(0.32 + ra.exploration_bonus("refresh_manifests", memory))
    assert "explore" not in selected[1]
    assert "rank" not in ra.decide(_observation(), memory=memory)[0]

    empty = ra._fresh_memory()
    assert ra.exploration_bonus("fix_docs_index", empty) == 0.0
    ranked = ra._select_candidate([tried, fresh], empty)
    assert ranked[0]["kind"] == "refresh_manifests"
    assert ranked[0]["rank"] == pytest.approx(0.32)
    assert "explore" not in ranked[0]


def test_changelog_top_version_must_be_current(repo: Path) -> None:
    changelog = repo / "CHANGELOG.md"
    original = changelog.read_text(encoding="utf-8")
    assert ra._changelog_top_version(original) == __version__
    changelog.write_text("## 9.9.9 - 2026-12-30\n\n- newer draft\n\n" + original, encoding="utf-8")
    assert ra._changelog_top_version(changelog.read_text(encoding="utf-8")) == "9.9.9"
    spots = {spot["name"]: spot for spot in ra.version_spots(repo)}
    assert spots["CHANGELOG.md"]["ok"] is False
    assert spots["CHANGELOG.md"]["found"] == "9.9.9"
    ok, detail = ra._version_detail(list(spots.values()))
    assert ok is False
    assert "CHANGELOG.md=9.9.9" in detail
    result = ra.act({"kind": "fix_version_consistency", "context": "version-files"}, {"root": repo})
    assert result["ok"] is False
    assert "CHANGELOG.md" in result["detail"]
    assert changelog.read_text(encoding="utf-8").startswith("## 9.9.9")


def test_frontend_english_check_catches_spanish_copy(repo: Path) -> None:
    source = repo / "frontend" / "src"
    assert ra._check_frontend_english(repo)["ok"] is True
    (source / "__tests__").mkdir(parents=True, exist_ok=True)
    (source / "__tests__" / "copy.test.ts").write_text("// abrir la ventana\n", encoding="utf-8")
    assert ra._check_frontend_english(repo)["ok"] is True
    (source / "panel.tsx").write_text("export const label = 'Abrir ventana';\n", encoding="utf-8")
    check = ra._check_frontend_english(repo)
    assert check["ok"] is False
    assert "panel.tsx:1: Abrir" in check["detail"]
    (source / "panel.tsx").write_text("export const label = 'Open window';\n", encoding="utf-8")
    check = ra._check_frontend_english(repo)
    assert check["ok"] is True
    assert "1 frontend files checked" in check["detail"]
    (repo / "tests" / "test_frontend_english.py").unlink()
    broken = ra._check_frontend_english(repo)
    assert broken["ok"] is False
    assert "no BANNED pattern" in broken["detail"]


def test_requirements_sync_check_catches_drift(repo: Path, tmp_path: Path) -> None:
    check = ra._check_requirements_sync(repo)
    assert check["ok"] is True
    assert "6 pyproject dependencies pinned with sha256 hashes" in check["detail"]
    assert ra._check_requirements_sync(tmp_path)["ok"] is True
    requirements = repo / "requirements.txt"
    original = requirements.read_text(encoding="utf-8")
    requirements.write_text(original.replace("fastapi==0.165.1", "fastapi==0.100.0"), encoding="utf-8")
    low = ra._check_requirements_sync(repo)
    assert low["ok"] is False
    assert "fastapi pin 0.100.0 is below pyproject minimum 0.115" in low["detail"]
    lines = [line for line in original.splitlines() if not line.startswith("tzdata==")]
    requirements.write_text("\n".join(lines) + "\n", encoding="utf-8")
    missing = ra._check_requirements_sync(repo)
    assert missing["ok"] is False
    assert "tzdata is not pinned in requirements.txt" in missing["detail"]
    requirements.write_text(
        "fastapi==0.165.1\nuvicorn==0.55.0\npydantic==2.14.4\n"
        "numpy==2.5.5\npandas==3.1.2\ntzdata==2026.6\n",
        encoding="utf-8",
    )
    no_hash = ra._check_requirements_sync(repo)
    assert no_hash["ok"] is False
    assert "fastapi pin has no sha256 hash" in no_hash["detail"]


def test_git_signal_reports_missing_repo(tmp_path: Path) -> None:
    signal = ra._git_signal(tmp_path)
    assert signal["available"] is False
    assert signal["branch"] == "" and signal["head"] == "" and signal["dirty"] == 0
    assert signal["ahead"] == 0 and signal["behind"] == 0


# --------------------------------------------------------------------------- #
# round 0.30.0: installer bundle check, CHANGELOG links, time-aware recency
# --------------------------------------------------------------------------- #


def test_installer_files_check_catches_missing_bundle_file(repo: Path) -> None:
    assert ra._check_installer_files(repo)["ok"] is True
    spec = repo / "installer" / "ezur.spec"
    spec.write_text(
        "DATAS = [\n"
        '    (str(ROOT / "frontend" / "dist"), "frontend/dist"),\n'
        '    (str(ROOT / "CHANGELOG.md"), "."),\n'
        '    (str(ROOT / "README.md"), "."),\n'
        "]\n",
        encoding="utf-8",
    )
    check = ra._check_installer_files(repo)
    assert check["ok"] is True
    assert check["detail"] == "2 bundled paths exist; 1 generated path skipped"
    spec.write_text(
        "DATAS = [\n"
        '    (str(ROOT / "CHANGELOG.md"), "."),\n'
        '    (str(ROOT / "docs" / "research" / "round-9.9.9-report.json"), "docs/research"),\n'
        "]\n",
        encoding="utf-8",
    )
    broken = ra._check_installer_files(repo)
    assert broken["ok"] is False
    assert "docs/research/round-9.9.9-report.json" in broken["detail"]
    spec.unlink()
    assert ra._check_installer_files(repo)["ok"] is True


def test_docs_links_check_includes_changelog(repo: Path) -> None:
    changelog = repo / "CHANGELOG.md"
    original = changelog.read_text(encoding="utf-8")
    changelog.write_text(original + "\nSee [A](A.md).\n", encoding="utf-8")
    check = ra._check_docs_links(repo)
    assert check["ok"] is False
    assert "CHANGELOG.md -> A.md (moved?)" in check["detail"]
    result = ra.act({"kind": "fix_docs_links", "context": "markdown-links"}, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["CHANGELOG.md"]
    assert "[A](docs/A.md)" in changelog.read_text(encoding="utf-8")
    assert ra._check_docs_links(repo)["ok"] is True
    changelog.write_text(original + "\nSee [gone](missing.md).\n", encoding="utf-8")
    refused = ra.act({"kind": "fix_docs_links", "context": "markdown-links"}, {"root": repo})
    assert refused["ok"] is False
    assert "CHANGELOG.md -> missing.md" in refused["detail"]
    assert "[gone](missing.md)" in changelog.read_text(encoding="utf-8")


def test_time_aware_recency_decays_older_outcomes() -> None:
    memory = ra._fresh_memory()
    newest = "2026-12-30T00:00:00Z"
    memory["history"] = [
        {"ts": "2026-12-28T00:00:00Z", "kind": "fix_docs_index", "context": "docs/README.md", "ok": False, "detail": "old loss"},
        {"ts": newest, "kind": "fix_docs_index", "context": "docs/README.md", "ok": True, "detail": "new win"},
    ]
    two_days_old = 0.75 * 0.5 ** (48 / ra.RECENCY_HALF_LIFE_HOURS)
    assert ra.recency_rate("fix_docs_index", memory) == pytest.approx((1.0 + 1.0) / (1.0 + two_days_old + 2.0))
    memory["history"][0]["ts"] = newest
    fresh = ra.recency_rate("fix_docs_index", memory)
    assert fresh == pytest.approx((1.0 + 1.0) / (1.0 + 0.75 + 2.0))
    memory["history"] = [
        {"ts": "2026-12-27T00:00:00Z", "kind": "fix_docs_index", "context": "docs/README.md", "ok": True, "detail": "stale win"},
        {"ts": newest, "kind": "refresh_manifests", "context": "data", "ok": True, "detail": "other kind"},
    ]
    stale = ra.recency_rate("fix_docs_index", memory)
    assert stale == pytest.approx((0.5 ** (72 / ra.RECENCY_HALF_LIFE_HOURS) + 1.0) / (0.5 ** (72 / ra.RECENCY_HALF_LIFE_HOURS) + 2.0))
    assert stale < fresh


# --------------------------------------------------------------------------- #
# round 0.31.0: installer spec fix action, per-scope UCB bonus, ahead/behind
# --------------------------------------------------------------------------- #


def test_fix_installer_files_rewrites_moved_bundle_path(repo: Path) -> None:
    spec = repo / "installer" / "ezur.spec"
    spec.write_text(
        "DATAS = [\n"
        '    (str(ROOT / "data" / "old" / "X_1d.csv"), "data"),\n'
        '    (str(ROOT / "CHANGELOG.md"), "."),\n'
        "]\n",
        encoding="utf-8",
    )
    check = ra._check_installer_files(repo)
    assert check["ok"] is False
    assert "data/old/X_1d.csv" in check["detail"]
    chosen = ra.decide(_observation("installer_files"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_installer_files"
    assert chosen["title"] == "Fix installer bundle files"
    assert chosen["context"] == "installer/ezur.spec"
    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == ["installer/ezur.spec"]
    assert 'ROOT / "data" / "old" / "X_1d.csv"' in spec.read_text(encoding="utf-8")
    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["installer/ezur.spec"]
    fixed = spec.read_text(encoding="utf-8")
    assert 'ROOT / "data" / "macro" / "X_1d.csv"' in fixed
    assert 'ROOT / "data" / "old" / "X_1d.csv"' not in fixed
    assert ra._check_installer_files(repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []
    assert "bundle paths already exist" in again["detail"]


def test_fix_installer_files_refuses_unknown_and_duplicate_names(repo: Path) -> None:
    spec = repo / "installer" / "ezur.spec"
    spec.write_text(
        'DATAS = [\n    (str(ROOT / "data" / "nope.csv"), "data"),\n]\n',
        encoding="utf-8",
    )
    original = spec.read_text(encoding="utf-8")
    refused = ra.act({"kind": "fix_installer_files", "context": "installer/ezur.spec"}, {"root": repo})
    assert refused["ok"] is False
    assert "cannot fix 1 missing bundle path(s): data/nope.csv" in refused["detail"]
    assert spec.read_text(encoding="utf-8") == original
    (repo / "a").mkdir()
    (repo / "b").mkdir()
    (repo / "a" / "dup.csv").write_text("x\n", encoding="utf-8")
    (repo / "b" / "dup.csv").write_text("x\n", encoding="utf-8")
    spec.write_text(
        'DATAS = [\n    (str(ROOT / "c" / "dup.csv"), "data"),\n]\n',
        encoding="utf-8",
    )
    duplicate = ra.act({"kind": "fix_installer_files", "context": "installer/ezur.spec"}, {"root": repo})
    assert duplicate["ok"] is False
    assert "c/dup.csv (2 matches)" in duplicate["detail"]
    assert 'ROOT / "c" / "dup.csv"' in spec.read_text(encoding="utf-8")


def test_ucb_bonus_prefers_under_tried_scope() -> None:
    memory = ra._fresh_memory()
    memory["stats"]["fix_docs_index"] = {
        "wins": 4,
        "losses": 0,
        "tries": 4,
        "contexts": {
            "docs/README.md": {"wins": 4, "losses": 0, "tries": 4},
            "docs/API.md": {"wins": 0, "losses": 0, "tries": 0},
        },
    }
    assert ra._arm_tries("fix_docs_index", "docs/README.md", memory) == 4
    assert ra._arm_tries("fix_docs_index", "docs/API.md", memory) == 0
    assert ra._arm_tries("fix_docs_index", "docs/other.md", memory) == 4
    assert ra._arm_tries("fix_docs_index", None, memory) == 4
    tried = ra.exploration_bonus("fix_docs_index", memory, "docs/README.md")
    fresh = ra.exploration_bonus("fix_docs_index", memory, "docs/API.md")
    assert fresh == pytest.approx(ra.EXPLORE_BONUS_WEIGHT * math.sqrt(math.log(5)))
    assert tried == pytest.approx(ra.EXPLORE_BONUS_WEIGHT * math.sqrt(math.log(5) / 5))
    assert fresh > tried
    old = _candidate("fix_docs_index", "docs/README.md", 0.25)
    new = _candidate("fix_docs_index", "docs/API.md", 0.25)
    old["score"] = 0.24
    new["score"] = 0.22
    selected = ra._select_candidate([old, new], memory)
    assert selected[0]["context"] == "docs/API.md"
    assert selected[0]["explore"] is True
    assert "explore" not in selected[1]


def test_branch_state_reads_ahead_behind() -> None:
    assert ra._branch_state("master...origin/master [ahead 2, behind 1]") == ("master", 2, 1)
    assert ra._branch_state("main...origin/main [behind 3]") == ("main", 0, 3)
    assert ra._branch_state("feature...origin/feature [ahead 1]") == ("feature", 1, 0)
    assert ra._branch_state("master...origin/master") == ("master", 0, 0)
    assert ra._branch_state("HEAD (no branch)") == ("detached", 0, 0)
    assert ra._branch_state("No commits yet on master") == ("master", 0, 0)


# --------------------------------------------------------------------------- #
# round 0.32.0: API reference check, installer verify fallback, recency prior
# --------------------------------------------------------------------------- #


def test_api_docs_check_catches_missing_route(repo: Path) -> None:
    assert ra._check_api_docs(repo)["ok"] is True
    (repo / "server" / "api.py").write_text(
        '@app.get("/api/health")\n'
        "def health():\n"
        "    pass\n\n"
        '@app.post("/api/new-route")\n'
        "def new_route():\n"
        "    pass\n",
        encoding="utf-8",
    )
    (repo / "server" / "main.py").write_text(
        '@router.delete("/api/from-main")\ndef gone():\n    pass\n',
        encoding="utf-8",
    )
    (repo / "docs" / "API.md").write_text("# API\n\n| GET | `/api/health` | ok |\n", encoding="utf-8")
    check = ra._check_api_docs(repo)
    assert check["ok"] is False
    assert "/api/new-route" in check["detail"]
    assert "/api/from-main" in check["detail"]
    assert "/api/health" not in check["detail"]
    (repo / "docs" / "API.md").write_text(
        "# API\n\n"
        "| GET | `/api/health` | ok |\n"
        "| GET | `/api/new-route` | wrong method |\n"
        "| DELETE | `/api/from-main` | ok |\n",
        encoding="utf-8",
    )
    wrong = ra._check_api_docs(repo)
    assert wrong["ok"] is False
    assert "POST /api/new-route" in wrong["detail"]
    (repo / "docs" / "API.md").write_text(
        "# API\n\n"
        "| GET | `/api/health` | ok |\n"
        "| POST | `/api/new-route` | ok |\n"
        "| DELETE | `/api/from-main` | ok |\n",
        encoding="utf-8",
    )
    check = ra._check_api_docs(repo)
    assert check["ok"] is True
    assert check["detail"] == "3 route method/path pairs documented in docs/API.md"


def test_verify_installer_files_action_reports_the_check(repo: Path) -> None:
    result = ra.act({"kind": "verify_installer_files", "context": "installer/ezur.spec"}, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == []
    assert result["detail"] == "no installer spec"
    spec = repo / "installer" / "ezur.spec"
    spec.write_text(
        'DATAS = [\n'
        '    (str(ROOT / "frontend" / "dist"), "frontend/dist"),\n'
        '    (str(ROOT / "CHANGELOG.md"), "."),\n'
        "]\n",
        encoding="utf-8",
    )
    good = ra.act({"kind": "verify_installer_files", "context": "installer/ezur.spec"}, {"root": repo})
    assert good["ok"] is True
    assert good["detail"] == "1 bundled paths exist; 1 generated path skipped"
    spec.write_text('DATAS = [\n    (str(ROOT / "data" / "gone.csv"), "data"),\n]\n', encoding="utf-8")
    bad = ra.act({"kind": "verify_installer_files", "context": "installer/ezur.spec"}, {"root": repo})
    assert bad["ok"] is False
    assert "installer bundle check failed" in bad["detail"]
    assert "data/gone.csv" in bad["detail"]


def test_context_prior_follows_kind_recency(tmp_path: Path) -> None:
    memory = ra._fresh_memory()
    old = _candidate("fix_docs_index", "docs/old.md")
    for _ in range(4):
        ra.learn(old, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path, memory=memory)
    fresh = _candidate("fix_docs_index", "docs/new.md")
    ra.learn(fresh, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path, memory=memory)
    kind = ra.kind_rate("fix_docs_index", memory)
    recent = ra.recency_rate("fix_docs_index", memory)
    assert recent > kind
    assert ra.context_rate("fix_docs_index", "docs/fresh.md", memory) == pytest.approx(recent)
    assert ra.context_rate("fix_docs_index", "docs/fresh.md", memory) > kind


# --------------------------------------------------------------------------- #
# round 0.33.0: frontend lock check, API method rows, API heading spot, fresh momentum
# --------------------------------------------------------------------------- #


def test_frontend_lock_check_catches_drift(repo: Path) -> None:
    assert ra._check_frontend_lock(repo)["ok"] is True
    assert ra._check_frontend_lock(repo)["detail"] == "14 frontend dependencies match package-lock.json"
    package = repo / "frontend" / "package.json"
    payload = json.loads(package.read_text(encoding="utf-8"))
    payload["dependencies"]["left-pad"] = "^1.3.0"
    package.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    missing = ra._check_frontend_lock(repo)
    assert missing["ok"] is False
    assert "left-pad missing from package-lock.json" in missing["detail"]
    lock = repo / "frontend" / "package-lock.json"
    locked = json.loads(lock.read_text(encoding="utf-8"))
    locked["packages"][""]["dependencies"]["left-pad"] = "^1.2.0"
    lock.write_text(json.dumps(locked, indent=2) + "\n", encoding="utf-8")
    drift = ra._check_frontend_lock(repo)
    assert drift["ok"] is False
    assert "left-pad ^1.2.0 != ^1.3.0" in drift["detail"]
    locked["packages"][""]["dependencies"]["left-pad"] = "^1.3.0"
    lock.write_text(json.dumps(locked, indent=2) + "\n", encoding="utf-8")
    assert ra._check_frontend_lock(repo)["ok"] is True


def test_verify_frontend_lock_action_reports_the_check(repo: Path) -> None:
    candidate = {"kind": "verify_frontend_lock", "context": "frontend/package-lock.json"}
    result = ra.act(candidate, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == []
    assert result["detail"] == "14 frontend dependencies match package-lock.json"
    package = repo / "frontend" / "package.json"
    payload = json.loads(package.read_text(encoding="utf-8"))
    payload["dependencies"]["left-pad"] = "^1.3.0"
    package.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    bad = ra.act(candidate, {"root": repo})
    assert bad["ok"] is False
    assert "frontend lock check failed" in bad["detail"]
    assert "left-pad" in bad["detail"]
    (repo / "frontend" / "package-lock.json").unlink()
    assert ra.act(candidate, {"root": repo})["detail"] == "no frontend lock to check"


def test_version_spots_include_the_api_reference_heading(repo: Path) -> None:
    version = ra._read_version(repo)
    reference = repo / "docs" / "API.md"
    assert "docs/API.md" not in {spot["name"] for spot in ra.version_spots(repo)}
    reference.write_text("# API\n\n## Repo agent (0.0.1)\n\n| GET | `/x` | ok |\n", encoding="utf-8")
    spots = {spot["name"]: spot for spot in ra.version_spots(repo)}
    assert spots["docs/API.md"]["found"] == "0.0.1"
    assert spots["docs/API.md"]["ok"] is False
    result = ra.act({"kind": "fix_version_consistency", "context": "version-files"}, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["docs/API.md"]
    assert reference.read_text(encoding="utf-8").startswith(f"# API\n\n## Repo agent ({version})\n")
    assert ra._version_detail(ra.version_spots(repo))[0] is True
    reference.write_text("# API\n\nNo heading here.\n", encoding="utf-8")
    refused = ra.act({"kind": "fix_version_consistency", "context": "version-files"}, {"root": repo})
    assert refused["ok"] is False
    assert "docs/API.md" in refused["detail"]
    assert "No heading here." in reference.read_text(encoding="utf-8")


def test_momentum_bonus_fades_with_age() -> None:
    memory = ra._fresh_memory()
    memory["stats"]["fix_docs_index"] = {
        "wins": 2,
        "losses": 0,
        "tries": 2,
        "win_streak": 2,
        "contexts": {
            "docs/README.md": {"wins": 2, "losses": 0, "tries": 2, "win_streak": 2},
        },
    }
    memory["history"] = [
        {"ts": "2026-12-29T10:00:00Z", "kind": "fix_docs_index", "context": "docs/README.md", "ok": True},
        {"ts": "2026-12-29T10:01:00Z", "kind": "fix_docs_index", "context": "docs/README.md", "ok": True},
    ]
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == pytest.approx(0.02)
    memory["history"].append({"ts": "2026-12-29T10:30:00Z", "kind": "refresh_manifests", "context": "data", "ok": True})
    assert ra.momentum_bonus("fix_docs_index", "docs/README.md", memory) == pytest.approx(0.02)
    memory["history"].append({"ts": "2026-12-31T10:01:00Z", "kind": "refresh_manifests", "context": "data", "ok": True})
    faded = ra.momentum_bonus("fix_docs_index", "docs/README.md", memory)
    assert faded == pytest.approx(0.02 * (0.5 ** 2))
    assert 0.0 < faded < 0.02

# --------------------------------------------------------------------------- #
# round 0.34.0: action pin check, verify fallback, blocked-top explore, recent window
# --------------------------------------------------------------------------- #


def test_action_pins_check_catches_unpinned_and_bad_label(repo: Path) -> None:
    assert ra._check_action_pins(repo)["detail"] == "no workflow files to check"
    workflows = repo / ".github" / "workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    workflow = workflows / "ci.yml"
    workflow.write_text(
        "name: ci\n"
        "jobs:\n"
        "  build:\n"
        "    steps:\n"
        f"      - uses: actions/checkout@{'a' * 40} # v4.2.2\n"
        "      - uses: actions/setup-python@v5\n"
        f"      - uses: actions/cache@{'0' * 40} # v4.0.0\n"
        f"      - uses: actions/upload-artifact@{'b' * 40}\n"
        "      - uses: ./.github/workflows/missing.yml\n"
        "      - run: |\n"
        "          uses: actions/fake@v1\n"
        "      # uses: actions/commented@v1\n",
        encoding="utf-8",
    )
    check = ra._check_action_pins(repo)
    assert check["ok"] is False
    assert "actions/setup-python@v5 is not a full commit" in check["detail"]
    assert "actions/cache@000000000000 is a placeholder commit" in check["detail"]
    assert "actions/upload-artifact@bbbbbbbbbbbb has no release label" in check["detail"]
    assert "./.github/workflows/missing.yml does not exist" in check["detail"]
    assert "actions/fake" not in check["detail"]
    assert "actions/commented" not in check["detail"]
    (workflows / "missing.yml").write_text("name: reuse\n", encoding="utf-8")
    workflow.write_text(
        "name: ci\n"
        "jobs:\n"
        "  build:\n"
        "    steps:\n"
        f"      - uses: actions/checkout@{'a' * 40} # v4.2.2\n"
        "      - uses: ./.github/workflows/missing.yml\n",
        encoding="utf-8",
    )
    good = ra._check_action_pins(repo)
    assert good["ok"] is True
    assert good["detail"] == "1 action pins pinned to a commit with a version label; 1 local action exists"


def test_verify_action_pins_action_reports_the_check(repo: Path) -> None:
    candidate = {"kind": "verify_action_pins", "context": ".github/workflows"}
    result = ra.act(candidate, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == []
    assert result["detail"] == "no workflow files to check"
    workflows = repo / ".github" / "workflows"
    workflows.mkdir(parents=True, exist_ok=True)
    workflow = workflows / "ci.yml"
    workflow.write_text(
        "jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v4\n",
        encoding="utf-8",
    )
    bad = ra.act(candidate, {"root": repo})
    assert bad["ok"] is False
    assert "action pins check failed" in bad["detail"]
    assert "actions/checkout@v4 is not a full commit" in bad["detail"]
    workflow.write_text(
        f"jobs:\n  build:\n    steps:\n      - uses: actions/checkout@{'a' * 40} # v4.2.2\n",
        encoding="utf-8",
    )
    good = ra.act(candidate, {"root": repo})
    assert good["ok"] is True
    assert good["detail"] == "1 action pins pinned to a commit with a version label"


def test_blocked_lower_action_does_not_mark_explore() -> None:
    memory = ra._fresh_memory()
    now = ra._now_utc()
    memory["blocked"] = [
        {
            "kind": "fix_gitignore",
            "context": ".gitignore",
            "failures": 2,
            "since": ra._iso(now),
            "until": ra._iso(now + timedelta(minutes=ra.COOLDOWN_MINUTES)),
        }
    ]
    candidates = ra.decide(_observation(), memory=memory)
    selected = ra._select_candidate(candidates, memory, now=now)
    assert selected[0]["kind"] == "refresh_manifests"
    assert "explore" not in selected[0]


def test_status_recent_window_shows_last_outcomes(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path)
    ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path)
    summary = ra.status(tmp_path)
    recent = summary["recent"]
    assert recent["window"] == ra.RECENT_WINDOW == 10
    assert recent["wins"] == 2
    assert recent["tries"] == 3
    assert recent["rate"] == pytest.approx(2 / 3)
    fresh = ra._fresh_memory()
    for index in range(12):
        ra.learn(cand, {"ok": index != 0, "changed": [], "detail": "x"}, root=tmp_path, memory=fresh)
    capped = ra._summary(fresh)["recent"]
    assert capped["window"] == 10
    assert capped["tries"] == 10
    assert capped["wins"] == 10


def test_cli_status_prints_the_recent_window(repo: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=repo)
    ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=repo)
    done = _cli("status", "--root", str(repo))
    assert done.returncode == 0, done.stderr
    assert "recent: 1/2 wins (50%) in the last 10" in done.stdout


# --------------------------------------------------------------------------- #
# round 0.35.0: ruff lint check and fix, probe recovery and pick stats
# --------------------------------------------------------------------------- #


def _add_unused_import(repo: Path) -> Path:
    env = repo / "server" / "env.py"
    text = env.read_text(encoding="utf-8")
    marker = "from __future__ import annotations\n"
    assert marker in text
    env.write_text(text.replace(marker, marker + "\nimport json\n", 1), encoding="utf-8")
    return env


def test_ruff_check_catches_and_fix_ruff_fixes_lint(repo: Path) -> None:
    clean = ra._check_ruff(repo)
    assert clean["ok"] is True
    assert clean["detail"] == "ruff clean on 5 targets: server, tests, installer, run.py, scripts"
    env = _add_unused_import(repo)
    check = ra._check_ruff(repo)
    assert check["ok"] is False
    assert "ruff lint problem(s)" in check["detail"]
    assert "server/env.py" in check["detail"]
    assert "F401" in check["detail"]

    chosen = ra.decide(_observation("ruff"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_ruff"
    assert chosen["title"] == "Fix ruff lint"
    assert chosen["context"] == "lint"
    assert chosen["base"] == pytest.approx(0.82)
    assert chosen["expected"] == "ruff check passes on server, tests, research_engine, installer, run.py and scripts."

    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == ["server/env.py"]
    assert "import json" in env.read_text(encoding="utf-8")

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["server/env.py"]
    assert "fixed ruff lint in 1 file(s): server/env.py" in result["detail"]
    assert "import json" not in env.read_text(encoding="utf-8")
    assert ra._check_ruff(repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []
    assert again["detail"].startswith("ruff clean on 5 targets")

    env.write_text(env.read_text(encoding="utf-8") + "\n\ndef _broken():\n    return missing_name\n", encoding="utf-8")
    unfixable = ra._check_ruff(repo)
    assert unfixable["ok"] is False
    assert "F821" in unfixable["detail"]
    dry_refused = ra.act(chosen, {"root": repo, "dryRun": True})
    assert dry_refused["ok"] is False
    assert dry_refused["changed"] == []
    assert "no safe fix" in dry_refused["detail"]
    refused = ra.act(chosen, {"root": repo})
    assert refused["ok"] is False
    assert refused["changed"] == []
    assert "ruff lint still failing after fix" in refused["detail"]
    assert "missing_name" in env.read_text(encoding="utf-8")


def test_verify_ruff_action_reports_the_check(repo: Path) -> None:
    candidate = {"kind": "verify_ruff", "context": "lint"}
    result = ra.act(candidate, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == []
    assert result["detail"] == "ruff clean on 5 targets: server, tests, installer, run.py, scripts"
    _add_unused_import(repo)
    bad = ra.act(candidate, {"root": repo})
    assert bad["ok"] is False
    assert "ruff lint check failed" in bad["detail"]
    assert "server/env.py" in bad["detail"]
    empty = repo / "empty"
    empty.mkdir()
    assert ra._check_ruff(empty) == {"name": "ruff", "ok": True, "detail": "no python targets to lint"}
    assert ra.act(candidate, {"root": empty})["detail"] == "no python targets to lint"


def test_ruff_missing_is_reported_honestly(repo: Path, monkeypatch) -> None:
    assert ra._ruff_missing("", "No module named ruff") is True
    assert ra._ruff_missing("No module named 'ruff'", "") is True
    assert ra._ruff_missing("All checks passed!", "") is False

    def fake_run(command, root, timeout=30):
        assert "ruff" in command
        return 1, "", f"{sys.executable}: No module named ruff"

    monkeypatch.setattr(ra, "_run", fake_run)
    assert ra._check_ruff(repo) == {
        "name": "ruff",
        "ok": True,
        "detail": "ruff is not installed; lint check skipped",
    }
    assert ra.act({"kind": "verify_ruff", "context": "lint"}, {"root": repo}) == {
        "ok": True,
        "changed": [],
        "detail": "ruff is not installed; lint check skipped",
    }


def test_probe_recovery_and_pick_stats_in_status(tmp_path: Path) -> None:
    fresh = ra.status(tmp_path)
    assert fresh["explore"] == {"tries": 0, "wins": 0, "rate": 0.0}
    assert fresh["probe"] == {"tries": 0, "wins": 0, "rate": 0.0}
    plain = _candidate("refresh_manifests", "data")
    ra.learn(plain, {"ok": True, "changed": [], "detail": "plain"}, root=tmp_path)
    explore = _candidate("fix_docs_index", "docs/README.md")
    explore["explore"] = True
    ra.learn(explore, {"ok": True, "changed": [], "detail": "explore"}, root=tmp_path)
    probe = _candidate("fix_gitignore", ".gitignore")
    probe["probe"] = True
    ra.learn(probe, {"ok": False, "changed": [], "detail": "still broken"}, root=tmp_path)
    summary = ra.learn(probe, {"ok": True, "changed": [], "detail": "recovered"}, root=tmp_path)
    assert summary["explore"] == {"tries": 1, "wins": 1, "rate": 1.0}
    assert summary["probe"] == {"tries": 2, "wins": 1, "rate": pytest.approx(0.5)}
    history = ra.load_memory(tmp_path)["history"]
    assert history[1]["explore"] is True
    assert "recovered" not in history[1]
    assert history[2]["probe"] is True
    assert "recovered" not in history[2]
    assert history[3]["probe"] is True
    assert history[3]["recovered"] is True
    cycle = ra._cycle_memory(summary)
    assert cycle["recent"] == summary["recent"]
    assert cycle["explore"] == summary["explore"]
    assert cycle["probe"] == summary["probe"]
    done = _cli("status", "--root", str(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "explore: 1/1 wins (100%) · probe: 1/2 recovered (50%)" in done.stdout
    quiet = ra._fresh_memory()
    quiet_summary = ra._summary(quiet)
    assert quiet_summary["explore"]["tries"] == 0
    assert quiet_summary["probe"]["tries"] == 0


def _streak_memory(kind: str, context: str, streak: int) -> dict:
    memory = ra._fresh_memory()
    row = {"wins": streak, "losses": 0, "tries": streak, "streak": 0, "win_streak": streak}
    row["contexts"] = {context: dict(row)}
    memory["stats"][kind] = row
    memory["history"] = [_history_row(kind, context, True, index) for index in range(streak)]
    return memory


def test_rotation_widens_after_a_verify_win_streak() -> None:
    memory = _streak_memory("refresh_manifests", "data", ra.ROTATE_STREAK)
    top = ra._candidate("refresh_manifests", "data", "Verify data manifests", "r", 0.35, "e", memory)
    low = ra._candidate("verify_ruff", "lint", "Verify ruff lint", "r", 0.06, "e", memory)
    top["score"] = 1.0
    low["score"] = 0.1
    top["verify"] = True
    selected = ra._select_candidate([top, low], memory)
    assert selected[0]["kind"] == "verify_ruff"
    assert selected[0]["explore"] is True
    assert selected[0]["reason"].startswith("explore: ")
    assert selected[1]["kind"] == "refresh_manifests"

    memory = _streak_memory("refresh_manifests", "data", ra.ROTATE_STREAK - 1)
    top = ra._candidate("refresh_manifests", "data", "Verify data manifests", "r", 0.35, "e", memory)
    low = ra._candidate("verify_ruff", "lint", "Verify ruff lint", "r", 0.06, "e", memory)
    top["score"] = 1.0
    low["score"] = 0.1
    top["verify"] = True
    selected = ra._select_candidate([top, low], memory)
    assert selected[0]["kind"] == "refresh_manifests"
    assert "explore" not in selected[0]

    memory = _streak_memory("fix_docs_index", "docs/README.md", ra.ROTATE_STREAK)
    top = ra._candidate("fix_docs_index", "docs/README.md", "Fix docs index", "r", 0.85, "e", memory)
    low = ra._candidate("verify_ruff", "lint", "Verify ruff lint", "r", 0.06, "e", memory)
    top["score"] = 1.0
    low["score"] = 0.1
    selected = ra._select_candidate([top, low], memory)
    assert selected[0]["kind"] == "fix_docs_index"
    assert "explore" not in selected[0]

    verify_candidates = ra.decide(_observation(), memory=ra._fresh_memory())
    assert all(item.get("verify") is True for item in verify_candidates)
    failing = ra.decide(_observation("docs_index"), memory=ra._fresh_memory())
    fix = next(item for item in failing if item["kind"] == "fix_docs_index")
    assert "verify" not in fix


# --------------------------------------------------------------------------- #
# round 0.36.0: workflow reference check and fix, fix and verify rates
# --------------------------------------------------------------------------- #


def _workflow_with_missing_refs(repo: Path) -> Path:
    workflow = repo / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text(
        "jobs:\n"
        "  build:\n"
        "    steps:\n"
        "      - run: python tools/check_english.py\n"
        "      - run: python scripts/check_docs_index.py\n"
        "      - run: python -m server.repo_agent status\n"
        "      - run: ./tools/check_workflow_hygiene.py\n"
        "      - run: python tools/missing_tool.py\n"
        "      - run: python -m server.missing_mod\n"
        "      - run: |\n"
        "          python scripts/check_docs_placeholders.py\n"
        "          python tools/check_readme_truth.py\n"
        "      - run: & $iscc \"installer\\ezur.iss\"\n"
        "      # python tools/commented_out.py\n",
        encoding="utf-8",
    )
    return workflow


def test_workflow_refs_check_catches_missing_script_and_module(repo: Path) -> None:
    assert ra._check_workflow_refs(repo) == {"name": "workflow_refs", "ok": True, "detail": "no workflow files to check"}
    workflow = _workflow_with_missing_refs(repo)
    check = ra._check_workflow_refs(repo)
    assert check["ok"] is False
    assert "2 workflow reference problem(s)" in check["detail"]
    assert "tools/missing_tool.py does not exist (.github/workflows/ci.yml:8)" in check["detail"]
    assert "server.missing_mod does not exist (.github/workflows/ci.yml:9)" in check["detail"]
    assert "commented_out" not in check["detail"]
    assert "ezur.iss" not in check["detail"]

    chosen = ra.decide(_observation("workflow_refs"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_workflow_refs"
    assert chosen["title"] == "Fix workflow references"
    assert chosen["context"] == ".github/workflows"
    assert chosen["base"] == pytest.approx(0.62)
    assert chosen["expected"] == "Every repo file and module a workflow calls exists in the checkout."
    original = workflow.read_text(encoding="utf-8")
    refused = ra.act(chosen, {"root": repo})
    assert refused["ok"] is False
    assert refused["changed"] == []
    assert "cannot fix 2 missing workflow reference(s): tools/missing_tool.py, server.missing_mod" in refused["detail"]
    assert workflow.read_text(encoding="utf-8") == original

    (repo / "scripts" / "missing_tool.py").write_text("print('moved')\n", encoding="utf-8")
    (repo / "scripts" / "missing_mod.py").write_text("value = 1\n", encoding="utf-8")
    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == [".github/workflows/ci.yml"]
    assert "would rewrite 2 workflow reference(s)" in preview["detail"]
    assert workflow.read_text(encoding="utf-8") == original

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == [".github/workflows/ci.yml"]
    assert "rewrote 2 moved workflow reference(s) in .github/workflows/ci.yml" in result["detail"]
    fixed = workflow.read_text(encoding="utf-8")
    assert "python scripts/missing_tool.py" in fixed
    assert "python -m scripts.missing_mod" in fixed
    assert "tools/missing_tool.py" not in fixed
    assert "server.missing_mod" not in fixed
    assert "installer\\ezur.iss" in fixed
    assert ra._check_workflow_refs(repo)["ok"] is True
    assert ra._check_workflow_refs(repo)["detail"] == "7 workflow files and 2 module calls exist"
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []
    assert again["detail"] == "7 workflow files and 2 module calls exist"

    (repo / "a").mkdir()
    (repo / "b").mkdir()
    (repo / "a" / "dup_tool.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "b" / "dup_tool.py").write_text("x = 1\n", encoding="utf-8")
    workflow.write_text(fixed + "      - run: python tools/dup_tool.py\n", encoding="utf-8")
    duplicate = ra.act(chosen, {"root": repo})
    assert duplicate["ok"] is False
    assert "tools/dup_tool.py (2 matches)" in duplicate["detail"]
    assert "tools/dup_tool.py" in workflow.read_text(encoding="utf-8")


def test_verify_workflow_refs_action_reports_the_check(repo: Path) -> None:
    candidate = {"kind": "verify_workflow_refs", "context": ".github/workflows"}
    result = ra.act(candidate, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == []
    assert result["detail"] == "no workflow files to check"
    workflow = repo / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    workflow.write_text("jobs:\n  build:\n    steps:\n      - run: python tools/missing_tool.py\n", encoding="utf-8")
    bad = ra.act(candidate, {"root": repo})
    assert bad["ok"] is False
    assert "workflow references check failed" in bad["detail"]
    assert "tools/missing_tool.py" in bad["detail"]
    (repo / "scripts" / "missing_tool.py").write_text("print('moved')\n", encoding="utf-8")
    workflow.write_text("jobs:\n  build:\n    steps:\n      - run: python scripts/missing_tool.py\n", encoding="utf-8")
    good = ra.act(candidate, {"root": repo})
    assert good["ok"] is True
    assert good["detail"] == "1 workflow files and 0 module calls exist"


def test_history_records_verify_and_status_splits_fix_and_verify(tmp_path: Path) -> None:
    fresh = ra.status(tmp_path)
    assert fresh["fix"] == {"tries": 0, "wins": 0, "rate": 0.0}
    assert fresh["verify"] == {"tries": 0, "wins": 0, "rate": 0.0}
    fix = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(fix, {"ok": True, "changed": [], "detail": "fixed"}, root=tmp_path)
    verify = _candidate("refresh_manifests", "data")
    verify["verify"] = True
    ra.learn(verify, {"ok": True, "changed": [], "detail": "checked"}, root=tmp_path)
    summary = ra.learn(verify, {"ok": False, "changed": [], "detail": "stale"}, root=tmp_path)
    assert summary["fix"] == {"tries": 1, "wins": 1, "rate": 1.0}
    assert summary["verify"] == {"tries": 2, "wins": 1, "rate": pytest.approx(0.5)}
    history = ra.load_memory(tmp_path)["history"]
    assert history[0]["verify"] is False
    assert history[1]["verify"] is True
    assert history[2]["verify"] is True
    cycle = ra._cycle_memory(summary)
    assert cycle["fix"] == summary["fix"]
    assert cycle["verify"] == summary["verify"]
    done = _cli("status", "--root", str(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "fix: 1/1 wins (100%) · verify: 1/2 wins (50%)" in done.stdout
    old = ra._fresh_memory()
    old["history"] = [_history_row("fix_docs_index", "docs/README.md", True)]
    old_summary = ra._summary(old)
    assert old_summary["fix"]["tries"] == 0
    assert old_summary["verify"]["tries"] == 0


# --------------------------------------------------------------------------- #
# round 0.37.0: commit attribution check, flag action and blocked/trend status
# --------------------------------------------------------------------------- #

EZUR = ("ezurinho", "300234059+ezurinho@users.noreply.github.com")


def _commit(repo: Path, message: str, author: tuple[str, str], committer: tuple[str, str]) -> str:
    config = repo.parent / f"{repo.name}-empty.gitconfig"
    if not config.exists():
        config.write_text("", encoding="utf-8")
    env = dict(os.environ)
    env["GIT_CONFIG_GLOBAL"] = str(config)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_AUTHOR_NAME"], env["GIT_AUTHOR_EMAIL"] = author
    env["GIT_COMMITTER_NAME"], env["GIT_COMMITTER_EMAIL"] = committer
    _git(repo, "add", "-A")
    done = subprocess.run(
        ["git", "commit", "-q", "-m", message],
        cwd=repo,
        capture_output=True,
        text=True,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert done.returncode == 0, done.stderr
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return head.stdout.strip()


def test_attribution_check_catches_bad_commit_and_flags_without_rewriting(repo: Path) -> None:
    assert ra._check_attribution(repo) == {"name": "attribution", "ok": True, "detail": "no attribution check script"}
    (repo / "scripts" / "check_attribution.py").write_bytes((ROOT / "scripts" / "check_attribution.py").read_bytes())
    assert ra._check_attribution(repo) == {"name": "attribution", "ok": True, "detail": "no commit to check yet"}

    first = _commit(repo, "first good commit", EZUR, EZUR)
    good = ra._check_attribution(repo)
    assert good["ok"] is True
    assert good["detail"] == f"commit {first[:7]} passes the attribution check (ezurinho, no AI attribution)"

    (repo / "notes.txt").write_text("one\n", encoding="utf-8")
    bad = _commit(repo, "foreign author commit", ("someone", "someone@example.com"), EZUR)
    check = ra._check_attribution(repo)
    assert check["ok"] is False
    assert "attribution check failed" in check["detail"]
    assert "it's not ezurinho" in check["detail"]

    chosen = ra.decide(_observation("attribution"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "flag_attribution"
    assert chosen["title"] == "Flag commit attribution"
    assert chosen["context"] == "HEAD"
    assert chosen["base"] == pytest.approx(0.98)
    assert chosen["expected"] == "The newest commit author and committer are ezurinho with no AI attribution line."
    flagged = ra.act(chosen, {"root": repo})
    assert flagged["ok"] is False
    assert flagged["changed"] == []
    assert "cannot fix commit history" in flagged["detail"]
    assert "by hand before pushing" in flagged["detail"]
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert head.stdout.strip() == bad
    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is False and preview["changed"] == []

    verify = {"kind": "verify_attribution", "context": "HEAD"}
    failed = ra.act(verify, {"root": repo})
    assert failed["ok"] is False
    assert failed["detail"].startswith("attribution check failed: ")
    assert "it's not ezurinho" in failed["detail"]

    (repo / "notes.txt").write_text("two\n", encoding="utf-8")
    trailer = _commit(
        repo,
        "good author with trailer\n\nCo-authored-by: capy-ai[bot] <noreply@example.com>",
        EZUR,
        EZUR,
    )
    trailer_check = ra._check_attribution(repo)
    assert trailer_check["ok"] is False
    assert "line" in trailer_check["detail"] and "Co-authored-by" in trailer_check["detail"]

    (repo / "notes.txt").write_text("three\n", encoding="utf-8")
    fixed = _commit(repo, "second good commit", EZUR, EZUR)
    assert fixed != trailer
    done = ra.act(verify, {"root": repo})
    assert done == {
        "ok": True,
        "changed": [],
        "detail": f"commit {fixed[:7]} passes the attribution check (ezurinho, no AI attribution)",
    }
    assert ra.act(chosen, {"root": repo})["ok"] is True
    candidates = ra.decide(_observation(), memory=ra._fresh_memory())
    assert candidates[-4]["kind"] == "verify_attribution"
    assert candidates[-4]["verify"] is True
    assert candidates[-3]["kind"] == "verify_oos_validation"
    assert candidates[-2]["kind"] == "verify_strategy_audit"
    assert candidates[-1]["kind"] == "verify_nested_walk_forward"


def test_blocked_view_shows_the_newest_failure_detail(tmp_path: Path) -> None:
    cand = _candidate("fix_docs_index", "docs/README.md")
    ra.learn(cand, {"ok": False, "changed": [], "detail": "first failure"}, root=tmp_path)
    summary = ra.learn(cand, {"ok": False, "changed": [], "detail": "second failure"}, root=tmp_path)
    assert "last_detail" not in ra.load_memory(tmp_path)["blocked"][0]
    blocked = summary["blocked"][0]
    assert blocked["kind"] == "fix_docs_index"
    assert blocked["last_detail"] == "second failure"
    assert blocked["last_ts"] == ra.load_memory(tmp_path)["history"][-1]["ts"]
    cycle = ra._cycle_memory(summary)
    assert cycle["blocked"] == summary["blocked"]
    done = _cli("status", "--root", str(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "blocked: fix_docs_index/docs/README.md after 2 failures" in done.stdout
    assert "· last: second failure" in done.stdout


def test_status_trend_compares_the_recent_window_with_the_hit_rate(tmp_path: Path) -> None:
    fresh = ra.status(tmp_path)
    assert fresh["trend"] == {
        "direction": "steady",
        "recent_rate": 0.0,
        "overall_rate": 0.0,
        "delta": 0.0,
    }
    cand = _candidate("fix_docs_index", "docs/README.md")
    for _index in range(10):
        ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path)
    for _index in range(3):
        summary = ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path)
    trend = summary["trend"]
    assert trend["direction"] == "cooling"
    assert trend["recent_rate"] == pytest.approx(0.7)
    assert trend["overall_rate"] == pytest.approx(10 / 13)
    assert trend["delta"] == pytest.approx(0.7 - 10 / 13)
    cycle = ra._cycle_memory(summary)
    assert cycle["trend"] == trend
    done = _cli("status", "--root", str(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "in the last 10 · trend: cooling" in done.stdout

    warm = ra._fresh_memory()
    for _index in range(10):
        ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path, memory=warm)
    for _index in range(3):
        summary = ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path, memory=warm)
    assert summary["trend"]["direction"] == "warming"
    assert summary["trend"]["delta"] == pytest.approx(0.3 - 3 / 13)

    steady = ra._fresh_memory()
    for _index in range(10):
        ra.learn(cand, {"ok": True, "changed": [], "detail": "ok"}, root=tmp_path, memory=steady)
    summary = ra.learn(cand, {"ok": False, "changed": [], "detail": "bad"}, root=tmp_path, memory=steady)
    assert summary["trend"]["direction"] == "steady"


# --------------------------------------------------------------------------- #
# round 0.38.0: installer setup script check/fix and per-kind recent in status
# --------------------------------------------------------------------------- #


def test_installer_script_check_catches_missing_icon_and_fix_rewrites_it(repo: Path) -> None:
    assert ra._check_installer_script(repo) == {
        "name": "installer_script",
        "ok": True,
        "detail": "checked 1 installer script path; skipped 1 generated path",
    }
    icon = repo / "installer" / "ezur.ico"
    moved = repo / "assets" / "ezur.ico"
    moved.parent.mkdir()
    icon.rename(moved)
    check = ra._check_installer_script(repo)
    assert check["ok"] is False
    assert "installer/ezur.iss references missing files: installer/ezur.ico (line " in check["detail"]

    chosen = ra.decide(_observation("installer_script"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "fix_installer_script"
    assert chosen["title"] == "Fix installer script paths"
    assert chosen["context"] == "installer/ezur.iss"
    assert chosen["base"] == pytest.approx(0.58)
    assert chosen["expected"] == "Every literal file path installer/ezur.iss names exists in the checkout."

    script = repo / "installer" / "ezur.iss"
    original = script.read_text(encoding="utf-8")
    moved.unlink()
    refused = ra.act(chosen, {"root": repo})
    assert refused["ok"] is False
    assert refused["changed"] == []
    assert "cannot fix 1 missing installer script path(s): installer/ezur.ico" in refused["detail"]
    assert script.read_text(encoding="utf-8") == original

    (repo / "a").mkdir()
    (repo / "b").mkdir()
    (repo / "a" / "ezur.ico").write_bytes(b"icon")
    (repo / "b" / "ezur.ico").write_bytes(b"icon")
    duplicate = ra.act(chosen, {"root": repo})
    assert duplicate["ok"] is False
    assert "installer/ezur.ico (2 matches)" in duplicate["detail"]
    (repo / "a" / "ezur.ico").unlink()
    (repo / "b" / "ezur.ico").unlink()

    moved.write_bytes(b"icon")
    preview = ra.act(chosen, {"root": repo, "dryRun": True})
    assert preview["ok"] is True
    assert preview["changed"] == ["installer/ezur.iss"]
    assert preview["detail"] == "dry run: would rewrite 1 installer script path(s) in installer/ezur.iss"
    assert script.read_text(encoding="utf-8") == original

    verify = {"kind": "verify_installer_script", "context": "installer/ezur.iss"}
    failed = ra.act(verify, {"root": repo})
    assert failed["ok"] is False
    assert "installer script check failed" in failed["detail"]

    result = ra.act(chosen, {"root": repo})
    assert result["ok"] is True
    assert result["changed"] == ["installer/ezur.iss"]
    assert result["detail"] == "rewrote 1 moved installer script path(s) in installer/ezur.iss"
    fixed = script.read_text(encoding="utf-8")
    assert "SetupIconFile=..\\assets\\ezur.ico" in fixed
    assert 'Source: "..\\dist_exe\\ezur.exe"' in fixed
    assert ra._check_installer_script(repo)["ok"] is True
    again = ra.act(chosen, {"root": repo})
    assert again["ok"] is True
    assert again["changed"] == []
    assert again["detail"] == "checked 1 installer script path; skipped 1 generated path"
    assert ra.act(verify, {"root": repo}) == {
        "ok": True,
        "changed": [],
        "detail": "checked 1 installer script path; skipped 1 generated path",
    }

    script.unlink()
    assert ra._check_installer_script(repo) == {"name": "installer_script", "ok": True, "detail": "no installer script"}
    assert ra.act(chosen, {"root": repo}) == {"ok": True, "changed": [], "detail": "no installer script"}


def test_status_shows_per_kind_recent_and_last_detail(tmp_path: Path) -> None:
    fresh = ra.status(tmp_path)
    assert fresh["per_kind"] == {}
    fix = _candidate("fix_docs_index", "docs/README.md")
    for index in range(2):
        ra.learn(fix, {"ok": False, "changed": [], "detail": f"bad {index}"}, root=tmp_path)
    for index in range(10):
        summary = ra.learn(fix, {"ok": True, "changed": [], "detail": f"fixed {index}"}, root=tmp_path)
    assert summary["per_kind"]["fix_docs_index"]["recent"] == {
        "window": 10,
        "wins": 10,
        "tries": 10,
        "rate": 1.0,
    }
    memory = _candidate("repair_memory", ".agent/memory.json")
    ra.learn(memory, {"ok": True, "changed": [], "detail": "repaired"}, root=tmp_path)
    summary = ra.learn(memory, {"ok": False, "changed": [], "detail": "still broken"}, root=tmp_path)
    assert summary["per_kind"]["repair_memory"]["recent"] == {
        "window": 10,
        "wins": 1,
        "tries": 2,
        "rate": 0.5,
    }
    assert summary["per_kind"]["fix_docs_index"]["recent"] == {
        "window": 10,
        "wins": 10,
        "tries": 10,
        "rate": 1.0,
    }
    cycle = ra._cycle_memory(summary)
    assert cycle["per_kind"]["repair_memory"]["recent"] == summary["per_kind"]["repair_memory"]["recent"]
    done = _cli("status", "--root", str(tmp_path))
    assert done.returncode == 0, done.stderr
    assert "fix_docs_index: 10/12 wins" in done.stdout
    assert "recent 10/10" in done.stdout
    assert "repair_memory: 1/2 wins" in done.stdout
    assert "recent 1/2" in done.stdout
    assert "last: repair_memory at " in done.stdout
    assert "· ok=False · still broken" in done.stdout


# --------------------------------------------------------------------------- #
# round 0.39.0: out-of-sample validation check, flag action and verify fallback
# --------------------------------------------------------------------------- #


def test_oos_validation_check_catches_missing_and_broken_results(repo: Path) -> None:
    valid = ra._check_oos_validation(repo)
    assert valid["name"] == "oos_validation"
    assert valid["ok"] is True
    assert valid["detail"].startswith("6 ideas: ")

    path = repo / "config" / "walk-forward.json"
    good = path.read_text(encoding="utf-8")
    path.unlink()
    missing = ra._check_oos_validation(repo)
    assert missing == {
        "name": "oos_validation",
        "ok": False,
        "detail": "config/walk-forward.json is missing; run python -m server.oos run",
    }

    chosen = ra.decide(_observation("oos_validation"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "flag_oos_validation"
    assert chosen["title"] == "Flag out-of-sample validation"
    assert chosen["context"] == "config/walk-forward.json"
    assert chosen["base"] == pytest.approx(0.9)
    assert chosen["expected"] == "The saved walk-forward result is complete, has no look-ahead and its verdicts follow the rule."
    flagged = ra.act(chosen, {"root": repo})
    assert flagged["ok"] is False
    assert flagged["changed"] == []
    assert "cannot fix the walk-forward result by hand" in flagged["detail"]
    assert "config/walk-forward.json is missing" in flagged["detail"]
    assert "python -m server.oos run" in flagged["detail"]
    verify = {"kind": "verify_oos_validation", "context": "config/walk-forward.json"}
    assert ra.act(verify, {"root": repo})["ok"] is False

    path.write_text("{not json", encoding="utf-8")
    assert ra._check_oos_validation(repo)["detail"].startswith("walk-forward result unreadable: ")

    broken = json.loads(good)
    broken["window"]["test"]["start"] = "2023-06-01T00:00:00Z"
    path.write_text(json.dumps(broken), encoding="utf-8")
    lookahead = ra._check_oos_validation(repo)
    assert lookahead["ok"] is False
    assert "look-ahead: train ends 2024-01-01 after test starts 2023-06-01" in lookahead["detail"]

    broken = json.loads(good)
    broken["ideas"][0]["accepted"] = not broken["ideas"][0]["accepted"]
    path.write_text(json.dumps(broken), encoding="utf-8")
    wrong = ra._check_oos_validation(repo)
    assert wrong["ok"] is False
    assert "but the rule says" in wrong["detail"]

    path.write_text(good, encoding="utf-8")
    assert ra._check_oos_validation(repo)["ok"] is True
    done = ra.act(verify, {"root": repo})
    assert done["ok"] is True
    assert done["changed"] == []
    assert done["detail"].startswith("6 ideas: ")
    assert ra.act(chosen, {"root": repo})["ok"] is True

    candidates = ra.decide(_observation(), memory=ra._fresh_memory())
    assert candidates[-3]["kind"] == "verify_oos_validation"
    assert candidates[-3]["verify"] is True
    assert candidates[-3]["title"] == "Verify out-of-sample validation"
    assert candidates[-2]["kind"] == "verify_strategy_audit"
    assert candidates[-1]["kind"] == "verify_nested_walk_forward"



# --------------------------------------------------------------------------- #
# round 0.40.0: strategy audit check, flag action and verify fallback
# --------------------------------------------------------------------------- #


def test_strategy_audit_check_passes_and_flags_a_broken_strategy(repo: Path, monkeypatch) -> None:
    from server import strategy_audit

    valid = ra._check_strategy_audit(repo)
    assert valid["name"] == "strategy_audit"
    assert valid["ok"] is True
    assert "look-ahead:" in valid["detail"]
    assert "canaries caught" in valid["detail"]

    chosen = ra.decide(_observation("strategy_audit"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "flag_strategy_audit"
    assert chosen["title"] == "Flag strategy audit failure"
    assert chosen["context"] == "server/strategy"
    assert chosen["base"] == pytest.approx(0.86)
    assert (
        chosen["expected"]
        == "The shipped strategy passes the look-ahead, state and recursive audit and the canaries are caught."
    )
    assert ra.act(chosen, {"root": repo})["ok"] is True
    verify = {"kind": "verify_strategy_audit", "context": "server/strategy"}
    done = ra.act(verify, {"root": repo})
    assert done["ok"] is True
    assert done["changed"] == []
    assert "look-ahead:" in done["detail"]

    def failing(*args, **kwargs):
        return {"ok": False, "detail": "look-ahead mismatch at 2024-02-01T00:00:00+00:00"}

    monkeypatch.setattr(strategy_audit, "run_audit", failing)
    broken = ra._check_strategy_audit(repo)
    assert broken == {
        "name": "strategy_audit",
        "ok": False,
        "detail": "look-ahead mismatch at 2024-02-01T00:00:00+00:00",
    }
    flagged = ra.act(chosen, {"root": repo})
    assert flagged["ok"] is False
    assert flagged["changed"] == []
    assert "the strategy audit failed" in flagged["detail"]
    assert "python -m server.strategy_audit run" in flagged["detail"]
    assert ra.act(verify, {"root": repo})["ok"] is False

    def exploding(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(strategy_audit, "run_audit", exploding)
    crashed = ra._check_strategy_audit(repo)
    assert crashed["ok"] is False
    assert crashed["detail"] == "audit failed: RuntimeError: boom"

    candidates = ra.decide(_observation(), memory=ra._fresh_memory())
    assert candidates[-2]["kind"] == "verify_strategy_audit"
    assert candidates[-2]["verify"] is True
    assert candidates[-2]["title"] == "Verify strategy audit"
    assert candidates[-1]["kind"] == "verify_nested_walk_forward"
    assert candidates[-1]["verify"] is True
    assert candidates[-1]["title"] == "Verify nested walk-forward"


# --------------------------------------------------------------------------- #
# round 0.41.0: nested walk-forward check, flag action and verify fallback
# --------------------------------------------------------------------------- #


def test_nested_walk_forward_check_passes_and_flags_a_broken_result(repo: Path) -> None:
    valid = ra._check_nested_walk_forward(repo)
    assert valid["name"] == "nested_walk_forward"
    assert valid["ok"] is True
    assert "nested walk-forward on 3 folds" in valid["detail"]

    chosen = ra.decide(_observation("nested_walk_forward"), memory=ra._fresh_memory())[0]
    assert chosen["kind"] == "flag_nested_walk_forward"
    assert chosen["title"] == "Flag nested walk-forward"
    assert chosen["context"] == "config/walk-forward-nested.json"
    assert chosen["base"] == pytest.approx(0.88)
    assert (
        chosen["expected"]
        == "The saved nested walk-forward chose its base params on train only, has no look-ahead and its verdicts follow the rule."
    )
    assert ra.act(chosen, {"root": repo})["ok"] is True
    verify = {"kind": "verify_nested_walk_forward", "context": "config/walk-forward-nested.json"}
    done = ra.act(verify, {"root": repo})
    assert done["ok"] is True
    assert done["changed"] == []
    assert "nested walk-forward on 3 folds" in done["detail"]

    path = repo / "config" / "walk-forward-nested.json"
    good = path.read_text(encoding="utf-8")
    path.unlink()
    missing = ra._check_nested_walk_forward(repo)
    assert missing == {
        "name": "nested_walk_forward",
        "ok": False,
        "detail": "config/walk-forward-nested.json is missing; run python -m server.nested run",
    }
    flagged = ra.act(chosen, {"root": repo})
    assert flagged["ok"] is False
    assert "cannot fix the nested walk-forward result by hand" in flagged["detail"]
    assert "python -m server.nested run" in flagged["detail"]
    path.write_text("{not json", encoding="utf-8")
    unreadable = ra._check_nested_walk_forward(repo)
    assert unreadable["ok"] is False
    assert unreadable["detail"].startswith("nested walk-forward result unreadable: ")
    data = json.loads(good)
    data["folds"][0]["train_window"]["end"] = "2024-06-01"
    path.write_text(json.dumps(data), encoding="utf-8")
    broken = ra._check_nested_walk_forward(repo)
    assert broken["ok"] is False
    assert "look-ahead" in broken["detail"] or "windows differ" in broken["detail"]
    assert ra.act(verify, {"root": repo})["ok"] is False
    path.write_text(good, encoding="utf-8")
    assert ra._check_nested_walk_forward(repo)["ok"] is True
    assert ra.act(verify, {"root": repo})["ok"] is True
