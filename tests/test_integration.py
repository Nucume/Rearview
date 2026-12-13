# SPDX-License-Identifier: GPL-3.0-or-later
import sys

from rearview import APP_ID, integration


def _env(monkeypatch, tmp_path, appimage="/opt/apps/Rearview.AppImage"):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "system"))
    if appimage:
        monkeypatch.setenv("APPIMAGE", appimage)
    else:
        monkeypatch.delenv("APPIMAGE", raising=False)
    return tmp_path / "home" / "applications" / f"{APP_ID}.desktop"


def test_self_command(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, appimage=None)
    assert integration.self_command() == [sys.executable, "-m", "rearview"]
    _env(monkeypatch, tmp_path)
    assert integration.self_command() == ["/opt/apps/Rearview.AppImage"]


def test_nothing_happens_outside_an_appimage(monkeypatch, tmp_path):
    target = _env(monkeypatch, tmp_path, appimage=None)
    integration.integrate_appimage()
    assert not target.exists()


def test_installs_and_follows_a_moved_appimage(monkeypatch, tmp_path):
    target = _env(monkeypatch, tmp_path, appimage="/home/me/My Apps/Rearview.AppImage")
    integration.integrate_appimage()
    text = target.read_text()
    assert "Exec='/home/me/My Apps/Rearview.AppImage' %U" in text
    assert integration.MARKER in text
    icon = tmp_path / "home" / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"
    assert icon.read_bytes().startswith(b"<")

    _env(monkeypatch, tmp_path, appimage="/opt/Rearview.AppImage")
    integration.integrate_appimage()
    assert "Exec=/opt/Rearview.AppImage %U" in target.read_text()


def test_package_or_user_file_wins(monkeypatch, tmp_path):
    target = _env(monkeypatch, tmp_path)
    system = tmp_path / "system" / "applications" / f"{APP_ID}.desktop"
    system.parent.mkdir(parents=True)
    system.write_text("[Desktop Entry]\n")
    integration.integrate_appimage()
    assert not target.exists()

    system.unlink()
    target.parent.mkdir(parents=True)
    target.write_text("[Desktop Entry]\nExec=my-own-wrapper\n")
    integration.integrate_appimage()
    assert target.read_text() == "[Desktop Entry]\nExec=my-own-wrapper\n"
