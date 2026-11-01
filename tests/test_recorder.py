# SPDX-License-Identifier: GPL-3.0-or-later
import asyncio
import signal
from pathlib import Path

import pytest

from rearview.config import Config
from rearview.daemon.core import Core
from rearview.daemon.recorder import Recorder, build_command

FAKE = Path(__file__).with_name("fake_gsr.py")


@pytest.fixture(autouse=True)
def _fake_ready(tmp_path, monkeypatch):
    FAKE.chmod(0o755)
    monkeypatch.setenv("FAKE_GSR_READY", str(tmp_path / "ready"))


def make_cfg(tmp_path: Path) -> Config:
    cfg = Config()
    cfg.output.directory = str(tmp_path / "clips")
    return cfg


async def wait_for(predicate, timeout: float = 5.0) -> None:
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout
    while not predicate():
        if loop.time() > end:
            raise AssertionError("timed out waiting")
        await asyncio.sleep(0.02)


def test_build_command_audio_and_hook(tmp_path):
    cfg = make_cfg(tmp_path)
    cmd = build_command(cfg, tmp_path / "hook.sh", "gsr")
    assert cmd[0] == "gsr"
    assert cmd[cmd.index("-r") + 1] == "120"
    assert cmd[cmd.index("-w") + 1] == "screen"
    assert cmd[cmd.index("-a") + 1] == "default_output|default_input"
    assert cmd[cmd.index("-sc") + 1] == str(tmp_path / "hook.sh")
    assert cmd[cmd.index("-o") + 1] == str(tmp_path / "clips" / ".saving")

    cfg.capture.microphone = False
    assert build_command(cfg, tmp_path / "h", "gsr")[-1] == "default_output"

    cfg.capture.game_audio = False
    assert "-a" not in build_command(cfg, tmp_path / "h", "gsr")


def test_save_signal_reports_saved_clip(tmp_path):
    async def scenario():
        saved: list[tuple[str, str]] = []
        rec = Recorder(make_cfg(tmp_path), binary=str(FAKE), runtime_dir=tmp_path / "run",
                       on_saved=lambda p, k: saved.append((p, k)))
        await rec.start()
        assert rec.state == "recording"
        await wait_for((tmp_path / "ready").exists)
        assert rec.save("30")
        await wait_for(lambda: saved)
        assert rec.save("full")
        await wait_for(lambda: len(saved) == 2)
        await rec.close()
        assert rec.state == "stopped"
        return saved

    saved = asyncio.run(scenario())
    (first, kind), (second, _) = saved
    assert kind == "replay"
    assert Path(first).exists()
    assert first.endswith(f"sig{int(signal.SIGRTMIN) + 2}.mp4")
    assert second.endswith(f"sig{int(signal.SIGUSR1)}.mp4")


def test_saves_with_the_same_name_are_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_GSR_NAME", "Replay_2026-11-01_23-50-08.mp4")

    async def scenario():
        saved: list[str] = []
        rec = Recorder(make_cfg(tmp_path), binary=str(FAKE), runtime_dir=tmp_path / "run",
                       on_saved=lambda p, k: saved.append(p))
        await rec.start()
        await wait_for((tmp_path / "ready").exists)
        for expected in (1, 2, 3):
            assert rec.save("30")
            await wait_for(lambda n=expected: len(saved) == n)
        await rec.close()
        return saved

    saved = asyncio.run(scenario())
    clips = tmp_path / "clips"
    assert [Path(p).name for p in saved] == [
        "Replay_2026-11-01_23-50-08.mp4",
        "Replay_2026-11-01_23-50-08_2.mp4",
        "Replay_2026-11-01_23-50-08_3.mp4",
    ]
    assert [Path(p).parent for p in saved] == [clips] * 3
    assert [Path(p).read_text() for p in saved] == ["clip 1", "clip 2", "clip 3"]
    assert not any((clips / ".saving").iterdir())


def test_save_refused_when_not_recording(tmp_path):
    rec = Recorder(make_cfg(tmp_path), binary=str(FAKE), runtime_dir=tmp_path / "run")
    assert rec.save("30") is False
    with pytest.raises(ValueError):
        rec.save("45")


def test_missing_binary_is_an_error(tmp_path):
    async def scenario():
        rec = Recorder(make_cfg(tmp_path), binary="definitely-not-gsr", runtime_dir=tmp_path / "r")
        await rec.start()
        return rec.state, rec.error

    state, error = asyncio.run(scenario())
    assert state == "error"
    assert "definitely-not-gsr" in error


def test_crashing_recorder_gives_up_after_retries(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_GSR_FAIL", "1")

    async def scenario():
        rec = Recorder(make_cfg(tmp_path), binary=str(FAKE), runtime_dir=tmp_path / "run")
        rec.restart_delay = 0.01
        await rec.start()
        await wait_for(lambda: rec.state == "error", timeout=10)
        error = rec.error
        await rec.close()
        return error

    error = asyncio.run(scenario())
    assert "keeps stopping" in error
    assert "failed to capture monitor" in error


def test_core_pause_and_resume(tmp_path):
    async def scenario():
        statuses: list[str] = []
        core = Core(make_cfg(tmp_path), binary=str(FAKE), runtime_dir=tmp_path / "run")
        core.on_status(lambda s: statuses.append(s["state"]))
        await core.start()
        assert core.status()["state"] == "recording"
        await core.set_paused(True)
        assert core.status()["state"] == "paused"
        assert not core.recorder.running
        assert core.save("30") is False
        await core.toggle_pause()
        assert core.status()["state"] == "recording"
        assert core.status()["started_at"] > 0
        await core.shutdown()
        return statuses

    statuses = asyncio.run(scenario())
    assert "paused" in statuses


def test_core_shortcut_saves_and_tracks_last_clip(tmp_path):
    async def scenario():
        clips: list[str] = []
        core = Core(make_cfg(tmp_path), binary=str(FAKE), runtime_dir=tmp_path / "run")
        core.on_clip_saved(lambda p, k: clips.append(p))
        await core.start()
        await wait_for((tmp_path / "ready").exists)
        await core.handle_shortcut("save-60")
        await wait_for(lambda: clips)
        last = core.status()["last_clip"]
        await core.shutdown()
        return clips, last

    clips, last = asyncio.run(scenario())
    assert last == clips[0]
    assert clips[0].endswith(f"sig{int(signal.SIGRTMIN) + 3}.mp4")
