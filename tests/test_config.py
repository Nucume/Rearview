# SPDX-License-Identifier: GPL-3.0-or-later
from rearview.config import Config


def test_defaults_when_missing(tmp_path):
    cfg = Config.load(tmp_path / "nope.toml")
    assert cfg.capture.buffer_seconds == 120
    assert cfg.share.default_target_mb == 20


def test_roundtrip(tmp_path):
    path = tmp_path / "config.toml"
    cfg = Config()
    cfg.capture.fps = 144
    cfg.capture.microphone = False
    cfg.output.directory = '~/Videos/My "clips"'
    cfg.share.channels = ["Funny|https://discord.com/channels/1/2", "Ünïcode|x"]
    cfg.save(path)
    loaded = Config.load(path)
    assert loaded == cfg


def test_wrong_types_and_unknown_keys_are_ignored(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[capture]\nfps = "fast"\nbuffer_seconds = 300\nmicrophone = 1\nbogus = 3\n'
        "[nonsense]\na = 1\n",
        encoding="utf-8",
    )
    cfg = Config.load(path)
    assert cfg.capture.fps == 60
    assert cfg.capture.buffer_seconds == 300
    assert cfg.capture.microphone is True


def test_broken_file_falls_back_to_defaults(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("this is = = not toml", encoding="utf-8")
    assert Config.load(path) == Config()
