# SPDX-License-Identifier: GPL-3.0-or-later
"""Global hotkeys through the xdg-desktop-portal GlobalShortcuts interface.

Works on KDE Plasma 6 and recent GNOME. The desktop asks the user once to
approve the shortcuts and lets them change the keys in its own settings; our
configured keys are only suggestions. Where the portal is missing (some
wlroots compositors), users bind `rearview save 30` and friends themselves.

Portal calls return a Request object path, and the answer arrives later as a
Response signal on that path, so every call goes through `_request`.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import Awaitable, Callable

from dbus_fast import Message, MessageType, Variant
from dbus_fast.aio import MessageBus

from .. import APP_ID
from ..config import HotkeyConfig
from .dbus_util import CallError, add_match, call

log = logging.getLogger(__name__)

PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
SHORTCUTS = "org.freedesktop.portal.GlobalShortcuts"
REGISTRY = "org.freedesktop.host.portal.Registry"


class PortalError(Exception):
    pass


def shortcut_list(keys: HotkeyConfig) -> list[tuple[str, str, str]]:
    return [
        ("save-30", "Save the last 30 seconds", keys.save_30),
        ("save-60", "Save the last minute", keys.save_60),
        ("save-full", "Save the whole replay buffer", keys.save_full),
        ("toggle-pause", "Pause or resume the replay buffer", keys.toggle_pause),
    ]


class GlobalShortcuts:
    def __init__(self, bus: MessageBus, keys: HotkeyConfig,
                 on_activated: Callable[[str], Awaitable[None]]) -> None:
        self.bus = bus
        self.keys = keys
        self.on_activated = on_activated
        self.session: str | None = None
        self._pending: dict[str, asyncio.Future] = {}
        self._tasks: set[asyncio.Task] = set()

    async def setup(self) -> bool:
        """Bind the shortcuts. Returns False if the portal is unavailable."""
        try:
            await self._setup()
        except (PortalError, CallError, TimeoutError) as exc:
            log.warning("global shortcuts unavailable (%s); bind `rearview save 30` "
                        "and friends in your desktop's settings instead", exc)
            return False
        log.info("global shortcuts registered")
        return True

    async def _setup(self) -> None:
        self.bus.add_message_handler(self._handle)
        await self._register_host_app()
        await add_match(self.bus, f"type='signal',interface='{SHORTCUTS}',member='Activated'")

        results = await self._request("CreateSession", "a{sv}", [], {
            "session_handle_token": Variant("s", _token()),
        })
        handle = results.get("session_handle")
        if handle is None:
            raise PortalError("CreateSession returned no session")
        self.session = str(handle.value)

        shortcuts = [
            [sid, {"description": Variant("s", desc), "preferred_trigger": Variant("s", key)}]
            for sid, desc, key in shortcut_list(self.keys)
        ]
        # BindShortcuts may show a dialog, so allow plenty of time.
        await self._request("BindShortcuts", "oa(sa{sv})sa{sv}",
                            [self.session, shortcuts, ""], {}, timeout=300)

    async def _register_host_app(self) -> None:
        """Tell newer portals which .desktop file we are (unsandboxed apps only)."""
        try:
            await call(self.bus, PORTAL, PORTAL_PATH, REGISTRY, "Register", "sa{sv}", [APP_ID, {}])
        except CallError as exc:
            # Without this the portal files the shortcuts under whichever app
            # launched the daemon (Konsole, an IDE...). Older portals lack the
            # Registry; newer ones refuse when the .desktop file is not installed.
            log.warning("could not register %s with the portal (%s); global shortcuts "
                        "may show up under the app that started Rearview. Install "
                        "%s.desktop into an applications directory to fix this.",
                        APP_ID, exc, APP_ID)

    async def _request(self, member: str, signature: str, args: list, options: dict,
                       timeout: float = 30) -> dict:
        token = _token()
        sender = self.bus.unique_name.lstrip(":").replace(".", "_")
        path = f"{PORTAL_PATH}/request/{sender}/{token}"
        future: asyncio.Future = asyncio.get_running_loop().create_future()
        self._pending[path] = future
        await add_match(self.bus, f"type='signal',interface='org.freedesktop.portal.Request',"
                                  f"member='Response',path='{path}'")
        options = {**options, "handle_token": Variant("s", token)}
        try:
            await call(self.bus, PORTAL, PORTAL_PATH, SHORTCUTS, member, signature,
                       [*args, options])
            code, results = await asyncio.wait_for(future, timeout)
        finally:
            self._pending.pop(path, None)
        if code != 0:
            raise PortalError(f"{member} was {'cancelled' if code == 1 else 'refused'}")
        return results

    def _handle(self, msg: Message) -> None:
        if msg.message_type != MessageType.SIGNAL:
            return
        if msg.member == "Response" and msg.path in self._pending:
            future = self._pending[msg.path]
            if not future.done():
                future.set_result((msg.body[0], msg.body[1]))
        elif msg.interface == SHORTCUTS and msg.member == "Activated":
            session, shortcut_id = msg.body[0], msg.body[1]
            if session == self.session:
                task = asyncio.create_task(self.on_activated(shortcut_id))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)


def _token() -> str:
    return "rearview_" + secrets.token_hex(8)
