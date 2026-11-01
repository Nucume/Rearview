# SPDX-License-Identifier: GPL-3.0-or-later
"""Starts the window and tray. A second launch hands over to the first one."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .. import APP_ID, __version__
from .backend import Backend
from .tray import Tray

HERE = Path(__file__).resolve().parent
QML_DIR = HERE / "qml"
ICON_FILE = HERE.parent / "data" / f"{APP_ID}.svg"
SOCKET_NAME = f"rearview-gui-{os.getuid()}"


def app_icon() -> QIcon:
    return QIcon.fromTheme(APP_ID, QIcon(str(ICON_FILE)))


def _hand_over(show_clip: str | None) -> bool:
    """If a window is already running, ask it to show itself and return True."""
    socket = QLocalSocket()
    socket.connectToServer(SOCKET_NAME)
    if not socket.waitForConnected(300):
        return False
    socket.write((f"clip {show_clip}\n" if show_clip else "show\n").encode())
    socket.flush()
    socket.waitForBytesWritten(1000)
    socket.disconnectFromServer()
    return True


def _listen(backend: Backend, tray: Tray | None, window) -> QLocalServer:
    QLocalServer.removeServer(SOCKET_NAME)
    server = QLocalServer()
    server.listen(SOCKET_NAME)

    def show() -> None:
        if tray:
            tray.show_window()
        else:
            window.show()
            window.raise_()
            window.requestActivate()

    def on_connection() -> None:
        socket = server.nextPendingConnection()

        def on_ready() -> None:
            for line in bytes(socket.readAll()).decode(errors="replace").splitlines():
                if line.startswith("clip "):
                    backend.requestShowClip(line[5:])
                show()

        socket.readyRead.connect(on_ready)
        socket.disconnected.connect(socket.deleteLater)

    server.newConnection.connect(on_connection)
    return server


def run_gui(show_clip: str | None = None, hidden: bool = False) -> int:
    QGuiApplication.setDesktopFileName(APP_ID)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Rearview")
    app.setApplicationDisplayName("Rearview")
    app.setApplicationVersion(__version__)
    app.setOrganizationDomain("nucume.github.io")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)

    if _hand_over(show_clip):
        return 0

    backend = Backend()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        return 1
    window = engine.rootObjects()[0]

    tray = Tray(backend, window, app_icon()) if QSystemTrayIcon.isSystemTrayAvailable() else None
    backend.setTrayAvailable(tray is not None)
    if tray is None:
        app.setQuitOnLastWindowClosed(True)

    server = _listen(backend, tray, window)  # noqa: F841 - must stay alive
    if not (hidden and tray):
        window.show()
    if show_clip:
        backend.requestShowClip(show_clip)
    return app.exec()
