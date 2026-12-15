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
import math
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


def ui_assets() -> dict[str, str]:
    """Name one route for every script and stylesheet the page asks for.

    The page is the source of truth. A dashboard module used to load from the
    local browser fixture and return 404 here, so the shipped page stayed on
    its loading skeleton. Reading index.html keeps the two lists together.
    """
    try:
        page = (UI / "index.html").read_text(encoding="utf-8")
    except OSError:
        return {}
    names = re.findall(r'(?:src|href)="/([\w.-]+\.(?:js|css))"', page)
    return {f"/{name}": name for name in names}


UI_ASSETS = ui_assets()


def ui_content_type(name: str) -> str:
    if name.endswith(".css"):
        return "text/css; charset=utf-8"
    return "text/javascript; charset=utf-8"


def read_version() -> str:
    """The release marker is the only version source; dev and frozen both read it."""
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "dev"


APP_VERSION = read_version()
STARTED_MONO = time.monotonic()
RELEASES_API = "https://api.github.com/repos/ezurinho/motor-ia-estrategias-btc/releases/latest"
_RELEASE_CACHE: dict[str, object] = {"at": 0.0, "latest": None, "error": None}


def release_info(now: float | None = None) -> dict:
    """Latest public tag, with a short timeout and a cached answer.

    The registry stays usable offline. A failed check is reported as failed; it
    never turns the installed version into a made-up latest version.
    """
    current = time.time() if now is None else now
    cached_at = float(_RELEASE_CACHE.get("at") or 0)
    if cached_at and current - cached_at < 600:
        return {"latest": _RELEASE_CACHE.get("latest"), "error": _RELEASE_CACHE.get("error")}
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
            result = {"latest": None, "error": "private release feed; set GH_TOKEN to check"}
        else:
            result = {"latest": None, "error": f"release feed returned {error.code}"}
    except (URLError, TimeoutError, OSError):
        result = {"latest": None, "error": "release feed offline"}
    except Exception:  # noqa: BLE001
        result = {"latest": None, "error": "release feed returned bad data"}
    _RELEASE_CACHE.update({"at": current, "latest": result["latest"], "error": result["error"]})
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
    "id", "strategy_id", "cycle_id", "version", "created_at", "label",
    "verdict", "trades", "pf_net", "t_stat", "mdd", "gates_pass",
    "gates_fail", "gates_unknown", "notes",
)
EVENT_COLUMNS = ("id", "ts", "actor", "type", "run_id", "message")

# A spreadsheet runs a cell that starts with any of these as a formula. OWASP's
# CSV-injection page lists the ASCII ones and their full-width variants.
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")


def csv_cell(value):
    """A CSV cell a spreadsheet reads as text, never as a formula.

    Numbers stay numbers so a reader can sum them; anything else that would
    start a formula gets the leading apostrophe OWASP recommends.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    return "'" + text if text.startswith(_FORMULA_START) else text


def finite_number(value) -> bool:
    """A JSON number that is neither a bool nor NaN/Infinity."""
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def whole_count(value) -> bool:
    """A stored count: finite, whole and inside SQLite's signed 64-bit range."""
    return finite_number(value) and float(value).is_integer() and 0 <= value <= 2**63 - 1


def real_number(value) -> float | None:
    """A finite stored number as a float, or None for text, bool or NaN."""
    return float(value) if finite_number(value) else None


def since_id_from(query: str) -> int:
    """The optional audit-log cursor: export events newer than this id.

    A page cuts the log at 500 rows; an export must not, because an audit
    trail that silently loses its oldest rows cannot reconstruct a sequence.
    """
    values = parse_qs(query).get("since_id")
    if not values:
        return 0
    try:
        since = int(values[0])
    except (TypeError, ValueError):
        return -1
    return since if since >= 0 else -1


def runs_csv(payload: dict) -> str:
    """Return the run registry as CSV, with gate counts and no invented values."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    for run in payload.get("runs") or []:
        # A hand-edited cell can be valid JSON of the wrong shape. The export
        # must still produce a file instead of dying on `list.get`.
        metrics = run.get("metrics") if isinstance(run.get("metrics"), dict) else {}
        gates = run.get("gates") if isinstance(run.get("gates"), dict) else {}
        passed = failed = unknown = 0
        for gate in gates.values():
            result = gate.get("pass") if isinstance(gate, dict) else None
            if result is True:
                passed += 1
            elif result is False:
                failed += 1
            else:
                unknown += 1
        writer.writerow([csv_cell(value) for value in (
            run.get("id", ""), run.get("strategy_id", ""), run.get("cycle_id", ""),
            run.get("version", ""), run.get("created_at", ""), run.get("label", ""),
            run.get("verdict", ""), metrics.get("n", ""), metrics.get("pf_net", ""),
            metrics.get("t_stat", ""), metrics.get("mdd", ""), passed, failed,
            unknown, run.get("notes", ""),
        )])
    return out.getvalue()


def events_csv(payload: dict) -> str:
    """The audit log as CSV: the same cells, with the same formula guard."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(EVENT_COLUMNS)
    for event in payload.get("events") or []:
        if not isinstance(event, dict):
            continue
        writer.writerow([csv_cell(event.get(key, "")) for key in EVENT_COLUMNS])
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
        with tempfile.NamedTemporaryFile(dir=db.parent, prefix=".write-check-", delete=True):
            return True
    except OSError:
        return False


def host_allowed(hostname: str, host_port: int | None, server_port: int,
                 extra: str | None = None) -> bool:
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


def open_registry(path: Path, allow_fallback: bool = False) -> tuple[sqlite3.Connection, Path]:
    """Open the registry, falling back to a writable folder for frozen builds."""
    try:
        return connect(path), path
    except (sqlite3.OperationalError, OSError) as error:
        if not (FROZEN and allow_fallback):
            raise
        fallback = fallback_db_path()
        fallback.parent.mkdir(parents=True, exist_ok=True)
        print(f"registry: cannot write {path} ({error}); using {fallback}",
              file=sys.stderr)
        return connect(fallback), fallback
    except sqlite3.DatabaseError as error:
        # A truncated or overwritten file is not a database. Keep the damaged
        # file for inspection, then start clean so the registry still opens.
        backup = path.with_name(f"{path.name}.corrupt-{int(time.time())}")
        try:
            path.replace(backup)
        except OSError:
            backup = None
        print(f"registry: {path.name} was unreadable ({error}); "
              + (f"moved it to {backup.name} and started a new registry."
                 if backup else "starting a new registry."),
              file=sys.stderr)
        return connect(path), path


def shape_field(row: sqlite3.Row, key: str, default, errors: list[str]) -> dict:
    """A stored object cell; a wrong shape is named like unreadable JSON.

    `params: null` parsed fine but `params.bar` then raised in the page and the
    whole runs list failed to render. Old rows with the wrong shape are named
    in `corrupt_runs` and replaced by the empty object.
    """
    value = json_field(row, key, default, errors)
    if not isinstance(value, dict):
        errors.append(key)
        return default
    return value


def equity_field(row: sqlite3.Row, errors: list[str]) -> list:
    """A numeric capital series; text or a hole is named and dropped."""
    raw = row["equity"]
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        errors.append("equity")
        return []
    if not isinstance(value, list) or any(not finite_number(v) for v in value):
        errors.append("equity")
        return []
    return value


def corrupt_fields(row: sqlite3.Row) -> list[str]:
    """The stored run cells whose JSON parses but has the wrong shape.

    `state()` names them in `corrupt_runs`; `health()` counts them so a
    monitor sees damaged evidence without downloading the whole registry.
    """
    bad: list[str] = []
    shape_field(row, "params", {}, bad)
    shape_field(row, "costs", {}, bad)
    shape_field(row, "metrics", {}, bad)
    shape_field(row, "gates", {}, bad)
    shape_field(row, "artifacts", {}, bad)
    equity_field(row, bad)
    return bad


def json_field(row: sqlite3.Row, key: str, default, errors: list[str] | None = None):
    """A stored JSON cell, or the default when a hand-edited row is unreadable.

    The whole dashboard used to fail on one bad cell: sqlite does not check
    what a row holds, and json.loads raised inside state(). The damaged field
    is named to the caller instead of taking the page down.
    """
    raw = row[key]
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        if errors is not None:
            errors.append(key)
        return default


def seed_db(con: sqlite3.Connection) -> None:
    if con.execute("SELECT COUNT(*) FROM runs").fetchone()[0]:
        return
    if not SEED.exists():
        print(f"[seed] {SEED} not found: starting empty")
        return
    try:
        data = json.loads(SEED.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"[seed] {SEED.name} is unreadable ({error}); starting empty.",
              file=sys.stderr)
        return
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)",
                ("project", json.dumps({**data["project"], "dataset": data["dataset"],
                                        "budget": data.get("budget", {})})))
    for s in data["strategies"]:
        con.execute("INSERT OR IGNORE INTO strategies VALUES (?,?,?,?,?,?,?,?)",
                    (s["id"], s["name"], s["family"], s["timeframe"],
                     s["hypothesis"], s["rules"], s["risks"], s["created_at"]))
    for c in data["cycles"]:
        con.execute("INSERT OR IGNORE INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (c["id"], c["name"], c["created_at"], c["pbo"], c["dsr"],
                     c.get("dsr_threshold"), c.get("sr_best"), c.get("sr0"),
                     c.get("minbtl_years"), c.get("coverage_years"), c.get("trials"),
                     c.get("wfa_min_trades"), c.get("wfa_folds"), c.get("wfa_total_trades"),
                     c["verdict"], c.get("notes", "")))
    for r in data["runs"]:
        con.execute("INSERT OR IGNORE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (r["id"], r["strategy_id"], r["cycle_id"], r["version"], r["created_at"],
                     r["label"], json.dumps(r["params"]), json.dumps(r["costs"]),
                     json.dumps(r["metrics"]), json.dumps(r["gates"]), r["verdict"],
                     json.dumps(r["artifacts"]), json.dumps(r["equity"]), r.get("notes", "")))
    for e in data["events"]:
        con.execute("INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                    (e["ts"], e["actor"], e["type"], e.get("run_id"), e["message"]))
    con.commit()
    print(f"[seed] imported {len(data['runs'])} runs / {len(data['strategies'])} strategies")


def compute_gates(metrics: dict, costs: dict, max_mdd: float = 0.25, extra: dict | None = None) -> dict:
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
        "funding": g("included" if costs.get("funding") else "n/a (intraday)",
                     "required", "=", True),
    }
    # Gates only the runner can evaluate (source: its result.json).
    if extra:
        if extra.get("alpha_annual") is not None:
            gates["benchmark_alpha"] = g(round(float(extra["alpha_annual"]), 4), 0.0, ">",
                                          float(extra["alpha_annual"]) > 0.0)
        if extra.get("plateau_pass") is not None:
            gates["plateau"] = g("plano" if extra["plateau_pass"] else "pico aislado",
                                 "±20%", "=", bool(extra["plateau_pass"]))
        if extra.get("pbo") is not None:
            gates["pbo"] = g(round(float(extra["pbo"]), 4), 0.20, "≤",
                             float(extra["pbo"]) <= 0.20)
        if extra.get("dsr") is not None:
            gates["dsr"] = g(round(float(extra["dsr"]), 4), 0.95, "≥",
                             float(extra["dsr"]) >= 0.95)
        if extra.get("wfa_min_trades") is not None:
            gates["wfa"] = g(int(extra["wfa_min_trades"]), 30, "≥",
                             int(extra["wfa_min_trades"]) >= 30)
    return gates


def cycle_drift(body: dict, cycle: sqlite3.Row) -> list[str]:
    """Run figures the cited cycle does not support.

    PBO, DSR and the walk-forward trade count describe the selection
    procedure, not the run: the cycle artifact is their only source. A run
    that quotes another number than the cycle it cites would show a gate the
    cycle does not back, so it is refused, as `create_cycle` refuses a cycle
    whose figures disagree with its validation artifact.
    """
    drift = []
    for key in ("pbo", "dsr", "wfa_min_trades"):
        claimed = body.get(key)
        if claimed is None:
            continue
        stored = cycle[key]
        if stored is None:
            continue
        try:
            differs = abs(float(claimed) - float(stored)) > 1e-9
        except (TypeError, ValueError):
            differs = True
        if differs:
            drift.append(key)
    return drift


def verdict_for(metrics: dict, gates: dict) -> tuple[str, str]:
    if metrics["pf_net"] <= 1.0 or not gates["cost_stress_2x"]["pass"] or not gates["mdd_budget"]["pass"]:
        return "REJECTED", "Net PF, cost stress or MDD out of budget"
    if gates.get("pbo", {}).get("pass") is False:
        return "REJECTED", "PBO out of threshold: selection does not distinguish signal from noise"
    if gates.get("dsr", {}).get("pass") is False:
        return "REJECTED", "DSR out of threshold: Sharpe does not survive adjustment by multiple tests"
    if gates.get("benchmark_alpha", {}).get("pass") is False:
        return "REJECTED", "null or negative alpha vs buy & hold"
    if gates.get("plateau", {}).get("pass") is False:
        return "REJECTED", "performance concentrated in an isolated peak of parameters"
    if not (gates["trades"]["pass"] and gates["t_stat"]["pass"] and gates["pf_ci_low"]["pass"]):
        return "INCONCLUSIVE", "without statistical power (trades, t-stat or PF CI)"
    if gates.get("wfa", {}).get("pass") is False:
        return "INCONCLUSIVE", "no statistical power due to folding in the walk-forward"
    return "APPROVED", ""


_FILE_HASHES: dict[str, tuple[int, int, str]] = {}


def project_files() -> list[dict]:
    """Watched files with a hash, reusing the hash while the file is unchanged.

    A file can vanish or be locked between the stat and the read: an editor
    replaces it, or the runner rotates it. That is a row, not a traceback
    inside /api/state.
    """
    rows = []
    for rel in WATCH:
        p = ROOT / rel
        stat = file_stat(p)
        if stat is None:
            rows.append({"path": rel, "exists": False})
            continue
        stamp = datetime.fromtimestamp(stat.st_mtime, timezone.utc).strftime("%Y-%m-%d %H:%MZ")
        cached = _FILE_HASHES.get(rel)
        if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            digest = cached[2]
        else:
            try:
                digest = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
            except FileNotFoundError:
                _FILE_HASHES.pop(rel, None)
                rows.append({"path": rel, "exists": False})
                continue
            except OSError:
                # stat found it but the bytes cannot be read (locked, denied).
                # Saying "missing" would hide a real file; "verified" would lie.
                _FILE_HASHES.pop(rel, None)
                rows.append({"path": rel, "exists": True, "unreadable": True,
                             "bytes": stat.st_size, "mtime": stamp})
                continue
            _FILE_HASHES[rel] = (stat.st_mtime_ns, stat.st_size, digest)
        rows.append({
            "path": rel, "exists": True, "bytes": stat.st_size,
            "mtime": stamp, "sha256": digest,
        })
    return rows


def _reject_constant(name: str) -> None:
    # Python reads NaN, Infinity and -Infinity as JSON numbers; RFC 8259 does
    # not allow them. A stored NaN is written back as `NaN`, which the browser
    # cannot parse, and `int(nan)` in the gate code raised before that.
    raise ValueError(f"{name} is not a JSON number")


def file_stat(path: Path):
    """A stat result, or None when a writer removes the file mid-listing."""
    try:
        return path.stat()
    except OSError:
        return None


def file_mtime(path: Path) -> float:
    info = file_stat(path)
    return info.st_mtime if info else 0.0


def parse_json_body(raw: bytes) -> dict:
    """A request body as a JSON object, with no values the spec rejects."""
    payload = json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
    if not isinstance(payload, dict):
        raise ValueError("body must be a JSON object")
    return payload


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
        try:
            body = path.read_bytes()
        except FileNotFoundError:
            # A missing UI file is a 404, not a traceback inside the handler.
            self.send_error(HTTPStatus.NOT_FOUND)
            return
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
        return parse_json_body(self.rfile.read(length))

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
            hostname, host_port, self.server.server_port,
            getattr(self.server, "allowed_host", None),
        ):
            return ({"error": "host not allowed: use a loopback host or an address allowed by --allow-remote"},
                    HTTPStatus.FORBIDDEN)
        return None

    def post_rejection(self) -> tuple[dict, int] | None:
        """Reject a POST that is not same-origin JSON of a sane size."""
        ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        if ctype != "application/json":
            return ({"error": "content type must be application/json"},
                    HTTPStatus.UNSUPPORTED_MEDIA_TYPE)

        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length or 0)
        except ValueError:
            return {"error": "invalid Content-Length"}, HTTPStatus.BAD_REQUEST
        if length <= 0:
            return {"error": "Content-Length is required"}, HTTPStatus.LENGTH_REQUIRED
        if length > MAX_BODY_BYTES:
            return ({"error": f"body exceeds {MAX_BODY_BYTES} bytes"},
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE)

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
            if (parsed.scheme not in ("http", "https")
                    or (parsed.hostname or "").lower() != hostname
                    or origin_port != host_port):
                return ({"error": "cross-origin POST rejected"}, HTTPStatus.FORBIDDEN)
        return None

    # -------------------------------------------------------------------- API
    def state(self, event_limit: int | None = 500, since_id: int = 0) -> dict:
        con = connect(self.db)
        try:
            meta = con.execute("SELECT value FROM meta WHERE key='project'").fetchone()
            project, project_error = {}, None
            if meta:
                try:
                    project = json.loads(meta["value"])
                    if not isinstance(project, dict):
                        project, project_error = {}, "the stored project value is not an object"
                except (TypeError, ValueError) as exc:
                    # A hand-edited or half-written row used to raise here and
                    # take the whole dashboard down. Say what is wrong instead.
                    project, project_error = {}, f"the stored project value is not JSON: {exc}"
            strategies = [dict(r) for r in con.execute("SELECT * FROM strategies ORDER BY family, timeframe, id")]
            cycles = []
            for r in con.execute("SELECT * FROM cycles ORDER BY created_at DESC"):
                d = dict(r)
                # SQLite does not enforce a column type: an imported or hand-made
                # database can hold text in pbo. A raw comparison raised TypeError
                # and took the whole dashboard down. The raw value stays visible;
                # only a real finite number can pass a gate.
                pbo = real_number(d["pbo"])
                dsr = real_number(d["dsr"])
                minbtl = real_number(d["minbtl_years"])
                coverage = real_number(d["coverage_years"])
                wfa = real_number(d["wfa_min_trades"])
                d["gates"] = {
                    "pbo": {"value": d["pbo"], "threshold": 0.20,
                            "pass": pbo is not None and pbo <= 0.20},
                    "dsr": {"value": d["dsr"], "threshold": 0.95,
                            "pass": dsr is not None and dsr >= 0.95},
                    "minbtl": {"value": d["minbtl_years"], "threshold": d["coverage_years"],
                               "pass": minbtl is not None and coverage is not None
                               and minbtl <= coverage},
                    "wfa": {"value": d["wfa_min_trades"], "threshold": 30,
                            "pass": wfa is not None and wfa >= 30},
                }
                cycles.append(d)
            runs, corrupt_runs = [], []
            for r in con.execute("SELECT * FROM runs ORDER BY created_at DESC, id"):
                bad: list[str] = []
                row = {
                    "id": r["id"], "strategy_id": r["strategy_id"], "cycle_id": r["cycle_id"],
                    "version": r["version"], "created_at": r["created_at"], "label": r["label"],
                    "params": shape_field(r, "params", {}, bad),
                    "costs": shape_field(r, "costs", {}, bad),
                    "metrics": shape_field(r, "metrics", {}, bad),
                    "gates": shape_field(r, "gates", {}, bad),
                    "verdict": r["verdict"],
                    "artifacts": shape_field(r, "artifacts", {}, bad),
                    "equity": equity_field(r, bad), "notes": r["notes"],
                }
                if bad:
                    row["corrupt"] = bad
                    corrupt_runs.append({"id": r["id"], "fields": bad})
                runs.append(row)
            events_sql = "SELECT * FROM events"
            events_args: tuple = ()
            if since_id:
                events_sql += " WHERE id > ?"
                events_args = (since_id,)
            events_sql += " ORDER BY id DESC"
            if event_limit is not None:
                events_sql += " LIMIT ?"
                events_args += (event_limit,)
            events = [dict(r) for r in con.execute(events_sql, events_args)]
            # The log is cut at 500 for the page. The total lets the view say so,
            # instead of making an old audit trail look empty.
            event_total = int(con.execute("SELECT COUNT(*) FROM events").fetchone()[0])
            if project:
                project = {**project, "app_version": APP_VERSION}
            return {"project": project, "project_error": project_error,
                    "strategies": strategies, "cycles": cycles,
                    "runs": runs, "corrupt_runs": corrupt_runs,
                    "events": events, "event_total": event_total,
                    "files": project_files(), "generated_at": now()}
        finally:
            con.close()

    def health(self) -> dict:
        """Liveness plus the integrity facts a caller actually wants.

        `ok` stays a plain liveness flag; `integrity` carries whether the stored
        metrics still reproduce and whether the artifacts agree with the cycle.
        Nothing here runs a backtest: it reads artifacts, so it is cheap enough
        to poll.
        """
        info = file_stat(self.db)
        out = {"ok": True, "ts": now(), "db": str(self.db),
               "version": APP_VERSION,
               "uptime_s": int(time.monotonic() - STARTED_MONO),
               "db_bytes": info.st_size if info else None,
               "db_writable": bool(info and os.access(self.db, os.W_OK)),
               "corrupt_runs": None, "corrupt_run_ids": [],
               "writable": registry_writable(self.db),
               "runs": None, "cycles": None, "last_run_at": None, "last_event_at": None,
               "integrity": {"verified": None, "failures": None,
                             "data_hash": None, "artifacts_unknown_gates": None,
                             "cycle_matches_artifacts": None}}
        try:
            out.update(self.registry_facts())
        except Exception as exc:  # noqa: BLE001
            out["ok"] = False
            out["error"] = f"db: {exc}"
            return out

        damaged = self.corrupt_runs()
        out["corrupt_runs"] = len(damaged)
        out["corrupt_run_ids"] = [row["id"] for row in damaged[:3]]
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
            if not isinstance(art, dict):
                continue
            gates = art.get("gates")
            unknown += sum(1 for g in (gates.values() if isinstance(gates, dict) else ())
                           if not isinstance(g, dict) or g.get("pass") is None)
            if art.get("cycle_id"):
                artifact_cycles.add(art["cycle_id"])
        integ["artifacts_unknown_gates"] = unknown

        cands = sorted(RUNNER_VALIDATION.glob("*.json"),
                       key=file_mtime, reverse=True)
        if cands:
            try:
                newest = json.loads(cands[0].read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                pass
            else:
                if isinstance(newest, dict):
                    integ["cycle"] = newest.get("cycle_id")
                    integ["cycle_matches_artifacts"] = (
                        not artifact_cycles or artifact_cycles == {newest.get("cycle_id")})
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
            if not isinstance(r, dict):
                # A list or a scalar is valid JSON but not a run artifact.
                # `r["_file"]` on it raised and took down the whole view.
                results.append({"error": f"{path.name}: expected a JSON object"})
                continue
            r["_file"] = path.name
            info = file_stat(path)
            if info:
                r["_bytes"] = info.st_size
            results.append(r)
        for path in sorted(RUNNER_SPECS.glob("*.json")):
            try:
                s = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            specs.append({"file": path.name, "id": s.get("id"), "label": s.get("label"),
                          "version": s.get("version"), "family": s.get("family"),
                          "timeframe": s.get("timeframe_signal"),
                          "rule": (s.get("entry") or {}).get("rule"),
                          "params": s.get("params", {}),
                          "trials_declared": (s.get("validation") or {}).get("trials_declared")})
        validation = None
        if RUNNER_VALIDATION.is_dir():
            cands = sorted(RUNNER_VALIDATION.glob("*.json"),
                           key=file_mtime, reverse=True)
            if cands:
                path = cands[0]
                try:
                    parsed = json.loads(path.read_text(encoding="utf-8"))
                except Exception as exc:  # noqa: BLE001
                    parsed = {"error": f"{path.name}: {exc}"}
                if isinstance(parsed, dict):
                    parsed["_file"] = str(path.relative_to(ROOT)).replace("\\", "/")
                    info = file_stat(path)
                    if info:
                        parsed["_bytes"] = info.st_size
                    validation = parsed
                else:
                    validation = {"error": f"{path.name}: expected a JSON object"}
        verification = None
        vpath = ROOT / "runner" / "verification.json"
        if vpath.exists():
            try:
                parsed = json.loads(vpath.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                verification = {"error": f"{vpath.name}: {exc}"}
            else:
                if isinstance(parsed, dict):
                    verification = parsed
                    verification["_file"] = "runner/verification.json"
                    info = file_stat(vpath)
                    if info:
                        verification["_mtime"] = datetime.fromtimestamp(
                            info.st_mtime, timezone.utc).strftime("%Y-%m-%d %H:%M")
                else:
                    verification = {"error": f"{vpath.name}: expected a JSON object"}
        sensitivity = None
        spath = RUNNER_VALIDATION / "sensitivity" / "CYCLE-2026-11-full.json"
        if spath.exists():
            try:
                parsed = json.loads(spath.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                sensitivity = {"error": f"{spath.name}: {exc}"}
            else:
                if isinstance(parsed, dict):
                    sensitivity = parsed
                    sensitivity["_file"] = str(spath.relative_to(ROOT)).replace("\\", "/")
                else:
                    sensitivity = {"error": f"{spath.name}: expected a JSON object"}
        universe = []
        udir = ROOT / "runner" / "out-universe"
        if udir.is_dir():
            for upath in sorted(udir.glob("*.json")):
                try:
                    art = json.loads(upath.read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001 (a broken artifact does not break the view)
                    continue
                if not isinstance(art, dict):
                    continue
                art["_file"] = str(upath.relative_to(ROOT)).replace("\\", "/")
                universe.append(art)
        # Buy & hold lives in the study cache, not in a runner artefact: it is a
        # benchmark for the registry view, not a strategy run. The cards show its
        # aggregate metrics and, when the cache carries the monthly curve, the
        # comparison chart draws it next to every registered variant.
        benchmark = None
        if BENCHMARK.is_file():
            try:
                value = json.loads(BENCHMARK.read_text(encoding="utf-8")).get("buy_and_hold")
                if isinstance(value, dict):
                    benchmark = {**value, "_file": "research/cache/study_results.json"}
            except (OSError, json.JSONDecodeError) as exc:
                benchmark = {"error": f"{BENCHMARK.name}: {exc}"}
        return {"results": sorted(results, key=lambda r: (r.get("spec_id") or "").lower()),
                "specs": specs,
                "validation": validation,
                "verification": verification,
                "sensitivity": sensitivity,
                "universe": universe,
                "benchmark": benchmark,
                "db_runs": self.count_runs()}


    def count_runs(self) -> int:
        con = connect(self.db)
        try:
            return int(con.execute("SELECT COUNT(*) FROM runs").fetchone()[0])
        finally:
            con.close()

    def corrupt_runs(self) -> list[dict]:
        """Stored runs with a damaged JSON cell, as `{id, fields}`."""
        con = connect(self.db)
        try:
            rows = con.execute(
                "SELECT id, params, costs, metrics, gates, artifacts, equity FROM runs"
            ).fetchall()
        finally:
            con.close()
        damaged = []
        for row in rows:
            fields = corrupt_fields(row)
            if fields:
                damaged.append({"id": row["id"], "fields": fields})
        return damaged

    def registry_facts(self) -> dict:
        """Run count plus the newest timestamp of each log book.

        A scheduler that polls health needs to see a stopped registry, not
        just an open socket: `last_run_at` and `last_event_at` make the age of
        the evidence visible with one query.
        """
        con = connect(self.db)
        try:
            row = con.execute(
                "SELECT (SELECT COUNT(*) FROM runs),"
                " (SELECT MAX(created_at) FROM runs),"
                " (SELECT MAX(ts) FROM events),"
                " (SELECT COUNT(*) FROM cycles)"
            ).fetchone()
            return {"runs": int(row[0]), "last_run_at": row[1],
                    "last_event_at": row[2], "cycles": int(row[3])}
        finally:
            con.close()

    def create_run(self) -> tuple[dict, int]:
        try:
            body = self.read_body()
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST
        missing = [k for k in ("strategy_id", "label", "metrics", "costs") if k not in body]
        if missing:
            return {"error": f"missing fields: {missing}"}, HTTPStatus.BAD_REQUEST
        for key in ("strategy_id", "label"):
            if not isinstance(body[key], str) or not body[key].strip():
                return {"error": f"{key} must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        if "version" in body and not isinstance(body["version"], str):
            return {"error": "version must be a string"}, HTTPStatus.BAD_REQUEST
        cycle_id = body.get("cycle_id", "CYCLE-2026-11")
        if not isinstance(cycle_id, str) or not cycle_id.strip():
            return {"error": "cycle_id must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        notes = body.get("notes", "")
        if not isinstance(notes, str):
            return {"error": "notes must be a string"}, HTTPStatus.BAD_REQUEST
        # These gates come from the runner artifact, not from the six required
        # metrics. A text value used to reach `float()` in compute_gates and
        # close the socket with a traceback; a string "false" also passed
        # `plateau_pass` as true. Both are client errors, named before the gate
        # code runs.
        bad_extra = [key for key in ("alpha_annual", "pbo", "dsr", "wfa_min_trades")
                     if key in body and not finite_number(body[key])]
        if ("wfa_min_trades" in body and finite_number(body["wfa_min_trades"])
                and not float(body["wfa_min_trades"]).is_integer()):
            bad_extra.append("wfa_min_trades")
        if "plateau_pass" in body and not isinstance(body["plateau_pass"], bool):
            bad_extra.append("plateau_pass")
        if bad_extra:
            return ({"error": "optional fields must be finite numbers (whole for "
                              f"wfa_min_trades) or a boolean for plateau_pass: {bad_extra}"},
                    HTTPStatus.BAD_REQUEST)
        actor = body.get("actor", "runner")
        if not isinstance(actor, str) or not actor.strip():
            return {"error": "actor must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        # A list or a string here used to pass the key test and then crash the
        # gate code with a TypeError. A JSON body is a client error.
        metrics = body["metrics"]
        if not isinstance(metrics, dict):
            return {"error": "metrics must be a JSON object"}, HTTPStatus.BAD_REQUEST
        costs = body["costs"]
        if not isinstance(costs, dict):
            return {"error": "costs must be a JSON object"}, HTTPStatus.BAD_REQUEST
        # The page reads these shapes directly: `params.bar`, one entry per
        # artifact, and a numeric equity series. A stored null or string broke
        # every later render of the runs list, so the shape is checked here.
        for key in ("params", "artifacts"):
            if key in body and not isinstance(body[key], dict):
                return {"error": f"{key} must be a JSON object"}, HTTPStatus.BAD_REQUEST
        equity = body.get("equity", [])
        if not isinstance(equity, list) or any(not finite_number(v) for v in equity):
            return {"error": "equity must be a list of finite numbers"}, HTTPStatus.BAD_REQUEST
        # The log is evidence: a synthetic fixture's numbers must never enter it,
        # even if a client posts them directly.
        if body.get("synthetic"):
            return ({"error": "a synthetic run is not recorded: the log is evidence"},
                    HTTPStatus.UNPROCESSABLE_ENTITY)
        bad = [k for k in REQUIRED_METRICS if k not in metrics]
        if bad:
            return {"error": f"missing metrics: {bad}"}, HTTPStatus.BAD_REQUEST
        if not (isinstance(metrics["pf_ci95"], list) and len(metrics["pf_ci95"]) == 2):
            return {"error": "metrics.pf_ci95 should be [low, high]"}, HTTPStatus.BAD_REQUEST
        # A string or NaN in a metric used to reach the gate arithmetic and
        # raise, which closes the connection with no JSON answer. The log is
        # evidence: a number that cannot be compared is a client error.
        bad_numbers = [key for key in ("n", "pf_net", "pf_stress", "t_stat", "mdd")
                       if not finite_number(metrics.get(key))]
        if any(not finite_number(value) for value in metrics["pf_ci95"]):
            bad_numbers.append("pf_ci95")
        if bad_numbers:
            return ({"error": f"metrics must be finite numbers: {bad_numbers}"},
                    HTTPStatus.BAD_REQUEST)
        if not float(metrics["n"]).is_integer():
            return {"error": "metrics.n must be a whole number"}, HTTPStatus.BAD_REQUEST

        con = connect(self.db)
        try:
            if not con.execute("SELECT 1 FROM strategies WHERE id=?", (body["strategy_id"],)).fetchone():
                return {"error": "unknown strategy_id"}, HTTPStatus.BAD_REQUEST
            cyc = con.execute("SELECT * FROM cycles WHERE id=?", (cycle_id,)).fetchone()
            if not cyc:
                return {"error": "unknown cycle_id"}, HTTPStatus.BAD_REQUEST
            drift = cycle_drift(body, cyc)
            if drift:
                return ({"error": "figures do not match the cited cycle: "
                                  + ", ".join(drift)}, HTTPStatus.CONFLICT)
            run_id = f"{body['strategy_id']}-v{body.get('version', '1.0.1')}-{body['label']}"
            if con.execute("SELECT 1 FROM runs WHERE id=?", (run_id,)).fetchone():
                return {"error": f"run already registered: {run_id} (append-only)"}, HTTPStatus.CONFLICT

            gates = compute_gates(metrics, body["costs"], extra=body)
            verdict, reason = verdict_for(metrics, gates)
            cycle_pbo = real_number(cyc["pbo"])
            cycle_dsr = real_number(cyc["dsr"])
            cycle_ok = (cycle_pbo is not None and cycle_pbo <= 0.20
                        and cycle_dsr is not None and cycle_dsr >= 0.95)
            if verdict == "APPROVED" and not cycle_ok:
                verdict, reason = "INCONCLUSIVE", "cycle does not exceed PBO/DSR; approval blocked"

            runner_verdict = body.get("runner_verdict")
            conflict = None
            if runner_verdict and runner_verdict != verdict:
                conflict = (f"verdict mismatch in {run_id}: runner {runner_verdict} vs "
                            f"registry {verdict} (the runner evaluates 12 gates, the registry "
                            f"{len(gates)})")

            stamp = now()
            con.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (run_id, body["strategy_id"], cycle_id, body.get("version", "1.0.1"), stamp,
                         body["label"], json.dumps(body.get("params", {})), json.dumps(body["costs"]),
                         json.dumps(metrics), json.dumps(gates), verdict,
                         json.dumps(body.get("artifacts", {})),
                         json.dumps(body.get("equity", [])), notes))
            con.execute("INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                        (now(), actor, "run", run_id,
                         f"run registered: net PF {metrics['pf_net']} · verdict {verdict}"
                         + (f" ({reason})" if reason else "")))
            if conflict:
                con.execute("INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                            (stamp, "system", "audit", run_id, conflict))
            con.commit()
            # The row and its event share one stamp, and the caller gets the
            # exact time the registry stored instead of guessing or re-reading.
            return {"id": run_id, "created_at": stamp, "cycle_id": cycle_id,
                    "verdict": verdict, "gates": gates, "reason": reason,
                    "runner_verdict": runner_verdict, "conflict": conflict}, HTTPStatus.CREATED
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
        missing = [k for k in ("id", "name", "pbo", "dsr", "minbtl_years",
                               "coverage_years", "wfa_min_trades", "validation_ref")
                   if k not in body]
        if missing:
            return {"error": f"missing fields: {missing}"}, HTTPStatus.BAD_REQUEST
        for key in ("id", "name"):
            if not isinstance(body[key], str) or not body[key].strip():
                return {"error": f"{key} must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        # `float('high')` used to escape this method and close the socket with
        # no answer. Validate the figures before the artifact is read.
        bad = [key for key in ("pbo", "dsr", "minbtl_years", "coverage_years")
               if not finite_number(body[key])]
        if not whole_count(body["wfa_min_trades"]):
            bad.append("wfa_min_trades")
        if bad:
            return ({"error": f"figures must be finite numbers: {bad}"},
                    HTTPStatus.BAD_REQUEST)
        # The counts are stored as integers. A text value reached `int()` after
        # the artifact check and closed the socket, and a fraction was silently
        # truncated. Validate the whole body before the evidence is read.
        bad_counts = [key for key in ("trials", "wfa_folds", "wfa_total_trades")
                      if key in body and not whole_count(body[key])]
        bad_sr = [key for key in ("sr_best", "sr0")
                  if key in body and not finite_number(body[key])]
        if bad_counts or bad_sr:
            return ({"error": f"optional figures must be finite whole numbers: {bad_counts + bad_sr}"},
                    HTTPStatus.BAD_REQUEST)
        if "notes" in body and not isinstance(body["notes"], str):
            return {"error": "notes must be a string"}, HTTPStatus.BAD_REQUEST
        actor = body.get("actor", "runner")
        if not isinstance(actor, str) or not actor.strip():
            return {"error": "actor must be a non-empty string"}, HTTPStatus.BAD_REQUEST

        ref = body["validation_ref"]
        if not isinstance(ref, str) or not ref.strip():
            return {"error": "validation_ref must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        path = (ROOT / ref).resolve()
        if not path.is_relative_to(ROOT) or not path.exists():
            return {"error": f"validation_ref not found: {ref}"}, HTTPStatus.BAD_REQUEST
        try:
            artifact = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            # A ref to a text file or a half-written artifact used to raise
            # here, and the client got a closed socket instead of an answer.
            return ({"error": f"validation_ref is not readable JSON: {ref} ({exc})"},
                    HTTPStatus.UNPROCESSABLE_ENTITY)
        if not isinstance(artifact, dict):
            return ({"error": f"validation artifact must be a JSON object: {ref}"},
                    HTTPStatus.UNPROCESSABLE_ENTITY)
        # Each figure lives in its own section. A ref to some other JSON file
        # (or an old format) must not register a cycle with no evidence.
        sections = {}
        for name in ("pbo", "dsr", "minbtl", "wfa"):
            section = artifact.get(name)
            if not isinstance(section, dict):
                return ({"error": f"validation artifact has no {name} section: {ref}"},
                        HTTPStatus.UNPROCESSABLE_ENTITY)
            sections[name] = section
        checks = {
            "pbo": sections["pbo"].get("pbo"),
            "dsr": sections["dsr"].get("dsr"),
            "minbtl_years": sections["minbtl"].get("minbtl_years"),
            "wfa_min_trades": sections["wfa"].get("min_trades_per_fold"),
        }
        bad_ref = [key for key, value in checks.items() if not finite_number(value)]
        if bad_ref:
            return ({"error": f"validation artifact figures must be finite numbers: {bad_ref}"},
                    HTTPStatus.UNPROCESSABLE_ENTITY)
        drift = [k for k, v in checks.items()
                 if abs(float(v) - float(body[k])) > 1e-6]
        if drift:
            return {"error": f"figures do not match the artifact: {drift}"}, HTTPStatus.CONFLICT

        pbo, dsr = float(body["pbo"]), float(body["dsr"])
        minbtl, cover = float(body["minbtl_years"]), float(body["coverage_years"])
        wfa = int(body["wfa_min_trades"])
        ok = pbo <= 0.20 and dsr >= 0.95 and minbtl <= cover and wfa >= 30
        verdict = "APPROVED" if ok else "REJECTED"
        stamp = now()

        con = connect(self.db)
        try:
            if con.execute("SELECT 1 FROM cycles WHERE id=?", (body["id"],)).fetchone():
                return {"error": f"cycle already registered: {body['id']} (append-only)"}, HTTPStatus.CONFLICT
            con.execute("INSERT INTO cycles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (body["id"], body["name"], stamp, pbo, dsr, 0.95,
                         body.get("sr_best"), body.get("sr0"), minbtl, cover,
                         int(body.get("trials") or 0), wfa,
                         int(body.get("wfa_folds") or 0), int(body.get("wfa_total_trades") or 0),
                         verdict, body.get("notes", "")))
            con.execute("INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                        (stamp, actor, "cycle", None,
                         f"cycle {body['id']} registered: PBO {pbo:.3f} · DSR {dsr:.3f} · "
                         f"MinBTL {minbtl:.1f}a · WFA {wfa} trades/fold → {verdict}"))
            con.commit()
            return {"id": body["id"], "created_at": stamp, "verdict": verdict,
                    "validation_ref": ref}, HTTPStatus.CREATED
        finally:
            con.close()

    def create_event(self) -> tuple[dict, int]:
        try:
            body = self.read_body()
        except Exception as exc:  # noqa: BLE001
            return {"error": f"Invalid JSON: {exc}"}, HTTPStatus.BAD_REQUEST
        message = body.get("message")
        if not isinstance(message, str) or not message.strip():
            return {"error": "message must be a non-empty string"}, HTTPStatus.BAD_REQUEST
        # A misspelled kind must not be silently downgraded to `note`: an audit
        # that arrives as a note loses its meaning in the log.
        unknown = [k for k in body if k not in ("type", "actor", "run_id", "message")]
        if unknown:
            return {"error": f"unknown fields: {unknown}; use 'type', not 'kind'"}, \
                HTTPStatus.BAD_REQUEST
        kind = body.get("type", "note")
        # A list or object here used to raise TypeError inside the set test and
        # return a 500. A JSON body is a client error, not a server crash.
        if not isinstance(kind, str):
            return {"error": "type must be a string"}, HTTPStatus.BAD_REQUEST
        if kind not in EVENT_TYPES:
            return {"error": f"invalid type: {kind!r}; valid: {sorted(EVENT_TYPES)}"}, \
                HTTPStatus.BAD_REQUEST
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
            cur = con.execute("INSERT INTO events(ts, actor, type, run_id, message) VALUES (?,?,?,?,?)",
                              (stamp, actor.strip(), kind, run_id, message))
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
        parsed = urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            return self.send_file(UI / "index.html", "text/html; charset=utf-8")
        asset = UI_ASSETS.get(path)
        if asset:
            return self.send_file(UI / asset, ui_content_type(asset))
        if path == "/api/state":
            return self.send_json(self.state())
        if path == "/api/health":
            return self.send_json(self.health())
        if path == "/api/results":
            return self.send_json(self.runner_results())
        if path == "/api/release":
            return self.send_json({"current": APP_VERSION, **release_info()})
        if path == "/api/update":
            query = parse_qs(parsed.query)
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
            self.send_header("Content-Disposition", 'attachment; filename="registry_runs.csv"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if path in ("/api/export/events.csv", "/api/export"):
            since = since_id_from(parsed.query)
            if since < 0:
                return self.send_json(
                    {"error": "since_id must be a non-negative integer"},
                    HTTPStatus.BAD_REQUEST)
            payload = self.state(event_limit=None, since_id=since)
            if path == "/api/export":
                body = json.dumps(payload, indent=1, ensure_ascii=False).encode("utf-8")
                filename = "registry_export.json"
                ctype = "application/json; charset=utf-8"
            else:
                body = events_csv(payload).encode("utf-8")
                filename = "registry_events.csv"
                ctype = "text/csv; charset=utf-8"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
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
            "host must be a bare address, not a URL; pass the port with --port")
    if text.startswith("["):
        end = text.find("]")
        if end < 0 or text[end + 1:]:
            raise argparse.ArgumentTypeError(
                "host must be a bare address, not host:port; pass the port with --port")
        return text[1:end]
    if text.count(":") == 1:
        raise argparse.ArgumentTypeError(
            "host must be a bare address, not host:port; pass the port with --port")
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
    ap.add_argument("--version", action="version",
                    version=f"Motor IA Registry {APP_VERSION}")
    ap.add_argument("--port", type=port_number, default=8787)
    ap.add_argument("--host", type=bind_host, default="127.0.0.1")
    ap.add_argument("--allow-remote", action="store_true",
                    help="bind a non-loopback host (no authentication)")
    ap.add_argument("--db", type=Path, default=DB_DEFAULT)
    args = ap.parse_args()

    if not is_loopback_host(args.host) and not args.allow_remote:
        ap.error("--host must be loopback; pass --allow-remote to expose the "
                 "unauthenticated dashboard")
    if not is_loopback_host(args.host):
        print("warning: the registry has no authentication and is bound to "
              f"{args.host}", file=sys.stderr)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        con, args.db = open_registry(args.db, allow_fallback=args.db == DB_DEFAULT)
    except (sqlite3.OperationalError, OSError) as error:
        ap.error(f"cannot open registry database {args.db}: {error}. "
                 "Choose a writable --db path.")
    seed_db(con)
    con.close()
    Handler.db = args.db
    try:
        httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as error:
        reason = error.strerror or str(error)
        ap.error(f"cannot listen on {args.host}:{args.port}: {reason}. "
                 "Use --host or --port to choose another address.")
    # The Host guard accepts the exact address chosen with --allow-remote;
    # binding alone used to answer 403 to every request from that network.
    httpd.allowed_host = None if is_loopback_host(args.host) else args.host.strip().strip("[]").lower()
    print(f"registry: http://{args.host}:{args.port}  db={args.db}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
