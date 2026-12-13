# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from urllib.parse import quote

from rearview import trash


def _trash(original: Path, trash_dir: Path, stored: str, date: str, name: str) -> Path:
    (trash_dir / "files").mkdir(parents=True, exist_ok=True)
    (trash_dir / "info").mkdir(parents=True, exist_ok=True)
    file = trash_dir / "files" / name
    original.rename(file)
    (trash_dir / "info" / f"{name}.trashinfo").write_text(
        f"[Trash Info]\nPath={stored}\nDeletionDate={date}\n", encoding="utf-8")
    return file


def test_restore_from_home_trash(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    clip = tmp_path / "Videos" / "Replay 1.mp4"
    clip.parent.mkdir()
    clip.write_text("one")
    home = tmp_path / "data" / "Trash"
    _trash(clip, home, quote(str(clip)), "2026-12-13T12:00:00", "Replay 1.mp4")
    assert not clip.exists()

    assert trash.restore(clip)
    assert clip.read_text() == "one"
    assert not any((home / "info").iterdir())
    assert not trash.restore(clip)


def test_restore_newest_of_two(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    clip = tmp_path / "clip.mp4"
    home = tmp_path / "data" / "Trash"
    clip.write_text("old")
    _trash(clip, home, str(clip), "2026-12-13T10:00:00", "clip.mp4")
    clip.write_text("new")
    _trash(clip, home, str(clip), "2026-12-13T11:00:00", "clip.2.mp4")

    assert trash.restore(clip)
    assert clip.read_text() == "new"
    assert (home / "files" / "clip.mp4").exists()


def test_relative_path_in_mount_trash(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    clip = tmp_path / "clip.mp4"
    clip.write_text("x")
    top = tmp_path
    monkeypatch.setattr(trash, "_mount_point", lambda _p: top)
    mount_trash = top / ".Trash-1234"
    monkeypatch.setattr(trash.os, "getuid", lambda: 1234)
    _trash(clip, mount_trash, "clip.mp4", "2026-12-13T12:00:00", "clip.mp4")

    assert trash.find_trashed(clip) == (mount_trash / "files" / "clip.mp4",
                                        mount_trash / "info" / "clip.mp4.trashinfo")
    assert trash.restore(clip)
    assert clip.read_text() == "x"


def test_name_taken_is_not_overwritten(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    clip = tmp_path / "clip.mp4"
    clip.write_text("trashed")
    _trash(clip, tmp_path / "data" / "Trash", str(clip), "2026-12-13T12:00:00", "clip.mp4")
    clip.write_text("new clip with the same name")

    assert not trash.restore(clip)
    assert clip.read_text() == "new clip with the same name"
