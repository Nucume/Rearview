# SPDX-License-Identifier: GPL-3.0-or-later
"""Small helpers for raw D-Bus calls with dbus-fast."""

from __future__ import annotations

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus


class CallError(Exception):
    pass


async def call(bus: MessageBus, destination: str, path: str, interface: str, member: str,
               signature: str = "", body: list | None = None) -> list:
    reply = await bus.call(Message(
        destination=destination, path=path, interface=interface, member=member,
        signature=signature, body=body or [],
    ))
    if reply is None:
        return []
    if reply.message_type == MessageType.ERROR:
        detail = reply.body[0] if reply.body else ""
        raise CallError(f"{reply.error_name}: {detail}")
    return reply.body


async def add_match(bus: MessageBus, rule: str) -> None:
    await call(bus, "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
               "AddMatch", "s", [rule])
