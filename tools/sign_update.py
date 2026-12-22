#!/usr/bin/env python3
"""Sign or verify the release checksum file with the update key.

The private key is a 32-byte Ed25519 seed in base64 in the
EZUR_UPDATE_SIGNING_KEY secret. The public key is pinned in server/update.py.
The app refuses any release whose SHA256SUMS.txt does not match the pinned key.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.update import RELEASE_PUBLIC_KEY, parse_signature  # noqa: E402
from server.update_sig import public_key, sign, verify  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sums", help="path to SHA256SUMS.txt")
    parser.add_argument("signature", nargs="?", help="path to SHA256SUMS.txt.sig")
    parser.add_argument("--verify", action="store_true", help="check an existing signature")
    args = parser.parse_args(argv)
    sums_path = Path(args.sums)
    sig_path = Path(args.signature) if args.signature else Path(str(sums_path) + ".sig")
    data = sums_path.read_bytes()

    if args.verify:
        try:
            text = sig_path.read_text(encoding="ascii")
        except OSError as error:
            print(f"cannot read signature: {error}", file=sys.stderr)
            return 1
        signature = parse_signature(text)
        ok = signature is not None and verify(
            bytes.fromhex(RELEASE_PUBLIC_KEY), data, signature
        )
        print("signature ok" if ok else "signature BAD")
        return 0 if ok else 1

    raw = os.environ.get("EZUR_UPDATE_SIGNING_KEY", "").strip()
    if not raw:
        print("EZUR_UPDATE_SIGNING_KEY is missing", file=sys.stderr)
        return 2
    try:
        seed = base64.b64decode(raw, validate=True)
    except ValueError:
        print("EZUR_UPDATE_SIGNING_KEY is not base64", file=sys.stderr)
        return 2
    if len(seed) != 32:
        print("EZUR_UPDATE_SIGNING_KEY must be 32 bytes in base64", file=sys.stderr)
        return 2
    if public_key(seed).hex() != RELEASE_PUBLIC_KEY:
        print("the signing key does not match the public key pinned in server/update.py", file=sys.stderr)
        return 2
    signature = sign(seed, data)
    sig_path.write_text("ed25519:" + signature.hex() + "\n", encoding="ascii")
    print(f"signed {sums_path} -> {sig_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
