# SPDX-License-Identifier: GPL-3.0-or-later
"""Entry point of `rearview daemon`."""

from __future__ import annotations

import asyncio
import json
import logging
import signal

from dbus_fast import BusType, NameFlag, RequestNameReply
from dbus_fast.aio import MessageBus

from ..config import Config, runtime_dir
from ..dbus_api import BUS_NAME, OBJECT_PATH
from .core import Core
from .notify import Notifier
from .service import RearviewInterface
from .shortcuts import GlobalShortcuts

log = logging.getLogger(__name__)


async def _run(binary: str) -> int:
    bus = await MessageBus(bus_type=BusType.SESSION).connect()
    quit_event = asyncio.Event()
    tasks: set[asyncio.Task] = set()

    def spawn(coro) -> None:
        task = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    core = Core(Config.load(), binary=binary, runtime_dir=runtime_dir())
    iface = RearviewInterface(core, quit_event)
    bus.export(OBJECT_PATH, iface)

    reply = await bus.request_name(BUS_NAME, NameFlag.DO_NOT_QUEUE)
    if reply not in (RequestNameReply.PRIMARY_OWNER, RequestNameReply.ALREADY_OWNER):
        log.error("another Rearview daemon is already running")
        bus.disconnect()
        return 1

    notifier = Notifier(bus)
    try:
        await notifier.setup()
    except Exception as exc:  # notifications are optional
        log.warning("notifications unavailable: %s", exc)

    def clip_saved(path: str, _kind: str) -> None:
        iface.ClipSaved(path)
        spawn(notifier.clip_saved(path))

    def status_changed(status: dict) -> None:
        iface.StatusChanged(json.dumps(status))
        if status["state"] == "error" and status["error"]:
            spawn(notifier.error(status["error"]))

    core.on_clip_saved(clip_saved)
    core.on_status(status_changed)

    shortcuts = GlobalShortcuts(bus, core.cfg.hotkeys, core.handle_shortcut)
    spawn(shortcuts.setup())

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, quit_event.set)

    await core.start()
    log.info("Rearview daemon running")
    await quit_event.wait()
    log.info("shutting down")
    await core.shutdown()
    bus.disconnect()
    return 0


def run_daemon(binary: str) -> int:
    return asyncio.run(_run(binary))
