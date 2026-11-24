"""Resolve local scene/model paths for CoppeliaSim's native filesystem calls."""

import hashlib
import os
from pathlib import Path
import tempfile

if os.name == "nt":
    # CPython exposes the native NTFS junction operation only on Windows.
    from _winapi import CreateJunction


def simulator_path(path: Path) -> str:
    """Return a path to the original asset usable by CoppeliaSim 4.10.

    On Windows a Unicode checkout can be unreadable through the simulator RPC.
    A stable junction to the parent keeps GUI saves and RPC writes on the same
    file. An existing alias must still refer to the intended directory.
    Raises OSError on filesystem failure or when no ASCII alias can be made.
    """
    path = path.resolve()
    if os.name != "nt" or str(path).isascii():
        return str(path)

    alias_root = Path(tempfile.gettempdir()) / "uwb-coppeliasim-paths"
    if not str(alias_root / path.name).isascii():
        raise OSError("Use an ASCII TEMP directory and an ASCII simulator asset filename")
    alias_root.mkdir(exist_ok=True)
    digest = hashlib.sha256(os.fsencode(path.parent)).hexdigest()
    alias = alias_root / digest
    if not alias.exists():
        try:
            CreateJunction(str(path.parent), str(alias))
        except FileExistsError:
            pass  # Another launcher may have just created the same alias.
    if not alias.is_junction() or not alias.samefile(path.parent):
        raise OSError(f"Simulator path alias does not identify {path.parent}: {alias}")
    return str(alias / path.name)
