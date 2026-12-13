# SPDX-License-Identifier: GPL-3.0-or-later
import shutil
import subprocess

import pytest

from rearview import share


def test_small_file_is_used_as_is(tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"x" * 1000)
    assert share.prepare(clip, 20) == clip
    assert share.prepare(clip, 0) == clip


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="no ffmpeg")
def test_compress_fits_target(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    src = tmp_path / "Replay_test.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=60",
         "-f", "lavfi", "-i", "sine=frequency=440", "-t", "6",
         "-c:v", "libx264", "-b:v", "12M", "-c:a", "aac", "-shortest", str(src)],
        check=True,
    )
    assert src.stat().st_size > 2 * share.MIB

    out = share.prepare(src, 2)
    assert out != src
    assert out.stat().st_size <= 2 * share.MIB
    assert share.probe_duration(out) == pytest.approx(6, abs=0.5)
    # A second request reuses the cached copy.
    assert share.prepare(src, 2) == out


def _has_encoder(name: str) -> bool:
    if not shutil.which("ffmpeg"):
        return False
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True,
                         text=True, check=False).stdout
    return f" {name} " in out


@pytest.mark.skipif(not (_has_encoder("libx265") and shutil.which("ffprobe")),
                    reason="no ffmpeg with libx265")
def test_small_hevc_is_converted_to_h264(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    src = tmp_path / "Replay_hevc.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30",
         "-t", "2", "-c:v", "libx265", "-x265-params", "log-level=error", str(src)],
        check=True,
    )
    assert src.stat().st_size < 20 * share.MIB
    assert share.probe_video_codec(src) == "hevc"

    out = share.prepare(src, 20)
    assert out != src
    assert share.probe_video_codec(out) == "h264"
    assert out.stat().st_size <= 20 * share.MIB
    # "Original" still hands over the HEVC file itself.
    assert share.prepare(src, 0) == src
