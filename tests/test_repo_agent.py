"""Repo agent tests: observe, decide, act, learn, CLI and API.

The learning tests prove the shared contract: the rate starts at 0.5, a
success moves the score and the chosen action, two failures block a kind and
scope, a success clears the block, memory survives a reload, a dry run writes
nothing and the real cycle writes .agent/memory.json.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from server import __version__, repo_agent as ra

ROOT = Path(__file__).resolve().parent.parent
COPY_FILES = (
    "run.py",
    "desktop.py",
    "pyproject.toml",
    "README.md",
    "CHANGELOG.md",
    "installer/ezur.iss",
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
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=root,
        check=True,
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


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
    names = ["version_consistency", "docs_index", "docs_placeholders", "readme_truth", "english", "manifests"]
    checks = [
        {"name": name, "ok": name not in failing, "detail": "failed" if name in failing else "ok"}
        for name in names
    ]
    return {
        "version": "0.25.0",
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
    assert ra.hit_rate(memory) == 0.0
    candidates = ra.decide(_observation("docs_index"), memory=memory)
    docs = next(item for item in candidates if item["kind"] == "fix_docs_index")
    assert docs["base"] == 0.85
    assert docs["score"] == pytest.approx(0.85 * (0.25 + 0.75 * 0.5))
    assert set(docs) == {"id", "kind", "context", "title", "reason", "base", "score", "expected"}
    assert [item["score"] for item in candidates] == sorted((item["score"] for item in candidates), reverse=True)


def test_success_raises_rate_and_changes_the_chosen_action(tmp_path: Path) -> None:
    memory = ra._fresh_memory()
    memory["stats"]["refresh_manifests"] = {"wins": 4, "losses": 0, "tries": 4, "last": "2026-12-29T19:00:00Z"}
    assert ra.kind_rate("refresh_manifests", memory) == pytest.approx(5 / 6)
    observation = _observation("docs_index", "manifests")
    candidates = ra.decide(observation, memory=memory)
    by_kind = {item["kind"]: item for item in candidates}
    assert by_kind["refresh_manifests"]["score"] == pytest.approx(0.8 * (0.25 + 0.75 * 5 / 6))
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
    after = ra.decide(observation, memory=memory)
    docs_after = next(item for item in after if item["kind"] == "fix_docs_index")
    assert docs_after["score"] > before
    assert docs_after["score"] == pytest.approx(0.85 * (0.25 + 0.75 * 2 / 3))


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
        "readme_truth",
        "english",
        "manifests",
    }
    assert all(check["ok"] for check in checks.values()), checks
    assert report["chosen"]["kind"] == "refresh_manifests"
    assert report["result"]["ok"] is True
    assert report["result"]["changed"] == []
    assert report["report_line"] == "agent: Verify data manifests · hit rate 100% (1/1) · 0 blocked"
    memory = ra.load_memory(repo)
    assert memory["stats"]["refresh_manifests"]["wins"] == 1
    assert memory["stats"]["refresh_manifests"]["tries"] == 1
    assert len(memory["history"]) == 1
    assert memory["history"][0]["kind"] == "refresh_manifests"
    assert memory["history"][0]["ok"] is True

    again = ra.run_cycle({"root": repo, "ci": False})
    assert again["report_line"] == "agent: Verify data manifests · hit rate 100% (2/2) · 0 blocked"


def test_nothing_to_do_keeps_the_observation_in_memory(repo: Path) -> None:
    memory = ra._fresh_memory()
    memory["blocked"] = [
        {"kind": "refresh_manifests", "context": "data", "failures": 2, "since": "2026-12-29T19:00:00Z"}
    ]
    ra.save_memory(memory, repo)
    report = ra.run_cycle({"root": repo, "ci": False})
    assert report["chosen"] is None
    assert report["result"] is None
    assert report["report_line"] == "agent: nothing to do · hit rate 0% (0/0) · 1 blocked"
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
    checks = {check["name"]: check for check in observation["checks"]}
    assert set(checks) == {
        "version_consistency",
        "docs_index",
        "docs_placeholders",
        "readme_truth",
        "english",
        "manifests",
    }
    assert all(check["ok"] for check in checks.values()), checks
    assert set(observation["tests"]) == {"total", "passed", "failed", "skipped", "command"}
    assert observation["deps"]["missing"] == 0
    assert observation["deps"]["pinned"] >= 30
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
    assert "checks: 6/6 ok" in done.stdout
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
