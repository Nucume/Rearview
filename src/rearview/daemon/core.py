# SPDX-License-Identifier: GPL-3.0-or-later
"""Daemon logic with no D-Bus in it, so it can be tested on its own."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ..config import Config
from .recorder import Recorder

SHORTCUT_ACTIONS = {
    "save-30": "30",
    "save-60": "60",
    "save-full": "full",
}


class Core:
    def __init__(self, cfg: Config, *, binary: str, runtime_dir: Path) -> None:
        self.cfg = cfg
        self.last_clip = ""
        self._paused = False
        self._clip_listeners: list[Callable[[str, str], None]] = []
        self._status_listeners: list[Callable[[dict], None]] = []
        self.recorder = Recorder(
            cfg,
            binary=binary,
            runtime_dir=runtime_dir,
            on_saved=self._clip_saved,
            on_state=self._notify_status,
        )

    def on_clip_saved(self, callback: Callable[[str, str], None]) -> None:
        self._clip_listeners.append(callback)

    def on_status(self, callback: Callable[[dict], None]) -> None:
        self._status_listeners.append(callback)

    @property
    def paused(self) -> bool:
        return self._paused

    async def start(self) -> None:
        if not self._paused:
            await self.recorder.start()

    async def shutdown(self) -> None:
        await self.recorder.close()

    def status(self) -> dict:
        r = self.recorder
        state = "paused" if self._paused else r.state
        c = self.cfg.capture
        audio = [name for name, on in (("game", c.game_audio), ("mic", c.microphone)) if on]
        return {
            "state": state,
            "error": r.error,
            "started_at": r.started_at if state == "recording" else 0.0,
            "buffer_seconds": c.buffer_seconds,
            "fps": c.fps,
            "source": c.source,
            "audio": audio,
            "output_dir": str(self.cfg.output.path),
            "last_clip": self.last_clip,
        }

    def save(self, length: str) -> bool:
        return self.recorder.save(length)

    async def set_paused(self, paused: bool) -> None:
        if paused == self._paused:
            return
        self._paused = paused
        if paused:
            await self.recorder.stop()
        else:
            await self.recorder.start()
        self._notify_status()

    async def toggle_pause(self) -> None:
        await self.set_paused(not self._paused)

    async def reload(self, cfg: Config | None = None) -> None:
        self.cfg = cfg or Config.load()
        self.recorder.cfg = self.cfg
        if not self._paused:
            await self.recorder.stop()
            await self.recorder.start()
        self._notify_status()

    async def handle_shortcut(self, shortcut_id: str) -> None:
        if shortcut_id == "toggle-pause":
            await self.toggle_pause()
        elif shortcut_id in SHORTCUT_ACTIONS:
            self.save(SHORTCUT_ACTIONS[shortcut_id])

    def _clip_saved(self, path: str, kind: str) -> None:
        self.last_clip = path
        for callback in self._clip_listeners:
            callback(path, kind)
        self._notify_status()

    def _notify_status(self) -> None:
        status = self.status()
        for callback in self._status_listeners:
            callback(status)
