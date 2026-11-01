# SPDX-License-Identifier: GPL-3.0-or-later
import shutil
import subprocess

import pytest

from rearview import share


def test_discord_app_url():
    assert (share.discord_app_url("https://discord.com/channels/123/456")
            == "discord://-/channels/123/456")
    assert (share.discord_app_url("https://canary.discord.com/channels/@me/42/99")
            == "discord://-/channels/@me/42")
    assert share.discord_app_url("") == "discord://"
    assert share.discord_app_url("https://example.com") == "discord://"


def test_channel_entries():
    assert share.parse_channel("Funny|https://discord.com/channels/1/2") == (
        "Funny", "https://discord.com/channels/1/2")
    assert share.parse_channel("https://discord.com/channels/1/2")[1] == (
        "https://discord.com/channels/1/2")
    assert share.is_channel_link(" https://discordapp.com/channels/1/2/ ")
    assert not share.is_channel_link("https://discord.gg/invite")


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
