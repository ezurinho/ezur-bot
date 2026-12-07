"""Freeze the H11 base panel with hashes, without measuring the strategy.

H11 is evaluated on 2027-06-01/2028-05-31. Today the data reaches 2026-10-31, so
what can be frozen is the **base** and the **construction**: the CSVs of the panel,
the unloader and the motor, plus the pre-registered contract. The slice of
evaluation does not exist yet; When it exists, it is downloaded with the same fetcher and
hash before the first read, as required by `docs/PRE-REGISTRO-H11.md`.

It does not simulate anything: it only reads files and calculates SHA-256.

Usage:
    python scripts/freeze_h11_panel.py"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "data" / "h10ext"
OUT = ROOT / "data" / "h11"

# Frozen contract and configuration. If either changes, change the hash.
CONFIG = {
    "k_por_lado": 4,
    "bruto_usd": 25_000.0,
    "nocional_por_posicion_usd": 3_125.0,
    "coste_pb_por_lado": 10.0,
    "min_elegibles": 20,
    "min_adv_usd": 5_000_000.0,
    "senal": "7-day funding average, 90-day z-score, shift(1)",
    "rebalanceo": "Monday at UTC close, persistent position",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    base_manifest = json.loads((BASE / "freeze.json").read_text(encoding="utf-8"))
    funding = BASE / "funding_daily.csv"
    perp = BASE / "perp_daily.csv"
    funding_hash, perp_hash = sha256(funding), sha256(perp)
    if funding_hash != base_manifest["funding_sha256"] or perp_hash != base_manifest["perp_sha256"]:
        print("FAILURE: The base panel does not match its manifest; nothing freezes")
        return 1

    builders = {
        "fetch_h10_data.py": ROOT / "scripts" / "fetch_h10_data.py",
        "extend_panel_2020.py": ROOT / "scripts" / "extend_panel_2020.py",
        "validate_h5_engine.py": ROOT / "scripts" / "validate_h5_engine.py",
    }
    contracts = {
        "PRE-REGISTRO-H11.md": ROOT / "docs" / "PRE-REGISTRATION-H11.md",
        "PRE-REGISTRO-H10.md": ROOT / "docs" / "PRE-REGISTRATION-H10.md",
    }

    start = pd.Timestamp("2027-06-01", tz="UTC")
    first_signal = start + pd.Timedelta(days=90)

    manifest = {
        "familia": "H11 panel end with fixed size",
        "congelado": datetime.now(timezone.utc).isoformat(),
        "base": {
            "panel": "data/h10ext",
            "periodo": base_manifest["period"],
            "simbolos": base_manifest["symbols"],
            "filas_funding": base_manifest["rows"],
            "filas_perp": base_manifest["perp_rows"],
            "funding_sha256": funding_hash,
            "perp_sha256": perp_hash,
            "manifiesto": "data/h10ext/freeze.json",
            "fuente": base_manifest["source"],
            "universo": base_manifest["universe"],
        },
        "construccion_sha256": {name: sha256(path) for name, path in builders.items()},
        "contrato_sha256": {name: sha256(path) for name, path in contracts.items()},
        "config": CONFIG,
        "ventana": {
            "pre_registro": "2027-06-01/2028-05-31",
            "holdout_sellado": "2026-12-01/2027-05-31",
            "primera_senal_sin_holdout": first_signal.strftime("%Y-%m-%d"),
            "nota": "the engine requires 90 rows of history; use holdout like"
                    "warming would be to use it. The effective window begins at"
                    "first sign, not 2027-06-01.",
        },
        "rebanada_evaluacion": {
            "estado": "pendiente",
            "nota": "It is downloaded with fetch_h10_data.py when opening the window and is"
                    "hashea in this manifesto before the first reading",
        },
        "ensayos": "does not add; H11 is essay 54 and is read once",
    }

    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / "freeze.json"
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                      encoding="utf-8")

    print(json.dumps({
        "escrito": str(target.relative_to(ROOT)),
        "funding_sha256": funding_hash,
        "perp_sha256": perp_hash,
        "contrato": manifest["contrato_sha256"],
        "construccion": manifest["construccion_sha256"],
        "primera_senal_sin_holdout": manifest["ventana"]["primera_senal_sin_holdout"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
