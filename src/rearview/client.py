# SPDX-License-Identifier: GPL-3.0-or-later
"""One-shot calls to the daemon, used by `rearview save` and friends.

These are what users bind to keys on desktops without the GlobalShortcuts
portal, e.g. in Hyprland: bind = CTRL SHIFT, F9, exec, rearview save 30
"""

from __future__ import annotations

import asyncio

from dbus_fast import BusType
from dbus_fast.aio import MessageBus

from .daemon.dbus_util import call as raw_call
from .dbus_api import BUS_NAME, INTERFACE, OBJECT_PATH


async def _call(member: str, signature: str, body: list) -> list:
    bus = await MessageBus(bus_type=BusType.SESSION).connect()
    try:
        return await raw_call(bus, BUS_NAME, OBJECT_PATH, INTERFACE, member, signature, body)
    finally:
        bus.disconnect()


def call(member: str, signature: str = "", body: list | None = None) -> list:
    return asyncio.run(_call(member, signature, body or []))
