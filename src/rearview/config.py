# SPDX-License-Identifier: GPL-3.0-or-later
"""User settings, stored as TOML in ~/.config/rearview/config.toml."""

from __future__ import annotations

import json
import os
import tomllib
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "rearview"


def config_path() -> Path:
    return config_dir() / "config.toml"


def runtime_dir() -> Path:
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/rearview-{os.getuid()}"
    return Path(base) / "rearview"


def cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "rearview"


@dataclass
class CaptureConfig:
    # "screen" (first monitor, fastest), "portal" (desktop picker) or a monitor name like "DP-1"
    source: str = "screen"
    fps: int = 60
    buffer_seconds: int = 120
    codec: str = "auto"
    quality: str = "very_high"
    game_audio: bool = True
    microphone: bool = True
    replay_storage: str = "ram"
    cursor: bool = True


@dataclass
class OutputConfig:
    directory: str = "~/Videos/Rearview"

    @property
    def path(self) -> Path:
        return Path(os.path.expanduser(self.directory))


@dataclass
class HotkeyConfig:
    # Suggestions handed to the desktop's Global Shortcuts portal. The desktop
    # has the final say, and users change them in its own settings.
    # Ctrl+Shift keeps them clear of games that use the bare F keys.
    save_30: str = "CTRL+SHIFT+F9"
    save_60: str = "CTRL+SHIFT+F10"
    save_full: str = "CTRL+SHIFT+F11"
    toggle_pause: str = "CTRL+SHIFT+F12"


@dataclass
class ShareConfig:
    # 0 means "copy the original file"
    default_target_mb: int = 20
    # Each entry is "Name|https://discord.com/channels/<server>/<channel>"
    channels: list[str] = field(default_factory=list)
    delete_compressed_after_hours: int = 24


@dataclass
class Config:
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)
    share: ShareConfig = field(default_factory=ShareConfig)

    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        path = path or config_path()
        cfg = cls()
        if not path.exists():
            return cfg
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return cfg
        for section in fields(cls):
            target = getattr(cfg, section.name)
            values = data.get(section.name)
            if not isinstance(values, dict):
                continue
            known = {f.name for f in fields(target)}
            for key, value in values.items():
                if key in known and type(value) is type(getattr(target, key)):
                    setattr(target, key, value)
        return cfg

    def save(self, path: Path | None = None) -> None:
        path = path or config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = []
        for section, values in asdict(self).items():
            lines.append(f"[{section}]")
            lines.extend(f"{key} = {_toml_value(value)}" for key, value in values.items())
            lines.append("")
        tmp = path.with_suffix(".toml.tmp")
        tmp.write_text("\n".join(lines), encoding="utf-8")
        tmp.replace(path)

    def to_dict(self) -> dict:
        return asdict(self)


def _toml_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        # JSON string escapes are valid TOML basic-string escapes.
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    raise TypeError(f"cannot write {type(value).__name__} to TOML")
