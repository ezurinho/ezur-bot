"""BTC Quant Research Registry — local registry + UI (stdlib only).

Append-only research log: strategies, cycles, runs, verdicts, gates and events
in SQLite, served over a small JSON API plus a static dashboard.

    python app/server.py --port 8787

The database is created on first boot from research/cache/registry_seed.json
(real runs produced by research/build_registry_seed.py). After that, the DB is
the source of truth; runs are never overwritten, only appended with a new id.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

try:
    from app import update_check
except ImportError:  # `python app/server.py` puts app/ on sys.path
    import update_check

FROZEN = bool(getattr(sys, "frozen", False))
if FROZEN:
    # One-file builds unpack the read-only assets under _MEIPASS; the
    # database has to live beside the executable, not in that temp folder.
    ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    APP_DIR = ROOT / "app"
    DB_DEFAULT = Path(sys.executable).resolve().parent / "registry.db"
else:
    ROOT = Path(__file__).resolve().parent.parent
    APP_DIR = Path(__file__).resolve().parent
    DB_DEFAULT = APP_DIR / "registry.db"
UI = APP_DIR / "ui"
SEED = ROOT / "research" / "cache" / "registry_seed.json"
VERSION_FILE = ROOT / ".github" / "version"


def read_version() -> str:
    """The release marker is the only version source; dev and frozen both read it."""
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "dev"


APP_VERSION = read_version()
RELEASES_API = (
    "https://api.github.com/repos/ezurinho/motor-ia-estrategias-btc/releases/latest"
)
_RELEASE_CACHE: dict[str, object] = {"at": 0.0, "latest": None, "error": None}


def release_info(now: float | None = None) -> dict:
    """Latest public tag, with a short timeout and a cached answer.

    The registry stays usable offline. A failed check is reported as failed; it
    never turns the installed version into a made-up latest version.
    """
    current = time.time() if now is None else now
    cached_at = float(_RELEASE_CACHE.get("at") or 0)
    if cached_at and current - cached_at < 600:
        return {
            "latest": _RELEASE_CACHE.get("latest"),
            "error": _RELEASE_CACHE.get("error"),
        }
    result = {"latest": None, "error": "release feed offline"}
    try:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"MotorIA-Registry/{APP_VERSION}",
        }
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(RELEASES_API, headers=headers)
        with urlopen(request, timeout=2.5) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
        tag = str(payload.get("tag_name") or "").strip()
        latest = tag[1:] if tag.startswith("v") else tag
        if not re.fullmatch(r"\d+(?:\.\d+){1,3}", latest):
            result = {"latest": None, "error": "release tag is not a version"}
        else:
            result = {"latest": latest, "error": None}
    except HTTPError as error:
        if error.code in (401, 403, 404):
            result = {
                "latest": None,
                "error": "private release feed; set GH_TOKEN to check",
            }
        else:
            result = {"latest": None, "error": f"release feed returned {error.code}"}
    except (URLError, TimeoutError, OSError):
        result = {"latest": None, "error": "release feed offline"}
    except Exception:  # noqa: BLE001
        result = {"latest": None, "error": "release feed returned bad data"}
    _RELEASE_CACHE.update(
        {"at": current, "latest": result["latest"], "error": result["error"]}
    )
    return result


def fallback_db_path() -> Path:
    """Writable database location when the executable folder is read-only."""
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
    if not base:
        base = str(Path.home() / "AppData" / "Local")
    return Path(base) / "MotorIA" / "registry.db"


RUNNER_OUT = ROOT / "runner" / "out"
RUNNER_SPECS = ROOT / "runner" / "specs"
RUNNER_VALIDATION = ROOT / "runner" / "validation"
BENCHMARK = ROOT / "research" / "cache" / "study_results.json"
EVENT_TYPES = {"run", "audit", "note", "cycle"}
WATCH = [
    "INFORME_AUDITORIA.md",
    "PROMPT_V4.md",
    "README.md",
    "resumen.html",
    "research/load_data.py",
    "research/study_costs.py",
    "research/funding_study.py",
    "research/export_charts.py",
    "research/build_registry_seed.py",
    "research/cache/study_results.json",
    "research/cache/funding_results.json",
    "research/cache/registry_seed.json",
    "runner/run_strategy.py",
    "runner/selection_cycle.py",
    "runner/verify_registry.py",
    "runner/verify_all.py",
    "runner/verification.json",
    "runner/strategy_spec.schema.json",
    "runner/validation/CYCLE-2026-11.json",
    "runner/validation/CYCLE-2026-11-selection.json",
    "runner/validation/sensitivity/CYCLE-2026-11-full.json",
    "app/server.py",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS strategies (
  id TEXT PRIMARY KEY, name TEXT, family TEXT, timeframe TEXT,
  hypothesis TEXT, rules TEXT, risks TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS cycles (
  id TEXT PRIMARY KEY, name TEXT, created_at TEXT, pbo REAL, dsr REAL,
  dsr_threshold REAL, sr_best REAL, sr0 REAL, minbtl_years REAL,
  coverage_years REAL, trials INTEGER, wfa_min_trades INTEGER,
  wfa_folds INTEGER, wfa_total_trades INTEGER, verdict TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, strategy_id TEXT, cycle_id TEXT, version TEXT,
  created_at TEXT, label TEXT, params TEXT, costs TEXT, metrics TEXT,
  gates TEXT, verdict TEXT, artifacts TEXT, equity TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, actor TEXT, type TEXT,
  run_id TEXT, message TEXT);
"""

VERDICTS = ("APPROVED", "INCONCLUSIVE", "REJECTED")
CSV_COLUMNS = (
    "id",
    "strategy_id",
    "cycle_id",
    "version",
    "created_at",
    "label",
    "verdict",
    "trades",
    "pf_net",
    "t_stat",
    "mdd",
    "gates_pass",
    "gates_fail",
    "gates_unknown",
    "notes",
)


def runs_csv(payload: dict) -> str:
    """Return the run registry as CSV, with gate counts and no invented values."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    for run in payload.get("runs") or []:
        metrics = run.get("metrics") or {}
        gates = run.get("gates") or {}
        passed = failed = unknown = 0
        for gate in gates.values():
            result = gate.get("pass") if isinstance(gate, dict) else None
            if result is True:
                passed += 1
            elif result is False:
                failed += 1
            else:
                unknown += 1
        writer.writerow(
            [
                run.get("id", ""),
                run.get("strategy_id", ""),
                run.get("cycle_id", ""),
                run.get("version", ""),
                run.get("created_at", ""),
                run.get("label", ""),
                run.get("verdict", ""),
                metrics.get("n", ""),
                metrics.get("pf_net", ""),
                metrics.get("t_stat", ""),
                metrics.get("mdd", ""),
                passed,
                failed,
                unknown,
                run.get("notes", ""),
            ]
        )
    return out.getvalue()


REQUIRED_METRICS = ("n", "pf_net", "pf_stress", "pf_ci95", "t_stat", "mdd")
MAX_BODY_BYTES = 1024 * 1024
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}


def is_loopback_host(host: str) -> bool:
    """Return whether a bind address is local-only."""
    return host.strip().strip("[]").lower() in ALLOWED_HOSTS


def registry_writable(db: Path) -> bool:
    """Test the database folder with a real write, not a permission guess."""
    try:
        with tempfile.NamedTemporaryFile(
            dir=db.parent, prefix=".write-check-", delete=True
        ):
            return True
    except OSError:
        return False


def host_allowed(
    hostname: str, host_port: int | None, server_port: int, extra: str | None = None
) -> bool:
    """Accept loopback, plus the exact host passed with --allow-remote."""
    if host_port != server_port:
        return False
    name = hostname.strip().strip("[]").lower()
    bound = (extra or "").strip().strip("[]").lower()
    if name in ALLOWED_HOSTS or (bool(bound) and name == bound):
        return True
    if bound in {"0.0.0.0", "::"}:
        try:
            return bool(name) and ip_address(name) is not None
        except ValueError:
            return False
    return False


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(db: Path) -> sqlite3.Connection:
    con = sqlite3.connect(db)
    try:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)
        return con
    except Exception:
        # A failed PRAGMA leaves the file handle open on Windows, and the
        # corrupt-file recovery below cannot move the file while it is held.
        con.close()
        raise


def open_registry(
    path: Path, allow_fallback: bool = False
) -> tuple[sqlite3.Connection, Path]:
    """Open the registry, falling back to a writable folder for frozen builds."""
    try:
        return connect(path), path
    except (sqlite3.OperationalError, OSError) as error:
        if not (FROZEN and allow_fallback):
            raise
        fallback = fallback_db_path()
        fallback.parent.mkdir(parents=True, exist_ok=True)
        print(
            f"registry: cannot write {path} ({error}); using {fallback}",
            file=sys.stderr,
        )
        return connect(fallback), fallback
    except sqlite3.DatabaseError as error:
        # A truncated or overwritten file is not a database. Keep the damaged
        # file for inspection, then start clean so the registry still opens.
        backup = path.with_name(f"{path.name}.corrupt-{int(time.time())}")
        try:
            path.replace(backup)
        except OSError:
            backup = None
        print(
            f"registry: {path.name} was unreadable ({error}); "
            + (
                f"moved it to {backup.name} and started a new registry."
                if backup
                else "starting a new registry."
            ),
            file=sys.stderr,
        )
        return connect(path), path


def json_field(row: sqlite3.Row, key: str, default):
    raw = row[key]
    return json.loads(raw) if raw else default


def seed_db(con: sqlite3.Connection) -> None:
    if con.execute("SELECT COUNT(*) FROM runs").fetchone()[0]:
        return
    if not SEED.exists():
        print(f"[seed] {SEED} not found: starting empty")
        return
    try:
        data = json.loads(SEED.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(
            f"[seed] {SEED.name} is unreadable ({error}); starting empty.",
            file=sys.stderr,
        )
        return
    con.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
        (
            "project",
            json.dumps(
                {
                    **data["project"],
                    "dataset": data["dataset"],
                    "budget": data.get("budget", {}),
                }
            ),
        ),
    )
    for s in data["strategies"]:
        con.execute(
            "INSERT OR IGNORE INTO strategies VALUES (?,?,?,?,?,?,?,?)",
            (
                s["id"],
                s["name"],
                s["family"],
                s["timeframe"],
                s["hypothesis"],
                s["rules"],
                s["risks"],
                s["created_at"],
            ),
        )
    for c in data["cycles"]:
        con.execute(
            "INSERT OR IGNORE INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                c["id"],
                c["name"],
                c["created_at"],
                c["pbo"],
                c["dsr"],
                c.get("dsr_threshold"),
                c.get("sr_best"),
                c.get("sr0"),
                c.get("minbtl_years"),
                c.get("coverage_years"),
                c.get("trials"),
                c.get("wfa_min_trades"),
                c.get("wfa_folds"),
                c.get("wfa_total_trades"),
                c["verdict"],
                c.get("notes", ""),
            ),
        )
    for r in data["runs"]:
        con.execute(
            "INSERT OR IGNORE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                r["id"],
                r["strategy_id"],
                r["cycle_id"],
                r["version"],
                r["created_at"],
                r["label"],
                json.dumps(r["params"]),
                json.dumps(r["costs"]),
                json.dumps(r["metrics"]),
                json.dumps(r["gates"]),
                r["verdict"],
                json.dumps(r["artifacts"]),
                json.dumps(r["equity"]),
                r.get("notes", ""),
            ),
        )
    for e in data["events"]:
        con.execute(
            "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
            (e["ts"], e["actor"], e["type"], e.get("run_id"), e["message"]),
        )
    con.commit()
    print(
        f"[seed] imported {len(data['runs'])} runs / {len(data['strategies'])} strategies"
    )


def compute_gates(
    metrics: dict, costs: dict, max_mdd: float = 0.25, extra: dict | None = None
) -> dict:
    def g(value, threshold, op, ok):
        return {"value": value, "threshold": threshold, "op": op, "pass": bool(ok)}

    ci_low = float(metrics["pf_ci95"][0])
    gates = {
        "pf_net": g(metrics["pf_net"], 1.0, ">", metrics["pf_net"] > 1.0),
        "pf_ci_low": g(ci_low, 1.0, ">", ci_low > 1.0),
        "t_stat": g(metrics["t_stat"], 3.0, ">=", metrics["t_stat"] >= 3.0),
        "trades": g(int(metrics["n"]), 300, ">=", int(metrics["n"]) >= 300),
        "cost_stress_2x": g(metrics["pf_stress"], 1.0, ">", metrics["pf_stress"] > 1.0),
        "mdd_budget": g(metrics["mdd"], max_mdd, ">=", metrics["mdd"] >= -max_mdd),
        "funding": g(
            "included" if costs.get("funding") else "n/a (intraday)",
            "required",
            "=",
            True,
        ),
    }
    # Gates only the runner can evaluate (source: its result.json).
    if extra:
        if extra.get("alpha_annual") is not None:
            gates["benchmark_alpha"] = g(
                round(float(extra["alpha_annual"]), 4),
                0.0,
                ">",
                float(extra["alpha_annual"]) > 0.0,
            )
        if extra.get("plateau_pass") is not None:
            gates["plateau"] = g(
                "plano" if extra["plateau_pass"] else "pico aislado",
                "±20%",
                "=",
                bool(extra["plateau_pass"]),
            )
        if extra.get("pbo") is not None:
            gates["pbo"] = g(
                round(float(extra["pbo"]), 4), 0.20, "≤", float(extra["pbo"]) <= 0.20
            )
        if extra.get("dsr") is not None:
            gates["dsr"] = g(
                round(float(extra["dsr"]), 4), 0.95, "≥", float(extra["dsr"]) >= 0.95
            )
        if extra.get("wfa_min_trades") is not None:
            gates["wfa"] = g(
                int(extra["wfa_min_trades"]),
                30,
                "≥",
                int(extra["wfa_min_trades"]) >= 30,
            )
    return gates


def verdict_for(metrics: dict, gates: dict) -> tuple[str, str]:
    if (
        metrics["pf_net"] <= 1.0
        or not gates["cost_stress_2x"]["pass"]
        or not gates["mdd_budget"]["pass"]
    ):
        return "REJECTED", "Net PF, cost stress or MDD out of budget"
    if gates.get("pbo", {}).get("pass") is False:
        return (
            "REJECTED",
            "PBO out of threshold: selection does not distinguish signal from noise",
        )
    if gates.get("dsr", {}).get("pass") is False:
        return (
            "REJECTED",
            "DSR out of threshold: Sharpe does not survive adjustment by multiple tests",
        )
    if gates.get("benchmark_alpha", {}).get("pass") is False:
        return "REJECTED", "null or negative alpha vs buy & hold"
    if gates.get("plateau", {}).get("pass") is False:
        return "REJECTED", "performance concentrated in an isolated peak of parameters"
    if not (
        gates["trades"]["pass"]
        and gates["t_stat"]["pass"]
        and gates["pf_ci_low"]["pass"]
    ):
        return "INCONCLUSIVE", "without statistical power (trades, t-stat or PF CI)"
    if gates.get("wfa", {}).get("pass") is False:
        return "INCONCLUSIVE", "no statistical power due to folding in the walk-forward"
    return "APPROVED", ""


_FILE_HASHES: dict[str, tuple[int, int, str]] = {}


def project_files() -> list[dict]:
    """Watched files with a hash, reusing the hash while the file is unchanged."""
    rows = []
    for rel in WATCH:
        p = ROOT / rel
        if not p.exists():
            rows.append({"path": rel, "exists": False})
            continue
        stat = p.stat()
        cached = _FILE_HASHES.get(rel)
        if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            digest = cached[2]
        else:
            digest = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
            _FILE_HASHES[rel] = (stat.st_mtime_ns, stat.st_size, digest)
        rows.append(
            {
                "path": rel,
                "exists": True,
                "bytes": stat.st_size,
                "mtime": datetime.fromtimestamp(stat.st_mtime, timezone.utc).strftime(
                    "%Y-%m-%d %H:%MZ"
                ),
                "sha256": digest,
            }
        )
    return rows


class Handler(BaseHTTPRequestHandler):
    server_version = "BTCRegistry/1.0"
    db: Path = DB_DEFAULT

    def log_message(self, fmt: str, *args) -> None:
        sys.stdout.write(f"{now()} {self.address_string()} {fmt % args}\n")

    # ---------------------------------------------------------------- plumbing
    def send_json(self, payload, status=HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path, ctype: str) -> None:
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            raise ValueError("empty body")
        if length > MAX_BODY_BYTES:
            raise ValueError(f"body exceeds {MAX_BODY_BYTES} bytes")
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("body must be a JSON object")
        return payload

    def request_host(self) -> tuple[str, int | None, bool]:
        try:
            host = urlparse(f"//{self.headers.get('Host', '')}")
            port = host.port
        except ValueError:
            return "", None, False
        if port is None and self.server.server_port == 80:
            port = 80
        return (host.hostname or "").lower(), port, True

    def host_rejection(self) -> tuple[dict, int] | None:
        """Reject a request whose Host is not this loopback server."""
        hostname, host_port, valid = self.request_host()
        if not valid or not host_allowed(
            hostname,
            host_port,
            self.server.server_port,
            getattr(self.server, "allowed_host", None),
        ):
            return (
                {
                    "error": "host not allowed: use a loopback host or an address allowed by --allow-remote"
                },
                HTTPStatus.FORBIDDEN,
            )
        return None

    def post_rejection(self) -> tuple[dict, int] | None:
        """Reject a POST that is not same-origin JSON of a sane size."""
        ctype = (
            (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        )
        if ctype != "application/json":
            return (
                {"error": "content type must be application/json"},
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
            )

        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length or 0)
        except ValueError:
            return {"error": "invalid Content-Length"}, HTTPStatus.BAD_REQUEST
        if length <= 0:
            return {"error": "Content-Length is required"}, HTTPStatus.LENGTH_REQUIRED
        if length > MAX_BODY_BYTES:
            return (
                {"error": f"body exceeds {MAX_BODY_BYTES} bytes"},
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )

        origin = self.headers.get("Origin")
        if origin:
            hostname, host_port, _valid = self.request_host()
            parsed = urlparse(origin)
            try:
                origin_port = parsed.port
            except ValueError:
                return ({"error": "cross-origin POST rejected"}, HTTPStatus.FORBIDDEN)
            if origin_port is None:
                if parsed.scheme == "http":
                    origin_port = 80
                elif parsed.scheme == "https":
                    origin_port = 443
            if (
                parsed.scheme not in ("http", "https")
                or (parsed.hostname or "").lower() != hostname
                or origin_port != host_port
            ):
                return ({"error": "cross-origin POST rejected"}, HTTPStatus.FORBIDDEN)
        return None

    # -------------------------------------------------------------------- API
    def state(self) -> dict:
        con = connect(self.db)
        try:
            meta = con.execute("SELECT value FROM meta WHERE key='project'").fetchone()
            project = json.loads(meta["value"]) if meta else {}
            strategies = [
                dict(r)
                for r in con.execute(
                    "SELECT * FROM strategies ORDER BY family, timeframe, id"
                )
            ]
            cycles = []
            for r in con.execute("SELECT * FROM cycles ORDER BY created_at DESC"):
                d = dict(r)
                d["gates"] = {
                    "pbo": {
                        "value": d["pbo"],
                        "threshold": 0.20,
                        "pass": d["pbo"] is not None and d["pbo"] <= 0.20,
                    },
                    "dsr": {
                        "value": d["dsr"],
                        "threshold": 0.95,
                        "pass": d["dsr"] is not None and d["dsr"] >= 0.95,
                    },
                    "minbtl": {
                        "value": d["minbtl_years"],
                        "threshold": d["coverage_years"],
                        "pass": d["minbtl_years"] is not None
                        and d["minbtl_years"] <= (d["coverage_years"] or 0),
                    },
                    "wfa": {
                        "value": d["wfa_min_trades"],
                        "threshold": 30,
                        "pass": d["wfa_min_trades"] is not None
                        and d["wfa_min_trades"] >= 30,
                    },
                }
                cycles.append(d)
            runs = []
            for r in con.execute("SELECT * FROM runs ORDER BY created_at DESC, id"):
                runs.append(
                    {
                        "id": r["id"],
                        "strategy_id": r["strategy_id"],
                        "cycle_id": r["cycle_id"],
                        "version": r["version"],
                        "created_at": r["created_at"],
                        "label": r["label"],
                        "params": json_field(r, "params", {}),
                        "costs": json_field(r, "costs", {}),
                        "metrics": json_field(r, "metrics", {}),
                        "gates": json_field(r, "gates", {}),
                        "verdict": r["verdict"],
                        "artifacts": json_field(r, "artifacts", {}),
                        "equity": json_field(r, "equity", []),
                        "notes": r["notes"],
                    }
                )
            events = [
                dict(r)
                for r in con.execute("SELECT * FROM events ORDER BY id DESC LIMIT 500")
            ]
            project = {**project, "app_version": APP_VERSION}
            return {
                "project": project,
                "strategies": strategies,
                "cycles": cycles,
                "runs": runs,
                "events": events,
                "files": project_files(),
                "generated_at": now(),
            }
        finally:
            con.close()

    def health(self) -> dict:
        """Liveness plus the integrity facts a caller actually wants.

        `ok` stays a plain liveness flag; `integrity` carries whether the stored
        metrics still reproduce and whether the artifacts agree with the cycle.
        Nothing here runs a backtest: it reads artifacts, so it is cheap enough
        to poll.
        """
        out = {
            "ok": True,
            "ts": now(),
            "db": str(self.db),
            "runs": None,
            "writable": registry_writable(self.db),
            "integrity": {
                "verified": None,
                "failures": None,
                "data_hash": None,
                "artifacts_unknown_gates": None,
                "cycle_matches_artifacts": None,
            },
        }
        try:
            out["runs"] = self.count_runs()
        except Exception as exc:  # noqa: BLE001
            out["ok"] = False
            out["error"] = f"db: {exc}"
            return out

        integ = out["integrity"]
        vpath = ROOT / "runner" / "verification.json"
        if vpath.exists():
            try:
                ver = json.loads(vpath.read_text(encoding="utf-8"))
                integ["verified"] = ver.get("checked")
                integ["failures"] = ver.get("failures")
                integ["data_hash"] = ver.get("data_hash")
            except Exception:  # noqa: BLE001
                pass

        unknown = 0
        artifact_cycles = set()
        for path in sorted(RUNNER_OUT.glob("*.json")):
            try:
                art = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            unknown += sum(
                1 for g in (art.get("gates") or {}).values() if g.get("pass") is None
            )
            if art.get("cycle_id"):
                artifact_cycles.add(art["cycle_id"])
        integ["artifacts_unknown_gates"] = unknown

        cands = sorted(
            RUNNER_VALIDATION.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if cands:
            try:
                newest = json.loads(cands[0].read_text(encoding="utf-8"))
                integ["cycle"] = newest.get("cycle_id")
                integ["cycle_matches_artifacts"] = (
                    not artifact_cycles or artifact_cycles == {newest.get("cycle_id")}
                )
            except Exception:  # noqa: BLE001
                pass
        return out

    def runner_results(self) -> dict:
        """Deterministic runner artifacts (runner/out/*.json), newest first."""
        results, specs = [], []
        for path in sorted(RUNNER_OUT.glob("*.json")):
            try:
                r = json.loads(path.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                results.append({"error": f"{path.name}: {exc}"})
                continue
            r["_file"] = path.name
            r["_bytes"] = path.stat().st_size
            results.append(r)
        for path in sorted(RUNNER_SPECS.glob("*.json")):
            try:
                s = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            specs.append(
                {
                    "file": path.name,
                    "id": s.get("id"),
                    "label": s.get("label"),
                    "version": s.get("version"),
                    "family": s.get("family"),
                    "timeframe": s.get("timeframe_signal"),
                    "rule": (s.get("entry") or {}).get("rule"),
                    "params": s.get("params", {}),
                    "trials_declared": (s.get("validation") or {}).get(
                        "trials_declared"
                    ),
                }
            )
        validation = None
        if RUNNER_VALIDATION.is_dir():
            cands = sorted(
                RUNNER_VALIDATION.glob("*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if cands:
                path = cands[0]
                try:
                    validation = json.loads(path.read_text(encoding="utf-8"))
                except Exception as exc:  # noqa: BLE001
                    validation = {"error": f"{path.name}: {exc}"}
                validation["_file"] = str(path.relative_to(ROOT)).replace("\\", "/")
                validation["_bytes"] = path.stat().st_size
        verification = None
        vpath = ROOT / "runner" / "verification.json"
        if vpath.exists():
            try:
                verification = json.loads(vpath.read_text(encoding="utf-8"))
                verification["_file"] = "runner/verification.json"
                verification["_mtime"] = datetime.fromtimestamp(
                    vpath.stat().st_mtime, timezone.utc
                ).strftime("%Y-%m-%d %H:%M")
            except Exception as exc:  # noqa: BLE001
                verification = {"error": f"{vpath.name}: {exc}"}
        sensitivity = None
        spath = RUNNER_VALIDATION / "sensitivity" / "CYCLE-2026-11-full.json"
        if spath.exists():
            try:
                sensitivity = json.loads(spath.read_text(encoding="utf-8"))
                sensitivity["_file"] = str(spath.relative_to(ROOT)).replace("\\", "/")
            except Exception as exc:  # noqa: BLE001
                sensitivity = {"error": f"{spath.name}: {exc}"}
        universe = []
        udir = ROOT / "runner" / "out-universe"
        if udir.is_dir():
            for upath in sorted(udir.glob("*.json")):
                try:
                    art = json.loads(upath.read_text(encoding="utf-8"))
                    art["_file"] = str(upath.relative_to(ROOT)).replace("\\", "/")
                    universe.append(art)
                except Exception:  # noqa: BLE001 (a broken artifact does not break the view)
                    continue
        # Buy & hold lives in the study cache, not in a runner artefact: it is a
        # benchmark for the registry view, not a strategy run. The cards show its
        # aggregate metrics and, when the cache carries the monthly curve, the
        # comparison chart draws it next to every registered variant.
        benchmark = None
        if BENCHMARK.is_file():
            try:
                value = json.loads(BENCHMARK.read_text(encoding="utf-8")).get(
                    "buy_and_hold"
                )
                if isinstance(value, dict):
                    benchmark = {**value, "_file": "research/cache/study_results.json"}
            except (OSError, json.JSONDecodeError) as exc:
                benchmark = {"error": f"{BENCHMARK.name}: {exc}"}
        return {
            "results": sorted(results, key=lambda r: (r.get("spec_id") or "").lower()),
            "specs": specs,
            "validation": validation,
            "verification": verification,
            "sensitivity": sensitivity,
            "universe": universe,
            "benchmark": benchmark,
            "db_runs": self.count_runs(),
        }

    def count_runs(self) -> int:
        con = connect(self.db)
        try:
            return int(con.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
        finally:
            con.close()

    def create_run(self) -> tuple[dict, int]:
        try:
            body = self.read_body()
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST
        missing = [
            k for k in ("strategy_id", "label", "metrics", "costs") if k not in body
        ]
        if missing:
            return {"error": f"missing fields: {missing}"}, HTTPStatus.BAD_REQUEST
        # A list or a string here used to pass the key test and then crash the
        # gate code with a TypeError. A JSON body is a client error.
        metrics = body["metrics"]
        if not isinstance(metrics, dict):
            return {"error": "metrics must be a JSON object"}, HTTPStatus.BAD_REQUEST
        costs = body["costs"]
        if not isinstance(costs, dict):
            return {"error": "costs must be a JSON object"}, HTTPStatus.BAD_REQUEST
        # The log is evidence: a synthetic fixture's numbers must never enter it,
        # even if a client posts them directly.
        if body.get("synthetic"):
            return (
                {"error": "a synthetic run is not recorded: the log is evidence"},
                HTTPStatus.UNPROCESSABLE_ENTITY,
            )
        bad = [k for k in REQUIRED_METRICS if k not in metrics]
        if bad:
            return {"error": f"missing metrics: {bad}"}, HTTPStatus.BAD_REQUEST
        if not (isinstance(metrics["pf_ci95"], list) and len(metrics["pf_ci95"]) == 2):
            return {
                "error": "metrics.pf_ci95 should be [low, high]"
            }, HTTPStatus.BAD_REQUEST

        con = connect(self.db)
        try:
            if not con.execute(
                "SELECT 1 FROM strategies WHERE id=?", (body["strategy_id"],)
            ).fetchone():
                return {"error": "unknown strategy_id"}, HTTPStatus.BAD_REQUEST
            cycle_id = body.get("cycle_id", "CYCLE-2026-11")
            cyc = con.execute("SELECT * FROM cycles WHERE id=?", (cycle_id,)).fetchone()
            if not cyc:
                return {"error": "unknown cycle_id"}, HTTPStatus.BAD_REQUEST
            run_id = (
                f"{body['strategy_id']}-v{body.get('version', '1.0.1')}-{body['label']}"
            )
            if con.execute("SELECT 1 FROM runs WHERE id=?", (run_id,)).fetchone():
                return {
                    "error": f"run already registered: {run_id} (append-only)"
                }, HTTPStatus.CONFLICT

            gates = compute_gates(metrics, body["costs"], extra=body)
            verdict, reason = verdict_for(metrics, gates)
            cycle_ok = (cyc["pbo"] or 0) <= 0.20 and (cyc["dsr"] or 0) >= 0.95
            if verdict == "APPROVED" and not cycle_ok:
                verdict, reason = (
                    "INCONCLUSIVE",
                    "cycle does not exceed PBO/DSR; approval blocked",
                )

            runner_verdict = body.get("runner_verdict")
            conflict = None
            if runner_verdict and runner_verdict != verdict:
                conflict = (
                    f"verdict mismatch in {run_id}: runner {runner_verdict} vs "
                    f"registry {verdict} (the runner evaluates 12 gates, the registry "
                    f"{len(gates)})"
                )

            con.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    body["strategy_id"],
                    cycle_id,
                    body.get("version", "1.0.1"),
                    now(),
                    body["label"],
                    json.dumps(body.get("params", {})),
                    json.dumps(body["costs"]),
                    json.dumps(metrics),
                    json.dumps(gates),
                    verdict,
                    json.dumps(body.get("artifacts", {})),
                    json.dumps(body.get("equity", [])),
                    body.get("notes", ""),
                ),
            )
            con.execute(
                "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                (
                    now(),
                    body.get("actor", "runner"),
                    "run",
                    run_id,
                    f"run registered: net PF {metrics['pf_net']} · verdict {verdict}"
                    + (f" ({reason})" if reason else ""),
                ),
            )
            if conflict:
                con.execute(
                    "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                    (now(), "system", "audit", run_id, conflict),
                )
            con.commit()
            return {
                "id": run_id,
                "verdict": verdict,
                "gates": gates,
                "reason": reason,
                "runner_verdict": runner_verdict,
                "conflict": conflict,
            }, HTTPStatus.CREATED
        finally:
            con.close()

    def create_cycle(self) -> tuple[dict, int]:
        """Register a measured selection cycle (PBO/DSR/MinBTL/WFA).

        The server does not trust the numbers blindly: it requires the validation
        artifact the client claims to quote, and refuses the insert when the
        artifact's own figures disagree with the payload.
        """
        try:
            body = self.read_body()
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST
        missing = [
            k
            for k in (
                "id",
                "name",
                "pbo",
                "dsr",
                "minbtl_years",
                "coverage_years",
                "wfa_min_trades",
                "validation_ref",
            )
            if k not in body
        ]
        if missing:
            return {"error": f"missing fields: {missing}"}, HTTPStatus.BAD_REQUEST

        ref = body["validation_ref"]
        artifact = None
        path = (ROOT / ref).resolve()
        if not path.is_relative_to(ROOT) or not path.exists():
            return {"error": f"validation_ref not found: {ref}"}, HTTPStatus.BAD_REQUEST
        artifact = json.loads(path.read_text(encoding="utf-8"))
        checks = {
            "pbo": (artifact.get("pbo") or {}).get("pbo"),
            "dsr": (artifact.get("dsr") or {}).get("dsr"),
            "minbtl_years": (artifact.get("minbtl") or {}).get("minbtl_years"),
            "wfa_min_trades": (artifact.get("wfa") or {}).get("min_trades_per_fold"),
        }
        drift = [
            k
            for k, v in checks.items()
            if v is not None and abs(float(v) - float(body[k])) > 1e-6
        ]
        if drift:
            return {
                "error": f"figures do not match the artifact: {drift}"
            }, HTTPStatus.CONFLICT

        pbo, dsr = float(body["pbo"]), float(body["dsr"])
        minbtl, cover = float(body["minbtl_years"]), float(body["coverage_years"])
        wfa = int(body["wfa_min_trades"])
        ok = pbo <= 0.20 and dsr >= 0.95 and minbtl <= cover and wfa >= 30
        verdict = "APPROVED" if ok else "REJECTED"

        con = connect(self.db)
        try:
            if con.execute("SELECT 1 FROM cycles WHERE id=?", (body["id"],)).fetchone():
                return {
                    "error": f"cycle already registered: {body['id']} (append-only)"
                }, HTTPStatus.CONFLICT
            con.execute(
                "INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    body["id"],
                    body["name"],
                    now(),
                    pbo,
                    dsr,
                    0.95,
                    body.get("sr_best"),
                    body.get("sr0"),
                    minbtl,
                    cover,
                    int(body.get("trials") or 0),
                    wfa,
                    int(body.get("wfa_folds") or 0),
                    int(body.get("wfa_total_trades") or 0),
                    verdict,
                    body.get("notes", ""),
                ),
            )
            con.execute(
                "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                (
                    now(),
                    body.get("actor", "runner"),
                    "cycle",
                    None,
                    f"cycle {body['id']} registered: PBO {pbo:.3f} · DSR {dsr:.3f} · "
                    f"MinBTL {minbtl:.1f}a · WFA {wfa} trades/fold → {verdict}",
                ),
            )
            con.commit()
            return {
                "id": body["id"],
                "verdict": verdict,
                "validation_ref": ref,
            }, HTTPStatus.CREATED
        finally:
            con.close()

    def create_event(self) -> tuple[dict, int]:
        try:
            body = self.read_body()
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST
        message = body.get("message")
        if not isinstance(message, str) or not message.strip():
            return {
                "error": "message must be a non-empty string"
            }, HTTPStatus.BAD_REQUEST
        # A misspelled kind must not be silently downgraded to `note`: an audit
        # that arrives as a note loses its meaning in the log.
        unknown = [k for k in body if k not in ("type", "actor", "run_id", "message")]
        if unknown:
            return {
                "error": f"unknown fields: {unknown}; use 'type', not 'kind'"
            }, HTTPStatus.BAD_REQUEST
        kind = body.get("type", "note")
        # A list or object here used to raise TypeError inside the set test and
        # return a 500. A JSON body is a client error, not a server crash.
        if not isinstance(kind, str):
            return {"error": "type must be a string"}, HTTPStatus.BAD_REQUEST
        if kind not in EVENT_TYPES:
            return {
                "error": f"invalid type: {kind!r}; valid: {sorted(EVENT_TYPES)}"
            }, HTTPStatus.BAD_REQUEST
        actor = body.get("actor", "human")
        if not isinstance(actor, str) or not actor.strip():
            return {"error": "actor must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        run_id = body.get("run_id")
        if run_id is not None and not isinstance(run_id, str):
            return {"error": "run_id must be a string"}, HTTPStatus.BAD_REQUEST
        if isinstance(run_id, str) and not run_id.strip():
            run_id = None
        if kind == "run" and not run_id:
            return {"error": "a 'run' event needs run_id"}, HTTPStatus.BAD_REQUEST
        con = connect(self.db)
        try:
            stamp = now()
            cur = con.execute(
                "INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                (stamp, actor.strip(), kind, run_id, message),
            )
            con.commit()
            return {"id": cur.lastrowid, "ts": stamp, "type": kind}, HTTPStatus.CREATED
        finally:
            con.close()

    # ------------------------------------------------------------- HTTP verbs
    def do_GET(self) -> None:  # noqa: N802
        rejection = self.host_rejection()
        if rejection:
            self.close_connection = True
            payload, status = rejection
            return self.send_json(payload, status)
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            return self.send_file(UI / "index.html", "text/html; charset=utf-8")
        if path == "/app.js":
            return self.send_file(UI / "app.js", "text/javascript; charset=utf-8")
        if path == "/picks.js":
            return self.send_file(UI / "picks.js", "text/javascript; charset=utf-8")
        if path == "/risk.js":
            return self.send_file(UI / "risk.js", "text/javascript; charset=utf-8")
        if path == "/underwater.js":
            return self.send_file(
                UI / "underwater.js", "text/javascript; charset=utf-8"
            )
        if path == "/months.js":
            return self.send_file(UI / "months.js", "text/javascript; charset=utf-8")
        if path == "/sparkline.js":
            return self.send_file(UI / "sparkline.js", "text/javascript; charset=utf-8")
        if path == "/walkforward.js":
            return self.send_file(
                UI / "walkforward.js", "text/javascript; charset=utf-8"
            )
        if path == "/doctor.js":
            return self.send_file(UI / "doctor.js", "text/javascript; charset=utf-8")
        if path == "/coverage.js":
            return self.send_file(UI / "coverage.js", "text/javascript; charset=utf-8")
        if path == "/paper.js":
            return self.send_file(UI / "paper.js", "text/javascript; charset=utf-8")
        if path == "/update.js":
            return self.send_file(UI / "update.js", "text/javascript; charset=utf-8")
        if path == "/style.css":
            return self.send_file(UI / "style.css", "text/css; charset=utf-8")
        if path == "/api/state":
            return self.send_json(self.state())
        if path == "/api/health":
            return self.send_json(self.health())
        if path == "/api/results":
            return self.send_json(self.runner_results())
        if path == "/api/release":
            return self.send_json({"current": APP_VERSION, **release_info()})
        if path == "/api/update":
            query = parse_qs(urlparse(self.path).query)
            force = query.get("force", ["0"])[0].lower() in ("1", "true", "yes")
            try:
                payload = update_check.update_status(force=force)
            except Exception:  # noqa: BLE001 - the check is optional, the server is not
                payload = update_check.unknown_status()
            return self.send_json(payload)
        if path == "/api/export.csv":
            body = runs_csv(self.state()).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header(
                "Content-Disposition", 'attachment; filename="registry_runs.csv"'
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if path == "/api/export":
            payload = self.state()
            body = json.dumps(payload, indent=1, ensure_ascii=False).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header(
                "Content-Disposition", 'attachment; filename="registry_export.json"'
            )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        return self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        rejection = self.host_rejection()
        if not rejection:
            rejection = self.post_rejection()
        if rejection:
            self.close_connection = True
            payload, status = rejection
            return self.send_json(payload, status)
        path = urlparse(self.path).path
        if path == "/api/runs":
            payload, status = self.create_run()
            return self.send_json(payload, status)
        if path == "/api/events":
            payload, status = self.create_event()
            return self.send_json(payload, status)
        if path == "/api/cycles":
            payload, status = self.create_cycle()
            return self.send_json(payload, status)
        return self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)


def bind_host(value: str) -> str:
    """A bare bind address, not a URL and not host:port."""
    text = value.strip()
    if not text:
        raise argparse.ArgumentTypeError("host must not be empty")
    if "://" in text or "/" in text:
        raise argparse.ArgumentTypeError(
            "host must be a bare address, not a URL; pass the port with --port"
        )
    if text.startswith("["):
        end = text.find("]")
        if end < 0 or text[end + 1 :]:
            raise argparse.ArgumentTypeError(
                "host must be a bare address, not host:port; pass the port with --port"
            )
        return text[1:end]
    if text.count(":") == 1:
        raise argparse.ArgumentTypeError(
            "host must be a bare address, not host:port; pass the port with --port"
        )
    return text


def port_number(value: str) -> int:
    """A TCP port this process can bind, or a sentence the user can act on."""
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: '{value}'") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def main() -> None:
    ap = argparse.ArgumentParser(epilog="made by ezur")
    ap.add_argument(
        "--version", action="version", version=f"Motor IA Registry {APP_VERSION}"
    )
    ap.add_argument("--port", type=port_number, default=8787)
    ap.add_argument("--host", type=bind_host, default="127.0.0.1")
    ap.add_argument(
        "--allow-remote",
        action="store_true",
        help="bind a non-loopback host (no authentication)",
    )
    ap.add_argument("--db", type=Path, default=DB_DEFAULT)
    args = ap.parse_args()

    if not is_loopback_host(args.host) and not args.allow_remote:
        ap.error(
            "--host must be loopback; pass --allow-remote to expose the "
            "unauthenticated dashboard"
        )
    if not is_loopback_host(args.host):
        print(
            f"warning: the registry has no authentication and is bound to {args.host}",
            file=sys.stderr,
        )

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        con, args.db = open_registry(args.db, allow_fallback=args.db == DB_DEFAULT)
    except (sqlite3.OperationalError, OSError) as error:
        ap.error(
            f"cannot open registry database {args.db}: {error}. "
            "Choose a writable --db path."
        )
    seed_db(con)
    con.close()
    Handler.db = args.db
    try:
        httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as error:
        reason = error.strerror or str(error)
        ap.error(
            f"cannot listen on {args.host}:{args.port}: {reason}. "
            "Use --host or --port to choose another address."
        )
    # The Host guard accepts the exact address chosen with --allow-remote;
    # binding alone used to answer 403 to every request from that network.
    httpd.allowed_host = (
        None if is_loopback_host(args.host) else args.host.strip().strip("[]").lower()
    )
    print(f"registry: http://{args.host}:{args.port}  db={args.db}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
