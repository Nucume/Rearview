# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop notifications through org.freedesktop.Notifications."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from dbus_fast import Message, MessageType, Variant
from dbus_fast.aio import MessageBus

from .. import APP_ID
from ..integration import self_command
from .dbus_util import CallError, add_match, call

log = logging.getLogger(__name__)

NAME = "org.freedesktop.Notifications"
PATH = "/org/freedesktop/Notifications"


class Notifier:
    def __init__(self, bus: MessageBus) -> None:
        self.bus = bus
        self._clips: dict[int, str] = {}
        self._last_error = ""

    async def setup(self) -> None:
        self.bus.add_message_handler(self._handle)
        await add_match(self.bus, f"type='signal',interface='{NAME}',member='ActionInvoked'")
        await add_match(self.bus, f"type='signal',interface='{NAME}',member='NotificationClosed'")

    async def _notify(self, summary: str, body: str, actions: list[str], icon: str = APP_ID,
                      urgency: int = 1, timeout_ms: int = 6000) -> int:
        hints = {"desktop-entry": Variant("s", APP_ID), "urgency": Variant("y", urgency)}
        try:
            result = await call(self.bus, NAME, PATH, NAME, "Notify", "susssasa{sv}i",
                                ["Rearview", 0, icon, summary, body, actions, hints, timeout_ms])
        except CallError as exc:
            log.warning("could not show a notification: %s", exc)
            return 0
        return int(result[0]) if result else 0

    async def clip_saved(self, path: str) -> None:
        p = Path(path)
        try:
            size = f" · {p.stat().st_size / 1_048_576:.0f} MB"
        except OSError:
            size = ""
        nid = await self._notify("Clip saved", f"{p.name}{size}", ["default", "Show in Clips"])
        if nid:
            self._clips[nid] = path

    async def error(self, message: str) -> None:
        if message == self._last_error:
            return
        self._last_error = message
        await self._notify("Rearview is not recording", message, [], icon="dialog-warning",
                           urgency=2, timeout_ms=0)

    def _handle(self, msg: Message) -> None:
        if msg.message_type != MessageType.SIGNAL or msg.interface != NAME:
            return
        if msg.member == "ActionInvoked":
            nid, key = msg.body
            path = self._clips.pop(nid, None)
            if path and key == "default":
                subprocess.Popen([*self_command(), "--show-clip", path],
                                 start_new_session=True)
        elif msg.member == "NotificationClosed":
            self._clips.pop(msg.body[0], None)
