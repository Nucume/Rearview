# Rearview

Instant-replay clipper for Linux (a ShadowPlay-style "save the last N seconds"),
built on GPU Screen Recorder. Python 3.11+, Qt Quick (PySide6), dbus-fast.
Licence: GPL-3.0-or-later; every source file starts with an SPDX header.

## Layout

- `src/rearview/daemon/` – background service. `recorder.py` runs
  `gpu-screen-recorder` in replay mode and saves with signals; `core.py` is the
  D-Bus-free logic (tested); `service.py` exports `io.github.nucume.Rearview1`;
  `shortcuts.py` uses the GlobalShortcuts portal; `notify.py` sends notifications.
- `src/rearview/gui/` – thin Qt Quick client. `backend.py` is the QML-facing
  object and talks to the daemon with QtDBus; QML lives in `gui/qml/`.
- `src/rearview/share.py` – ffmpeg size-fitting and Discord channel links.
  Rearview never posts to Discord: it copies the file and opens the channel.
- `data/` – desktop file, AppStream metadata, D-Bus activation and systemd user unit.
- `packaging/` – PKGBUILD (builds from the checkout) and an AppImage script.

## Rules

- Keep the GUI a client: recording, hotkeys and notifications belong in the daemon.
- Use plain Qt Quick Controls with freedesktop icon names, no custom styling,
  so the system style (Breeze on Plasma) applies.
- `service.py` must not use `from __future__ import annotations`: dbus-fast
  reads the D-Bus signatures from the annotations.

## Commands

- Tests: `PYTHONPATH=src python -m pytest -q` (uses `tests/fake_gsr.py`, needs ffmpeg for one test)
- Lint: `ruff check src tests`
- Run from source: `PYTHONPATH=src python -m rearview daemon` and `PYTHONPATH=src python -m rearview`
