# SPDX-License-Identifier: GPL-3.0-or-later
"""The object QML talks to. Polls the daemon over QtDBus and owns the clip list."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QByteArray,
    QFile,
    QFileSystemWatcher,
    QMimeData,
    QObject,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage, QDBusUnixFileDescriptor
from PySide6.QtGui import QDesktopServices, QGuiApplication

from .. import share, trash
from ..config import Config, cache_dir
from ..dbus_api import BUS_NAME, INTERFACE, OBJECT_PATH
from ..integration import self_command

log = logging.getLogger(__name__)

VIDEO_SUFFIXES = {".mp4", ".mkv", ".webm", ".flv"}

# Not strftime("%b"): Qt switches Python to the user's locale, and the rest of
# the window is English.
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

STATUS_TEXT = {
    "recording": "Recording",
    "paused": "Paused",
    "starting": "Starting…",
    "stopped": "Stopped",
    "error": "Not recording",
    "offline": "Background service not running",
    "connecting": "Connecting…",
}


def _duration(seconds: int) -> str:
    if seconds % 60 == 0:
        minutes = seconds // 60
        return f"{minutes} min"
    if seconds > 60:
        return f"{seconds // 60} min {seconds % 60} s"
    return f"{seconds} s"


class Backend(QObject):
    statusChanged = Signal()
    clipsChanged = Signal()
    configChanged = Signal()
    busyChanged = Signal()
    trayChanged = Signal()
    message = Signal(str, str)  # kind ("positive", "error", "info"), text
    showClipRequested = Signal(str)
    clipTrashed = Signal(str)  # file name, offered with an Undo
    shareReady = Signal(str)  # file URL for the desktop's share menu
    _shareDone = Signal(bool, str, str)  # ok, result or error, action

    def __init__(self) -> None:
        super().__init__()
        self._config = Config.load()
        self._status: dict = {"state": "connecting"}
        self._clips: list[dict] = []
        self._busy = False
        self._busy_text = ""
        self._tray = False
        self._spawned_at = 0.0
        self._last_trashed = ""
        self._bus = QDBusConnection.sessionBus()

        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(lambda _path: self.refreshClips())
        self._shareDone.connect(self._on_share_done)

        self._reload_timer = QTimer(self)
        self._reload_timer.setSingleShot(True)
        self._reload_timer.setInterval(800)
        self._reload_timer.timeout.connect(lambda: self._call("ReloadConfig"))

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(1000)
        self._poll_timer.timeout.connect(self._poll)
        self._poll_timer.start()

        share.clean_cache(self._config.share.delete_compressed_after_hours)
        self._watch_output()
        self.refreshClips()
        self._poll()

    # -- daemon ----------------------------------------------------------

    def _call(self, method: str, *args) -> list | None:
        if not self._bus.isConnected():
            return None
        msg = QDBusMessage.createMethodCall(BUS_NAME, OBJECT_PATH, INTERFACE, method)
        if args:
            msg.setArguments(list(args))
        reply = self._bus.call(msg, QDBus.CallMode.Block, 3000)
        if reply.type() == QDBusMessage.MessageType.ErrorMessage:
            log.debug("%s failed: %s %s", method, reply.errorName(), reply.errorMessage())
            if reply.errorName() in ("org.freedesktop.DBus.Error.ServiceUnknown",
                                     "org.freedesktop.DBus.Error.NameHasNoOwner"):
                self._start_daemon()
            return None
        return list(reply.arguments())

    def _start_daemon(self) -> None:
        """Fallback for running from source; installed copies use D-Bus activation."""
        if time.monotonic() - self._spawned_at < 10:
            return
        self._spawned_at = time.monotonic()
        log_path = cache_dir() / "daemon.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "ab") as log_file:
            subprocess.Popen([*self_command(), "daemon"],
                             stdout=log_file, stderr=log_file, start_new_session=True)
        log.info("started the daemon, logging to %s", log_path)

    def _poll(self) -> None:
        reply = self._call("Status")
        new = json.loads(reply[0]) if reply else {"state": "offline"}
        if new != self._status:
            if new.get("last_clip") != self._status.get("last_clip"):
                self.refreshClips()
            self._status = new
        # Always notify: bufferFill moves with time.
        self.statusChanged.emit()

    # -- status properties -----------------------------------------------

    def _get_state(self) -> str:
        return self._status.get("state", "offline")

    def _get_status_text(self) -> str:
        return STATUS_TEXT.get(self._get_state(), self._get_state())

    def _get_error_text(self) -> str:
        return self._status.get("error", "") if self._get_state() in ("error", "starting") else ""

    def _get_buffer_summary(self) -> str:
        c = self._config.capture
        audio = {(True, True): "game and mic audio", (True, False): "game audio",
                 (False, True): "mic audio", (False, False): "no audio"}[
            (c.game_audio, c.microphone)]
        return f"Holding the last {_duration(c.buffer_seconds)} · {c.fps} fps · {audio}"

    def _get_buffer_fill(self) -> float:
        started = self._status.get("started_at") or 0
        buffer = self._status.get("buffer_seconds") or self._config.capture.buffer_seconds
        if self._get_state() != "recording" or not started:
            return 0.0
        return max(0.0, min(1.0, (time.time() - started) / buffer))

    def _get_buffer_label(self) -> str:
        return f"-{_duration(self._config.capture.buffer_seconds)}"

    recorderState = Property(str, _get_state, notify=statusChanged)
    statusText = Property(str, _get_status_text, notify=statusChanged)
    errorText = Property(str, _get_error_text, notify=statusChanged)
    bufferSummary = Property(str, _get_buffer_summary, notify=configChanged)
    bufferLabel = Property(str, _get_buffer_label, notify=configChanged)
    bufferFill = Property(float, _get_buffer_fill, notify=statusChanged)

    # -- clips -----------------------------------------------------------

    def _watch_output(self) -> None:
        if self._watcher.directories():
            self._watcher.removePaths(self._watcher.directories())
        folder = self._config.output.path
        if folder.is_dir():
            self._watcher.addPath(str(folder))

    @Slot()
    def refreshClips(self) -> None:
        folder = self._config.output.path
        files = [f for f in folder.iterdir() if f.suffix.lower() in VIDEO_SUFFIXES] \
            if folder.is_dir() else []
        files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
        today = date.today()
        clips = []
        for f in files[:500]:
            st = f.stat()
            when = datetime.fromtimestamp(st.st_mtime)
            if when.date() == today:
                group, label = "Today", when.strftime("%H:%M")
            elif when.date() == today - timedelta(days=1):
                group, label = "Yesterday", when.strftime("%H:%M")
            else:
                month = MONTHS[when.month - 1]
                group, label = "Earlier", f"{when.day} {month}, {when:%H:%M}"
            clips.append({
                "path": str(f),
                "url": QUrl.fromLocalFile(str(f)).toString(),
                "name": f.stem,
                "group": group,
                "when": label,
                "sizeMb": round(st.st_size / share.MIB, 1),
            })
        if clips != self._clips:
            self._clips = clips
            self.clipsChanged.emit()

    def _get_clips(self) -> list:
        return self._clips

    def _get_recent(self) -> list:
        return self._clips[:4]

    clips = Property("QVariantList", _get_clips, notify=clipsChanged)
    recentClips = Property("QVariantList", _get_recent, notify=clipsChanged)

    # -- settings --------------------------------------------------------

    def _get_config(self) -> dict:
        return self._config.to_dict()

    config = Property("QVariantMap", _get_config, notify=configChanged)

    @Slot(str, str, "QVariant")
    def setSetting(self, section: str, key: str, value) -> None:
        target = getattr(self._config, section, None)
        if target is None or not hasattr(target, key):
            log.warning("unknown setting %s.%s", section, key)
            return
        current = getattr(target, key)
        if isinstance(current, bool):
            value = bool(value)
        elif isinstance(current, int):
            value = int(value)
        elif isinstance(current, str):
            value = str(value)
        if value == current:
            return
        setattr(target, key, value)
        self._save_config(restart=section in ("capture", "output"))
        if section == "output":
            self._watch_output()
            self.refreshClips()

    @Slot(QUrl)
    def setOutputDir(self, url: QUrl) -> None:
        if url.isLocalFile():
            self.setSetting("output", "directory", url.toLocalFile())

    def _save_config(self, restart: bool) -> None:
        self._config.save()
        self.configChanged.emit()
        if restart:
            # Debounced: spin boxes fire on every click, and each reload
            # restarts the recorder (which empties the buffer).
            self._reload_timer.start()

    # -- actions ---------------------------------------------------------

    @Slot(str)
    def save(self, length: str) -> None:
        reply = self._call("SaveReplay", length)
        if not reply or not reply[0]:
            self.message.emit("error", "Nothing saved: Rearview is not recording.")

    @Slot()
    def togglePause(self) -> None:
        self._call("TogglePause")
        QTimer.singleShot(300, self._poll)

    @Slot()
    def openFolder(self) -> None:
        folder = self._config.output.path
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    @Slot(str)
    def showInFolder(self, path: str) -> None:
        msg = QDBusMessage.createMethodCall("org.freedesktop.FileManager1",
                                            "/org/freedesktop/FileManager1",
                                            "org.freedesktop.FileManager1", "ShowItems")
        msg.setArguments([[QUrl.fromLocalFile(path).toString()], ""])
        reply = self._bus.call(msg, QDBus.CallMode.Block, 3000)
        if reply.type() == QDBusMessage.MessageType.ErrorMessage:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).parent)))

    @Slot(str)
    def trashClip(self, path: str) -> None:
        result = QFile.moveToTrash(path)
        ok = result[0] if isinstance(result, tuple) else bool(result)
        if ok:
            self._last_trashed = path
            self.clipTrashed.emit(Path(path).name)
        else:
            self.message.emit("error", f"Could not move {Path(path).name} to the trash.")
        self.refreshClips()

    @Slot()
    def undoTrash(self) -> None:
        path, self._last_trashed = self._last_trashed, ""
        if not path:
            return
        try:
            restored = trash.restore(Path(path))
        except OSError as exc:
            log.warning("could not restore %s: %s", path, exc)
            restored = False
        if restored:
            self.refreshClips()
            self.showClipRequested.emit(path)
        else:
            self.message.emit("error", f"Could not put {Path(path).name} back. "
                                       "It is still in the trash.")

    @Slot(str, result=str)
    def keyLabel(self, key: str) -> str:
        """CTRL+SHIFT+F9 -> Ctrl+Shift+F9, as desktops write shortcuts."""
        return "+".join(part if len(part) <= 1 or part[1:].isdigit() else part.capitalize()
                        for part in key.split("+"))

    @Slot(str, str)
    def showMessage(self, kind: str, text: str) -> None:
        self.message.emit(kind, text)

    @Slot(str)
    def requestShowClip(self, path: str) -> None:
        self.refreshClips()
        self.showClipRequested.emit(path)

    @Slot()
    def quitAll(self) -> None:
        self._call("Quit")
        QGuiApplication.quit()

    # -- sharing ---------------------------------------------------------

    @Slot(str, int)
    def copyFile(self, path: str, target_mb: int) -> None:
        self._share(path, target_mb, "copy")

    @Slot(str, int)
    def copyAndOpenDiscord(self, path: str, target_mb: int) -> None:
        self._share(path, target_mb, "discord")

    @Slot(str, int)
    def openWith(self, path: str, target_mb: int) -> None:
        self._share(path, target_mb, "open-with")

    @Slot(str, int)
    def shareWith(self, path: str, target_mb: int) -> None:
        """Size-fit, then let QML show the desktop's share menu via shareReady."""
        self._share(path, target_mb, "share")

    def _share(self, path: str, target_mb: int, action: str) -> None:
        if self._busy:
            return
        if not target_mb:
            text = ""
        elif Path(path).stat().st_size > target_mb * share.MIB:
            text = f"Compressing to {target_mb} MB…"
        else:
            # Under the size, but may still need converting to H.264.
            text = "Preparing the clip…"
        self._set_busy(True, text)

        def work() -> None:
            try:
                out = share.prepare(Path(path), target_mb or None)
                self._shareDone.emit(True, str(out), action)
            except (share.ShareError, OSError) as exc:
                self._shareDone.emit(False, str(exc), action)

        threading.Thread(target=work, daemon=True).start()

    def _on_share_done(self, ok: bool, result: str, action: str) -> None:
        self._set_busy(False)
        if not ok:
            self.message.emit("error", result)
            return
        path = Path(result)
        if action == "open-with":
            self._open_with(path)
        elif action == "share":
            self.shareReady.emit(QUrl.fromLocalFile(str(path)).toString())
        else:
            self._copy_to_clipboard(path)
            if action == "discord":
                QDesktopServices.openUrl(QUrl(share.DISCORD_URL))
                self.message.emit("positive", "Copied. In Discord, press Ctrl+V and then Enter.")
            else:
                self.message.emit("positive", "Copied. Paste it anywhere with Ctrl+V.")

    def _open_with(self, path: Path) -> None:
        """Ask the desktop to show its app chooser (OpenURI portal, ask=true)."""
        try:
            fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
        except OSError as exc:
            self.message.emit("error", f"Could not open {path.name}: {exc.strerror}")
            return
        try:
            msg = QDBusMessage.createMethodCall("org.freedesktop.portal.Desktop",
                                                "/org/freedesktop/portal/desktop",
                                                "org.freedesktop.portal.OpenURI", "OpenFile")
            msg.setArguments(["", QDBusUnixFileDescriptor(fd), {"ask": True}])
            reply = self._bus.call(msg, QDBus.CallMode.Block, 5000)
        finally:
            os.close(fd)  # QDBusUnixFileDescriptor keeps its own duplicate
        if reply.type() == QDBusMessage.MessageType.ErrorMessage:
            log.warning("OpenFile portal failed: %s %s", reply.errorName(), reply.errorMessage())
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _copy_to_clipboard(self, path: Path) -> None:
        url = QUrl.fromLocalFile(str(path))
        mime = QMimeData()
        mime.setUrls([url])
        mime.setData("x-special/gnome-copied-files",
                     QByteArray(f"copy\n{url.toString()}".encode()))
        QGuiApplication.clipboard().setMimeData(mime)

    def _set_busy(self, busy: bool, text: str = "") -> None:
        self._busy, self._busy_text = busy, text
        self.busyChanged.emit()

    def _get_busy(self) -> bool:
        return self._busy

    def _get_busy_text(self) -> str:
        return self._busy_text

    busy = Property(bool, _get_busy, notify=busyChanged)
    busyText = Property(str, _get_busy_text, notify=busyChanged)

    # -- tray ------------------------------------------------------------

    def _get_tray(self) -> bool:
        return self._tray

    def setTrayAvailable(self, available: bool) -> None:
        self._tray = available
        self.trayChanged.emit()

    trayAvailable = Property(bool, _get_tray, notify=trayChanged)
