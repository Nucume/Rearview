# SPDX-License-Identifier: GPL-3.0-or-later
"""Putting a trashed clip back, for the Undo after "Move to trash".

Qt's QFile.moveToTrash follows the freedesktop.org trash spec but, in PySide6,
does not say where the file went. So restore() looks for the .trashinfo whose
Path= names the clip, in the home trash (absolute paths) and in the trash of
the clip's mount point (paths relative to that mount point).
"""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import unquote


def _home_trash() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "Trash"


def _mount_point(path: Path) -> Path:
    path = path.resolve()
    while not os.path.ismount(path) and path != path.parent:
        path = path.parent
    return path


def _candidates(original: Path) -> list[tuple[Path, Path | None]]:
    """(trash directory, base for relative Path= entries) pairs to search."""
    top = _mount_point(original.parent)
    uid = os.getuid()
    return [(_home_trash(), None), (top / f".Trash-{uid}", top), (top / ".Trash" / str(uid), top)]


def find_trashed(original: Path) -> tuple[Path, Path] | None:
    """The (file in the trash, its .trashinfo) for the newest trashing of original."""
    original = Path(original).absolute()
    best: tuple[str, Path, Path] | None = None
    for trash, base in _candidates(original):
        info_dir = trash / "info"
        if not info_dir.is_dir():
            continue
        for info in info_dir.glob("*.trashinfo"):
            fields = dict(line.split("=", 1) for line in info.read_text(errors="replace")
                          .splitlines() if "=" in line)
            stored = Path(unquote(fields.get("Path", "")))
            if not stored.is_absolute():
                if base is None:
                    continue
                stored = base / stored
            if stored != original:
                continue
            file = trash / "files" / info.name.removesuffix(".trashinfo")
            date = fields.get("DeletionDate", "")
            if os.path.lexists(file) and (best is None or date > best[0]):
                best = (date, file, info)
    return (best[1], best[2]) if best else None


def restore(original: Path) -> bool:
    """Move original back out of the trash. False if it is not there or the name is taken."""
    original = Path(original).absolute()
    found = find_trashed(original)
    if found is None or os.path.lexists(original):
        return False
    file, info = found
    os.rename(file, original)
    info.unlink(missing_ok=True)
    return True
