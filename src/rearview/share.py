# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparing clips for Discord: size-fitting with ffmpeg and channel links.

Rearview never posts anything itself. It copies the (optionally compressed)
file to the clipboard and can open a Discord channel; the user pastes and
presses Enter. No Discord account, bot or webhook is involved.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import time
from pathlib import Path

from .config import cache_dir

MIB = 1024 * 1024

# Preferred first. h264_nvenc is listed by ffmpeg builds even without an
# NVIDIA GPU, so failures fall through to the next encoder.
_ENCODERS: dict[str, list[str]] = {
    "h264_nvenc": ["-preset", "p5"],
    "libx264": ["-preset", "veryfast"],
    "libopenh264": [],
}

_CHANNEL_LINK = re.compile(
    r"^https?://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/channels/(@me|\d+)/(\d+)(?:/\d+)?/?$"
)


class ShareError(Exception):
    pass


# -- Discord links ---------------------------------------------------------

def is_channel_link(url: str) -> bool:
    return bool(_CHANNEL_LINK.match(url.strip()))


def discord_app_url(channel_link: str = "") -> str:
    """Turn a channel link into a discord:// URL that the desktop app opens.

    Untested assumption: Discord's Linux client handles discord://-/channels/<server>/<channel>
    like it does on other platforms. Falls back to just opening the app.
    """
    match = _CHANNEL_LINK.match(channel_link.strip()) if channel_link else None
    if not match:
        return "discord://"
    return f"discord://-/channels/{match.group(1)}/{match.group(2)}"


def parse_channel(entry: str) -> tuple[str, str]:
    """Config entries are "Name|link". Returns (name, link)."""
    name, sep, link = entry.partition("|")
    if not sep:
        return entry, entry
    return name.strip() or link.strip(), link.strip()


# -- compression -----------------------------------------------------------

def _tool(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise ShareError(f"{name} is not installed")
    return path


def probe_duration(path: Path) -> float:
    result = subprocess.run(
        [_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=False,
    )
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise ShareError(f"could not read the length of {path.name}") from exc


def available_encoders() -> list[str]:
    result = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-encoders"],
                            capture_output=True, text=True, check=False)
    listed = {line.split()[1] for line in result.stdout.splitlines()
              if len(line.split()) > 1 and line.startswith(" V")}
    return [name for name in _ENCODERS if name in listed]


def prepare(src: Path, target_mb: int | None) -> Path:
    """Return a file no larger than target_mb MiB, re-encoding only if needed."""
    src = Path(src)
    if not target_mb:
        return src
    limit = target_mb * MIB
    if src.stat().st_size <= limit:
        return src

    out_dir = cache_dir() / "share"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{src.stem}-{target_mb}MB.mp4"
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime and out.stat().st_size <= limit:
        return out

    duration = probe_duration(src)
    if duration <= 0:
        raise ShareError(f"could not read the length of {src.name}")
    encoders = available_encoders()
    if not encoders:
        raise ShareError("ffmpeg has no H.264 encoder")

    budget = 0.92
    for _attempt in range(3):
        audio_kbps = 96 if target_mb <= 25 else 128
        video_kbps = int(limit * 8 / 1000 / duration * budget - audio_kbps)
        if video_kbps < 150:
            raise ShareError(f"The clip is too long to fit in {target_mb} MB. Save a shorter one.")
        height = 720 if video_kbps < 1500 else 1080 if video_kbps < 8000 else 1440
        _encode(src, out, encoders, video_kbps, audio_kbps, height)
        if out.stat().st_size <= limit:
            return out
        budget *= 0.85
    raise ShareError(f"Could not get the clip under {target_mb} MB")


def _encode(src: Path, out: Path, encoders: list[str], video_kbps: int, audio_kbps: int,
            height: int) -> None:
    errors = []
    for encoder in encoders:
        cmd = [
            _tool("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(src),
            "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", f"scale=-2:'min({height},ih)'",
            "-c:v", encoder, *_ENCODERS[encoder],
            "-b:v", f"{video_kbps}k", "-maxrate", f"{video_kbps}k",
            "-bufsize", f"{video_kbps * 2}k", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", f"{audio_kbps}k",
            "-movflags", "+faststart",
            str(out),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode == 0:
            return
        errors.append(f"{encoder}: {result.stderr.strip()[-300:]}")
    raise ShareError("ffmpeg failed. " + " | ".join(errors))


def clean_cache(max_age_hours: int) -> None:
    folder = cache_dir() / "share"
    if max_age_hours <= 0 or not folder.is_dir():
        return
    cutoff = time.time() - max_age_hours * 3600
    for file in folder.glob("*.mp4"):
        try:
            if file.stat().st_mtime < cutoff:
                file.unlink()
        except OSError:
            pass
