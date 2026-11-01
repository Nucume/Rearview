# SPDX-License-Identifier: GPL-3.0-or-later
"""The D-Bus interface the GUI and the command-line client talk to."""

# No `from __future__ import annotations` here: dbus-fast reads the D-Bus
# signatures from the real annotation strings ("s", "b", ...).

import asyncio
import json

from dbus_fast.errors import DBusError
from dbus_fast.service import ServiceInterface, method
from dbus_fast.service import signal as dbus_signal

from ..dbus_api import INTERFACE, SAVE_LENGTHS
from .core import Core


class RearviewInterface(ServiceInterface):
    def __init__(self, core: Core, quit_event: asyncio.Event) -> None:
        super().__init__(INTERFACE)
        self._core = core
        self._quit = quit_event
        self._tasks: set[asyncio.Task] = set()

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    @method()
    def SaveReplay(self, length: "s") -> "b":  # noqa: F821, N802
        if length not in SAVE_LENGTHS:
            raise DBusError("org.freedesktop.DBus.Error.InvalidArgs",
                            f"length must be one of {', '.join(SAVE_LENGTHS)}")
        return self._core.save(length)

    @method()
    def SetPaused(self, paused: "b"):  # noqa: F821, N802
        self._spawn(self._core.set_paused(paused))

    @method()
    def TogglePause(self):  # noqa: N802
        self._spawn(self._core.toggle_pause())

    @method()
    def Status(self) -> "s":  # noqa: F821, N802
        return json.dumps(self._core.status())

    @method()
    def ReloadConfig(self):  # noqa: N802
        self._spawn(self._core.reload())

    @method()
    def Quit(self):  # noqa: N802
        self._quit.set()

    @dbus_signal()
    def ClipSaved(self, path) -> "s":  # noqa: F821, N802
        return path

    @dbus_signal()
    def StatusChanged(self, status) -> "s":  # noqa: F821, N802
        return status
