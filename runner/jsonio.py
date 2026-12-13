"""Write JSON artifacts without ever leaving half a file behind.

`Path.write_text` truncates the target before it writes the new bytes. A kill,
a full disk or a serialization error in that window leaves a partial file that
the next reader treats as a finished artifact. The text is serialized first,
then written to a sibling temporary file and swapped in with `os.replace`,
which is atomic within one filesystem (Python docs, `os.replace`).
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def write_json(path: Path, payload, *, indent: int = 2, default=None) -> Path:
    """Replace `path` with `payload` in one step; return the path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Serialize before touching the destination: an unserializable payload
    # must leave the previous artifact intact, not a truncated one.
    text = json.dumps(payload, indent=indent, ensure_ascii=False, default=default) + "\n"
    handle, temporary = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp",
                                         dir=target.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except BaseException:
        try:
            os.remove(temporary)
        except OSError:
            pass
        raise
    return target
