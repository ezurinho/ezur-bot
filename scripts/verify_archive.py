"""Verify that the published figures are still reproduced.

The product of the laboratory is the file: if a number drifts silently—another
pandas version, a regenerated panel, an edited script—, the closing report
It will rot and no one will notice. This command remeasures cheap and compares to what
published, with explicit tolerances.

Check:
1. the hashes of the two panels against their `freeze.json`;
2. that the screening on the frozen panel gives 80.51 bp;
3. that the six families of the expectancy convention keep the same verdict;
4. that the 2026 dispersion remains at 30.25 bp in cash and 189.49 in 8 hours;
5. that the trial ledger chain is intact;
6. that each published figure continues to match its JSON and its unit
   (legs or composite), including table headers.

Usage:
    python scripts/verify_archive.py"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(name: str, ok: bool, detail: str) -> bool:
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return ok


def check_panel(folder: Path) -> bool:
    freeze = json.loads((folder / "freeze.json").read_text(encoding="utf-8"))
    funding = folder / "funding_daily.csv"
    perp = folder / "perp_daily.csv"
    ok_funding = sha(funding) == freeze["funding_sha256"]
    ok_perp = sha(perp) == freeze["perp_sha256"]
    return check(f"hashes {folder.name}", ok_funding and ok_perp,
                 f"funding {'ok' if ok_funding else 'NO'} · "
                 f"candles {'ok' if ok_perp else 'NO'}")


def run_json(script: str, json_path: Path, *args: str) -> dict | None:
    command = [PY, str(ROOT / "scripts" / script), "--json", str(json_path), *args]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not json_path.is_file():
        print(f"  output from {script}: {result.stdout[-300:]} {result.stderr[-300:]}")
        return None
    return json.loads(json_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Published figures against their source
# ---------------------------------------------------------------------------

# The value is not written here: it is read from the JSON on each run. If the panel
# regenerates or the engine changes, the published figure no longer matches and the
# verification fails; a number copied by hand expires silently, which is what
# happened with the net of legs compared against a compound one.
FIGURAS = (
    ("H5 · majors", "data/h10/validation_h5.json", ("majors", "A"),
     ("docs/MEDICION-COSTE.md", "docs/ARCHIVO-H5.md")),
    ("H10 · unfiltered quintile", "data/h10/validation_h5.json",
     ("h10_persistente", "quintil sin filtro"), ("docs/MEDICION-COSTE.md",)),
    ("H10 · 5M filtered quintile", "data/h10/validation_h5.json",
     ("h10_persistente", "quintil con filtro"), ("docs/MEDICION-COSTE.md",)),
    ("H10 · k=4 with 5M filter", "data/h10/validation_h5.json",
     ("h10_persistente", "k=4 con filtro"), ("docs/MEDICION-COSTE.md",)),
)

CUE_COMPUESTO = ("compuesto", "compuesta", "capitaliz")
CUE_PATAS = ("patas", "arithmetic", "aritmetica")


def _resolve(node, path):
    """Go through the JSON allowing keys with a suffix ("A · conventions...")."""
    for key in path:
        if key in node:
            node = node[key]
            continue
        matches = [k for k in node if k == key or k.startswith(key + " ")]
        if len(matches) != 1:
            raise KeyError(f"{key!r}: {len(matches)} keys match in {list(node)[:6]}")
        node = node[matches[0]]
    return node


def _es(value: float, decimals: int) -> str:
    """Format used in docs: 6.086,46."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _forms(value: float) -> list[str]:
    """The ways a doc can write the same figure."""
    rounded, truncated = round(value), int(value)
    forms = [_es(value, 2), _es(value, 1), _es(float(rounded), 0)]
    if truncated != rounded:
        forms.append(_es(float(truncated), 0))
    return list(dict.fromkeys(forms))


def _hits(text: str, form: str):
    """Look for the number without confusing it with a prefix of another greater number."""
    decimals = len(form.split(",")[1]) if "," in form else 0
    tail = r"(?![\d.,])" if decimals == 0 else r"(?!\d)"
    # List and not iterator: `any(finditer(...))` would always be True, because a
    # empty iterator is still a true object.
    return list(re.finditer(r"(?<![\d.,])" + re.escape(form) + tail, text))


def _number(cell: str) -> float | None:
    """Convert “+24.589,97 USD” to 24589.97."""
    raw = re.sub(r"[^\d,.+-]", "", cell)
    if not any(ch.isdigit() for ch in raw):
        return None
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif raw.count(".") > 1 or re.search(r"\.\d{3}$", raw):
        raw = raw.replace(".", "")
    try:
        return float(raw)
    except ValueError:
        return None


def _figures_report() -> tuple[int, list[str]]:
    docs = {path: path.read_text(encoding="utf-8")
            for path in sorted((ROOT / "docs").glob("*.md"))}
    figures = []
    for name, source, path, must in FIGURAS:
        node = _resolve(json.loads((ROOT / source).read_text(encoding="utf-8")), path)
        figures.append((name, float(node["neto"]), float(node["neto_compuesto"]), must))

    issues: list[str] = []
    inspected = 0
    seen: set[str] = set()

    # 1. Presence: the JSON composite figure must continue to be written where it belongs.
    for name, _patas, comp, must in figures:
        for doc in must:
            text = docs.get(ROOT / doc)
            if text is None:
                issues.append(f"{doc}: missing document")
            elif not any(_hits(text, form) for form in _forms(comp)):
                issues.append(f"{doc}: {_es(comp, 2)} does not appear for {name} "
                              "(outdated figure?)")

    # 2. Unit in prose, per line: if the line quotes the two figures of it
    # family is explicit ("6,086.46 compound, legs 6,029.43") and is not
    # plays. If you only mention the one with legs and call it compound, or put it "net" without
    # last name, is the error that slipped in and is pointed out.
    for doc, text in docs.items():
        rel = doc.relative_to(ROOT).as_posix()
        for number, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            mentions = 0
            for name, patas, comp, _must in figures:
                has_patas = any(_hits(line, form) for form in _forms(patas))
                has_comp = any(_hits(line, form) for form in _forms(comp))
                if not (has_patas or has_comp):
                    continue
                mentions += 1
                seen.add(name)
                if has_patas and has_comp or abs(patas - comp) < 0.011:
                    continue
                cue_patas = any(c in low for c in CUE_PATAS)
                cue_comp = any(c in low for c in CUE_COMPUESTO)
                if has_patas and cue_comp and not cue_patas:
                    issues.append(f"{rel}:{number}: {_es(patas, 2)} is the legs figure of {name} "
                                  "and the line calls it compound")
                elif has_patas and not cue_patas and "neto" in low:
                    issues.append(f"{rel}:{number}: {_es(patas, 2)} is the legs figure of {name} "
                                  "and the line says 'net' without unit")
            inspected += mentions

    # 3. Headers: "Neto" without last name means compound in this laboratory.
    # Such a column with leg values ​​is exactly the error that crept in.
    rule = re.compile(r"^\s*\|[\s:|-]+\|\s*$")
    for doc, text in docs.items():
        rel = doc.relative_to(ROOT).as_posix()
        lines = text.splitlines()
        i = 1
        while i < len(lines):
            if not (rule.match(lines[i]) and lines[i - 1].lstrip().startswith("|")):
                i += 1
                continue
            header = [c.strip() for c in lines[i - 1].strip().strip("|").split("|")]
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                row = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                for col, label in enumerate(header):
                    if label.lower() not in ("neto", "net") or col >= len(row):
                        continue
                    counted = _number(row[col])
                    if counted is None:
                        continue
                    for name, patas, comp, _must in figures:
                        if abs(counted - patas) < 0.011 and abs(patas - comp) > 0.011:
                            issues.append(f"{rel}:{j + 1}: column «{label}» with "
                                          f"{row[col]}, which is the legs figure of {name}")
                j += 1
            i = j

    return len(seen), issues


def check_figures() -> bool:
    try:
        inspected, issues = _figures_report()
    except (KeyError, FileNotFoundError) as error:
        return check("published figures", False, f"could not read the source: {error}")
    if inspected == 0:
        return check("published figures", False, "no figure found in the docs")
    detail = f"{inspected} families cross-checked with JSON"
    if issues:
        detail += " · " + "; ".join(issues[:4])
        if len(issues) > 4:
            detail += f" (+{len(issues) - 4} further)"
    return check("published figures", not issues, detail)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import pandas as pd  # just to report versions

    print(f"environment: python {sys.version.split()[0]} · pandas {pd.__version__}")
    ok = True
    ok &= check_panel(ROOT / "data" / "h10")
    ok &= check_panel(ROOT / "data" / "h10ext")
    ok &= check_figures()

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "screen.json"
        payload = run_json("screen_h10_dispersion.py", target)
        if payload is None:
            ok = False
        else:
            ok &= check("H10 screening", abs(payload["median_bp"] - 80.51) < 0.01,
                        f"{payload['median_bp']} bps (expected 80,51)")

    convention = ROOT / "data" / "expectancy_convention.json"
    if convention.is_file():
        payload = json.loads(convention.read_text(encoding="utf-8"))
        # An absent field is never considered good: a `None` that passes the filter
        # It would be a false positive of the verification.
        changed = payload.get("cambios")
        rows = payload.get("filas") or []
        ok &= check("expectancy convention",
                    changed == 0 and len(rows) == 6,
                    f"{changed} of {len(rows)} verdicts change (expected 0 of 6)")
    else:
        ok = check("expectancy convention", False, "missing JSON")

    dispersion = ROOT / "data" / "h10ext" / "dispersion.json"
    if dispersion.is_file():
        payload = json.loads(dispersion.read_text(encoding="utf-8"))
        year = payload["por_anio"]["2026"]
        ok &= check("scatter 2026", abs(year["disp_cash_bp"] - 30.25) < 0.02
                    and abs(year["disp_eq8h_bp"] - 189.49) < 0.05,
                    f"cash {year['disp_cash_bp']} · 8h {year['disp_eq8h_bp']}")
    else:
        ok = check("scatter 2026", False, "missing JSON")

    ledger = ROOT / "data" / "lab_ledger.jsonl"
    if ledger.is_file():
        result = subprocess.run([PY, str(ROOT / "scripts" / "lab_ledger.py"), "--verify"],
                                cwd=ROOT, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ok &= check("trial ledger", result.returncode == 0,
                    result.stdout.strip() or result.stderr.strip())
    else:
        ok = check("trial ledger", False, "missing data/lab_ledger.jsonl")

    print("\n" + ("ARCHIVE VERIFIED" if ok else "ARCHIVE FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
