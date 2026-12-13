# SPDX-License-Identifier: GPL-3.0-or-later
"""How Rearview starts itself, and desktop integration for the AppImage.

Inside an AppImage, sys.executable lives in a temporary mount that goes away
when the process that mounted it exits, so new processes are started through
the AppImage file ($APPIMAGE) instead.

The Global Shortcuts portal identifies apps by their installed .desktop file.
A distribution package installs one; an AppImage does not, so on start the
AppImage writes its own into ~/.local/share/applications (and the icon) and
keeps Exec pointing at wherever the AppImage now is.
"""

from __future__ import annotations

import logging
import os
import shlex
import sys
from pathlib import Path

from . import APP_ID

log = logging.getLogger(__name__)

# Marks the .desktop files written here, so a user's own file is never replaced.
MARKER = "X-Rearview-AppImage=true"


def self_command() -> list[str]:
    """argv prefix that starts another Rearview process."""
    appimage = os.environ.get("APPIMAGE")
    if appimage:
        return [appimage]
    return [sys.executable, "-m", "rearview"]


def _data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def _data_dirs() -> list[Path]:
    dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(d) for d in dirs.split(":") if d]


def desktop_entry(appimage: str) -> str:
    exec_ = shlex.quote(appimage)
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Rearview\n"
        "GenericName=Instant Replay\n"
        "Comment=Keep the last minutes of your game and save the good moments\n"
        f"Exec={exec_} %U\n"
        f"TryExec={exec_}\n"
        f"Icon={APP_ID}\n"
        "Terminal=false\n"
        "Categories=AudioVideo;Video;Recorder;\n"
        "Keywords=replay;clip;record;shadowplay;screen;game;discord;\n"
        "StartupWMClass=rearview\n"
        "SingleMainWindow=true\n"
        f"{MARKER}\n"
    )


def integrate_appimage() -> None:
    """Install or update the AppImage's .desktop file and icon. No-op elsewhere."""
    appimage = os.environ.get("APPIMAGE")
    if not appimage:
        return
    name = f"{APP_ID}.desktop"
    for system in _data_dirs():
        if (system / "applications" / name).exists():
            return  # a package is installed; its file wins
    target = _data_home() / "applications" / name
    entry = desktop_entry(appimage)
    try:
        if target.exists():
            current = target.read_text(encoding="utf-8", errors="replace")
            if MARKER not in current or current == entry:
                return  # the user's own file, or already up to date
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(entry, encoding="utf-8")
        icon = Path(__file__).resolve().parent / "data" / f"{APP_ID}.svg"
        icon_target = _data_home() / "icons" / "hicolor" / "scalable" / "apps" / icon.name
        icon_target.parent.mkdir(parents=True, exist_ok=True)
        icon_target.write_bytes(icon.read_bytes())
        log.info("installed %s for the AppImage at %s", target, appimage)
    except OSError as exc:
        log.warning("could not install %s: %s", target, exc)
