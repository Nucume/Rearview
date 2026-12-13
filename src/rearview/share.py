# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparing clips for sharing: size-fitting with ffmpeg.

Rearview never posts anything itself. It copies the (optionally compressed)
file to the clipboard and can open the Discord app; the user pastes and
presses Enter. No Discord account, bot or webhook is involved.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from .config import cache_dir

MIB = 1024 * 1024

# Opens (or raises) the Discord desktop app; Vesktop handles it too.
DISCORD_URL = "discord://"

# Video that plays inline in Discord on every client. HEVC and AV1 clips (GPU
# Screen Recorder picks HEVC for wide screens) are converted even when small.
PREVIEWABLE_CODECS = {"h264"}
# Upper bound for clips that only need converting, not shrinking.
MAX_VIDEO_KBPS = 16000

# Preferred first. h264_nvenc is listed by ffmpeg builds even without an
# NVIDIA GPU, so failures fall through to the next encoder.
_ENCODERS: dict[str, list[str]] = {
    "h264_nvenc": ["-preset", "p5"],
    "libx264": ["-preset", "veryfast"],
    "libopenh264": [],
}

class ShareError(Exception):
    pass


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


def probe_video_codec(path: Path) -> str:
    """The first video stream's codec name, or "" if ffprobe cannot tell."""
    result = subprocess.run(
        [_tool("ffprobe"), "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=codec_name", "-of", "default=noprint_wrappers=1:nokey=1",
         str(path)],
        capture_output=True, text=True, check=False,
    )
    return result.stdout.strip()


def available_encoders() -> list[str]:
    result = subprocess.run([_tool("ffmpeg"), "-hide_banner", "-encoders"],
                            capture_output=True, text=True, check=False)
    listed = {line.split()[1] for line in result.stdout.splitlines()
              if len(line.split()) > 1 and line.startswith(" V")}
    return [name for name in _ENCODERS if name in listed]


def prepare(src: Path, target_mb: int | None) -> Path:
    """Return a file no larger than target_mb MiB that Discord can preview.

    Re-encodes to H.264 when the clip is too big or not H.264. Without a
    target the original file is returned untouched.
    """
    src = Path(src)
    if not target_mb:
        return src
    limit = target_mb * MIB
    if src.stat().st_size <= limit:
        codec = probe_video_codec(src)
        # "" means ffprobe could not read it: nothing to convert then.
        if not codec or codec in PREVIEWABLE_CODECS:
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
        video_kbps = min(int(limit * 8 / 1000 / duration * budget - audio_kbps),
                         MAX_VIDEO_KBPS)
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
